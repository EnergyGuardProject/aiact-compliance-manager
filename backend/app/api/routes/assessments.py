from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import yaml
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db import models
from app.db.models import (
    AnswerValue,
    ArtifactKind,
    AssessmentStatus,
    EvidenceStatus,
)
from app.db.session import get_session
from app.domain.card_generator import CardGenerator
from app.domain.end_reason import EndReasonError
from app.domain.obligation_engine import ObligationEngine
from app.domain.questionnaire_loader import EvidenceRequirement, Question, QuestionnaireLoader
from app.domain.routing_engine import RoutingEngine
from app.domain.scoring_engine import ScoringEngine
from app.schemas.assessment import AssessmentCreate, AssessmentRead, AnswerRead, AnswerSubmit
from app.schemas.card import CardResponse
from app.schemas.evidence import EvidenceRead
from app.schemas.question import EvidenceRequirementPayload, QuestionPayload
from app.schemas.score import ScoreResponse
from app.storage.local_store import LocalStore

router = APIRouter(prefix="/assessments", tags=["assessments"])


def get_loader() -> QuestionnaireLoader:
    return QuestionnaireLoader()


def get_scoring_rules() -> dict:
    current = Path(__file__).resolve()
    repo_root = Path.cwd()
    for parent in current.parents:
        if (parent / "rules").exists():
            repo_root = parent
            break
    scoring_path = repo_root / "rules" / "scoring.yaml"
    return yaml.safe_load(scoring_path.read_text()) if scoring_path.exists() else {}


