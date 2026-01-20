"""Rule-based scoring that blends answers, obligations, and evidence completeness."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

from app.db.models import AnswerValue, EvidenceStatus
from app.domain.obligation_engine import ObligationResult
from app.domain.questionnaire_loader import Question


@dataclass
class ScoreBreakdown:
    total: float
    max_total: float
    trust_level: str
    per_obligation: List[dict]
    evidence_penalties: List[str]


class ScoringEngine:
    def __init__(self, scoring_rules: dict):
        self.rules = scoring_rules or {}
        self.weights = self.rules.get("weights", {})
        self.thresholds = self.rules.get("trust_level_thresholds", {})

    def score(
        self,
        questions: List[Question],
        answers: Dict[str, AnswerValue],
        obligations: List[ObligationResult],
        evidence_status: Dict[str, EvidenceStatus],
    ) -> ScoreBreakdown:
        total = 0.0
        max_total = 0.0
        evidence_penalties: List[str] = []

        for q in questions:
            max_total += float(self.weights.get("answered_required_question", 1.0))
            ans_val = answers.get(q.id)
            if not ans_val:
                continue
            weight = float(self.weights.get("answered_required_question", 1.0))
            if ans_val == AnswerValue.YES:
                total += weight
            elif ans_val == AnswerValue.UNKNOWN:
                total += weight * float(self.weights.get("unknown_answer", 0.5))

        per_obligation: List[dict] = []
        for obl in obligations:
            weight = float(self.weights.get("obligation_yes", 1.0))
            if obl.status == "YES":
                total += weight
                max_total += weight
            elif obl.status == "PARTIAL":
                partial = float(self.weights.get("obligation_partial", 0.6))
                total += partial
                max_total += weight
            elif obl.status in {"NO", "UNKNOWN"}:
                max_total += weight

            per_obligation.append(
                {
                    "obligation_id": obl.id,
                    "status": obl.status,
                    "ai_act_refs": obl.ai_act_refs,
                    "question_ids": obl.question_ids,
                }
            )

        for evidence_id, status in evidence_status.items():
            if status != EvidenceStatus.UPLOADED:
                total -= 0.1
                evidence_penalties.append(evidence_id)

        trust_level = self._trust_level(total, max_total)
        return ScoreBreakdown(
            total=max(total, 0),
            max_total=max_total if max_total else 1.0,
            trust_level=trust_level,
            per_obligation=per_obligation,
            evidence_penalties=evidence_penalties,
        )

    def _trust_level(self, total: float, max_total: float) -> str:
        if max_total == 0:
            return "EXPLORER"
        ratio = total / max_total
        if ratio >= float(self.thresholds.get("VALIDATED", 0.85)):
            return "VALIDATED"
        if ratio >= float(self.thresholds.get("PREPARED", 0.6)):
            return "PREPARED"
        return "EXPLORER"
