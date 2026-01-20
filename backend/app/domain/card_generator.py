"""Compliance card generator with JSON Schema validation."""

from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path
from typing import Dict, List

import yaml
from jsonschema import Draft202012Validator

from app.db.models import Assessment, EvidenceItem
from app.domain.obligation_engine import ObligationResult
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
    ) -> Dict:
        trace = assessment.routing_trace or [{"question_id": qid, "answer": ans} for qid, ans in answers.items()]
        card = {
            "card_id": f"CARD-{uuid.uuid4()}",
            "artifact_type": "AI_SYSTEM" if assessment.questionnaire_type == "ai_system" else "GPAI_MODEL",
            "version": "0.1.0",
            "roles": [],
            "ai_act_scope": self._determine_scope(obligations),
            "risk_category": "UNKNOWN",
            "routing_trace": trace,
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
        # Validate and raise if invalid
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