@router.post("", response_model=AssessmentRead, status_code=status.HTTP_201_CREATED)
def create_assessment(
    payload: AssessmentCreate, db: Session = Depends(get_session), loader: QuestionnaireLoader = Depends(get_loader)
):
    project = db.get(models.Project, payload.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")

    try:
        questions = loader.load_questionnaire(payload.questionnaire_type)
    except FileNotFoundError:
        raise HTTPException(status_code=400, detail="Unsupported questionnaire type")
    assessment = models.Assessment(
        project_id=project.id,
        questionnaire_type=payload.questionnaire_type,
        status=AssessmentStatus.IN_PROGRESS,
        current_question_id=questions[0].id if questions else None,
    )
    db.add(assessment)
    db.commit()
    db.refresh(assessment)
    return AssessmentRead(
        id=str(assessment.id),
        project_id=str(assessment.project_id),
        questionnaire_type=assessment.questionnaire_type,
        status=assessment.status,
        current_question_id=assessment.current_question_id,
        created_at=assessment.created_at,
        updated_at=assessment.updated_at,
        answered_count=0,
        total_questions=len(questions),
    )


@router.get("/{assessment_id}", response_model=AssessmentRead)
def get_assessment(
    assessment_id: str, db: Session = Depends(get_session), loader: QuestionnaireLoader = Depends(get_loader)
):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")
    questions = loader.load_questionnaire(assessment.questionnaire_type)
    answered_count = db.query(models.Answer).filter(models.Answer.assessment_id == assessment.id).count()
    return AssessmentRead(
        id=str(assessment.id),
        project_id=str(assessment.project_id),
        questionnaire_type=assessment.questionnaire_type,
        status=assessment.status,
        current_question_id=assessment.current_question_id,
        created_at=assessment.created_at,
        updated_at=assessment.updated_at,
        answered_count=answered_count,
        total_questions=len(questions),
    )


def _question_response(question: Question) -> QuestionPayload:
    help_payload = {"short": question.help_summary or question.title, "expandable": question.help_expandable}
    evidence_requirements = [
        EvidenceRequirementPayload(
            type_key=req.type_key,
            requirement=req.requirement,
            accepted_formats=req.accepted_formats,
            notes=req.notes,
        )
        for req in question.evidence
    ]
    routing_preview = {k: v for k, v in question.routing.items()}
    return QuestionPayload(
        id=question.id,
        group=question.group,
        ui_question=question.ui_question,
        title=question.title,
        help=help_payload,
        answers=question.answers,
        ai_act_references=question.ai_act_references,
        evidence_requirements=evidence_requirements,
        routing_preview=routing_preview,
    )


@router.get("/{assessment_id}/next")
def get_next_question(
    assessment_id: str, db: Session = Depends(get_session), loader: QuestionnaireLoader = Depends(get_loader)
):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")
    questions = loader.load_questionnaire(assessment.questionnaire_type)
    routing_engine = RoutingEngine(questions)
    answer_rows: List[models.Answer] = (
        db.query(models.Answer).filter(models.Answer.assessment_id == assessment.id).all()
    )
    answers = {a.question_id: a.answer.value if hasattr(a.answer, "value") else a.answer for a in answer_rows}
    routing_result = routing_engine.next_question(answers)
    if routing_result.next_question:
        assessment.current_question_id = routing_result.next_question.id
        db.commit()
        return _question_response(routing_result.next_question)
    end_state = routing_result.end_state or "END_COMPLETE"
    if end_state == "END_OUT_OF_SCOPE":
        assessment.status = AssessmentStatus.OUT_OF_SCOPE
    elif end_state == "END_EXCLUDED":
        assessment.status = AssessmentStatus.EXCLUDED
    else:
        assessment.status = AssessmentStatus.COMPLETED
    db.commit()
    return {"end_state": end_state}


@router.post("/{assessment_id}/answer", response_model=AnswerRead)
def submit_answer(
    assessment_id: str,
    payload: AnswerSubmit,
    db: Session = Depends(get_session),
    loader: QuestionnaireLoader = Depends(get_loader),
):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    questions = {q.id: q for q in loader.load_questionnaire(assessment.questionnaire_type)}
    question = questions.get(payload.question_id)
    if not question:
        raise HTTPException(status_code=400, detail="Unknown question id")

    answer_value = payload.answer.upper()
    if answer_value not in {"YES", "NO", "UNKNOWN"}:
        raise HTTPException(status_code=400, detail="Invalid answer")

    existing = (
        db.query(models.Answer)
        .filter(models.Answer.assessment_id == assessment.id, models.Answer.question_id == payload.question_id)
        .first()
    )
    if existing:
        existing.answer = AnswerValue(answer_value)
        existing.notes = payload.notes
        existing.ai_act_references = question.ai_act_references
    else:
        existing = models.Answer(
            assessment_id=assessment.id,
            question_id=payload.question_id,
            answer=AnswerValue(answer_value),
            notes=payload.notes,
            ai_act_references=question.ai_act_references,
            evidence_required=any(req.requirement == "required" for req in question.evidence),
        )
        db.add(existing)

    trace = assessment.routing_trace or []
    trace.append({"question_id": payload.question_id, "answer": answer_value, "at": datetime.utcnow().isoformat()})
    assessment.routing_trace = trace
    assessment.current_question_id = payload.question_id
    db.commit()
    db.refresh(existing)
    return AnswerRead.model_validate(existing)


@router.post("/{assessment_id}/evidence", response_model=EvidenceRead)
async def upload_evidence(
    assessment_id: str,
    type_key: str = Form(...),
    title: str = Form(...),
    description: Optional[str] = Form(None),
    question_id: Optional[str] = Form(None),
    file: UploadFile = File(...),
    db: Session = Depends(get_session),
):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")

    store = LocalStore()
    storage_path = store.save(file.file, file.filename, assessment_id)

    evidence_item = models.EvidenceItem(
        assessment_id=assessment.id,
        question_id=question_id,
        type_key=type_key,
        title=title,
        description=description,
        filename=file.filename,
        storage_path=str(storage_path),
        status=EvidenceStatus.UPLOADED,
        meta={"content_type": file.content_type},
    )
    db.add(evidence_item)
    db.commit()
    db.refresh(evidence_item)
    return EvidenceRead.model_validate(evidence_item)


@router.get("/{assessment_id}/score", response_model=ScoreResponse)
def get_score(
    assessment_id: str,
    db: Session = Depends(get_session),
    loader: QuestionnaireLoader = Depends(get_loader),
    scoring_rules: dict = Depends(get_scoring_rules),
):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")
    questions = loader.load_questionnaire(assessment.questionnaire_type)
    answers_rows = (
        db.query(models.Answer).filter(models.Answer.assessment_id == assessment.id).all()
    )
    answers = {a.question_id: a.answer for a in answers_rows}
    obligations = ObligationEngine().evaluate(questions, {k: v.value for k, v in answers.items()})
    evidence_rows = db.query(models.EvidenceItem).filter(models.EvidenceItem.assessment_id == assessment.id).all()
    evidence_status = _evidence_status_with_required(questions, answers, obligations, evidence_rows)
    score_engine = ScoringEngine(scoring_rules)
    score = score_engine.score(questions, answers, obligations, evidence_status)
    return ScoreResponse(
        score=score.total,
        max_score=score.max_total,
        trust_level=score.trust_level,
        obligations=score.per_obligation,
        evidence_penalties=score.evidence_penalties,
    )


@router.get("/{assessment_id}/card", response_model=CardResponse)
def generate_card(
    assessment_id: str,
    db: Session = Depends(get_session),
    loader: QuestionnaireLoader = Depends(get_loader),
    scoring_rules: dict = Depends(get_scoring_rules),
):
    assessment = db.get(models.Assessment, assessment_id)
    if not assessment:
        raise HTTPException(status_code=404, detail="Assessment not found")
    questions = loader.load_questionnaire(assessment.questionnaire_type)
    answers_rows = db.query(models.Answer).filter(models.Answer.assessment_id == assessment.id).all()
    answers = {a.question_id: a.answer.value for a in answers_rows}
    obligations = ObligationEngine().evaluate(questions, answers)
    evidence_rows = db.query(models.EvidenceItem).filter(models.EvidenceItem.assessment_id == assessment.id).all()
    evidence_status = _evidence_status_with_required(
        questions,
        {k: models.AnswerValue(v) for k, v in answers.items()},
        obligations,
        evidence_rows,
    )
    score_engine = ScoringEngine(scoring_rules)
    score = score_engine.score(
        questions, {k: AnswerValue(v) for k, v in answers.items()}, obligations, evidence_status
    )

    card_gen = CardGenerator()
    try:
        card = card_gen.generate(assessment, score, obligations, answers, evidence_rows, questions)
    except EndReasonError as exc:
        raise HTTPException(status_code=409, detail=f"Cannot generate card: {exc}")
    yaml_text = card_gen.to_yaml(card)

    artifact_json = models.GeneratedArtifact(
        assessment_id=assessment.id,
        kind=ArtifactKind.COMPLIANCE_CARD_JSON,
        format="json",
        payload=card,
    )
    artifact_yaml = models.GeneratedArtifact(
        assessment_id=assessment.id,
        kind=ArtifactKind.COMPLIANCE_CARD_YAML,
        format="yaml",
        payload={"yaml": yaml_text},
    )
    db.add_all([artifact_json, artifact_yaml])
    db.commit()
    return CardResponse(card=card, yaml=yaml_text)


def _evidence_status_with_required(
    questions: List[Question],
    answers: Dict[str, AnswerValue],
    obligations,
    evidence_rows: List[models.EvidenceItem],
) -> Dict[str, EvidenceStatus]:
    status_map: Dict[str, EvidenceStatus] = {str(ev.id): ev.status for ev in evidence_rows}
    uploaded_by_type = {ev.type_key for ev in evidence_rows if ev.status == EvidenceStatus.UPLOADED}
    required_types = set()
    for q in questions:
        ans = answers.get(q.id)
        if not ans or (isinstance(ans, AnswerValue) and ans == AnswerValue.NO):
            continue
        for req in q.evidence:
            if req.requirement == "required":
                required_types.add(req.type_key)
    for obl in obligations:
        for req in obl.required_evidence:
            required_types.add(req)
    for req in required_types:
        if req not in uploaded_by_type:
            status_map[req] = EvidenceStatus.MISSING
    return status_map


