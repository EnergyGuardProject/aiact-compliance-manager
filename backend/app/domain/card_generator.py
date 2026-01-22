"""Compliance card generator with end-reason resolution."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional

import yaml
from jsonschema import Draft202012Validator

from app.db.models import Assessment, EvidenceItem
from app.domain.obligation_engine import ObligationResult
from app.domain.questionnaire_loader import Question
from app.domain.routing_engine import RoutingEngine
from app.domain.end_reason import derive_end_reason, EndReasonError
from app.domain.scoring_engine import ScoreBreakdown


class CardGenerator:
    def __init__(self) -> None:
        self.repo_root = self._find_repo_root()
        schema_path = self.repo_root / "schemas" / "compliance_card.schema.json"
        self.schema = yaml.safe_load(schema_path.read_text())
        self.validator = Draft202012Validator(self.schema)

    def generate(
        self,
        assessment: Assessment,
        score: ScoreBreakdown,
        obligations: List[ObligationResult],
        answers: Dict[str, str],
        evidence: List[EvidenceItem],
        questions: List[Question],
    ) -> Dict:
        trace = assessment.routing_trace or [{"question_id": qid, "answer": ans} for qid, ans in answers.items()]
        end_state = self._derive_end_state(questions, answers)
        if not end_state:
            raise EndReasonError("Assessment not terminal; end_state missing")
        end_reason, end_reason_details = self._safe_end_reason(end_state, trace, questions, answers)
        card = {
            "card_id": f"CARD-{uuid.uuid4()}",
            "artifact_type": "AI_SYSTEM" if assessment.questionnaire_type == "ai_system" else "GPAI_MODEL",
            "version": "0.1.0",
            "roles": [],
            "ai_act_scope": self._determine_scope(obligations),
            "risk_category": "UNKNOWN",
            "routing_trace": trace,
            "end_reason": end_reason,
            "end_reason_details": end_reason_details,
            "obligations": [
                {
                    "obligation_id": obl.id,
                    "article_ref": ", ".join(obl.ai_act_refs),
                    "status": obl.status,
                    "evidence_required": bool(obl.required_evidence),
                    "evidence_items": obl.required_evidence,
                }
                for obl in obligations
            ],
            "evidence": [
                {
                    "evidence_id": str(item.id),
                    "title": item.title,
                    "description": item.description,
                    "status": item.status.value,
                    "file_refs": [item.filename] if item.filename else [],
                    "metadata": item.meta or {},
                }
                for item in evidence
            ],
            "readiness": {
                "score": round(score.total, 2),
                "confidence": "MEDIUM",
                "blocking_gaps": score.evidence_penalties,
            },
            "trust_level": score.trust_level,
            "history": [
                {
                    "at": datetime.utcnow().isoformat(),
                    "event": "generated",
                }
            ],
        }
        self.validator.validate(card)
        return card

    def to_yaml(self, card: Dict) -> str:
        return yaml.safe_dump(card, sort_keys=False)

    def _determine_scope(self, obligations: List[ObligationResult]) -> str:
        if not obligations:
            return "UNKNOWN"
        if any(o.status == "YES" for o in obligations):
            return "IN_SCOPE"
        return "UNKNOWN"

    def _derive_end_state(self, questions: List[Question], answers: Dict[str, str]) -> Optional[str]:
        engine = RoutingEngine(questions)
        res = engine.next_question({k: v if isinstance(v, str) else str(v) for k, v in answers.items()})
        if res.end_state:
            return res.end_state
        if not res.next_question:
            return "END_COMPLETE"
        return None

    def _safe_end_reason(
        self, end_state: str, trace: List[dict], questions: List[Question], answers: Dict[str, str]
    ) -> (str, Dict[str, Optional[str]]):
        reconstructed = self._build_trace_from_answers(questions, answers)
        if not trace or (reconstructed and reconstructed[-1].get("question_id") != trace[-1].get("question_id")):
            trace = reconstructed
        return derive_end_reason(end_state, trace)

    def _build_trace_from_answers(self, questions: List[Question], answers: Dict[str, str]) -> List[dict]:
        ordered = sorted(questions, key=lambda q: q.order)
        return [{"question_id": q.id, "answer": answers[q.id]} for q in ordered if q.id in answers]

    def _find_repo_root(self) -> Path:
        current = Path(__file__).resolve()
        fallback = Path.cwd()
        for parent in current.parents:
            schemas_dir = parent / "schemas"
            if schemas_dir.exists():
                if (schemas_dir / "compliance_card.schema.json").exists():
                    return parent
                fallback = parent
        return fallback


