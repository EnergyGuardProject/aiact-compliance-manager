"""Translate questionnaire answers into AI Act obligation signals."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import yaml

from app.domain.questionnaire_loader import Question


@dataclass
class ObligationResult:
    id: str
    title: str
    status: str  # YES | NO | PARTIAL | UNKNOWN
    ai_act_refs: List[str]
    question_ids: List[str]
    required_evidence: List[str]


class ObligationEngine:
    def __init__(self) -> None:
        self.repo_root = self._find_repo_root()
        self.rules_path = self.repo_root / "rules" / "obligations.yaml"
        self.obligations = self._load_obligations()

    def _load_obligations(self) -> List[dict]:
        if not self.rules_path.exists():
            return []
        data = yaml.safe_load(self.rules_path.read_text()) or {}
        return data.get("obligations", [])

    def evaluate(self, questions: List[Question], answers: Dict[str, str]) -> List[ObligationResult]:
        results: List[ObligationResult] = []
        for obl in self.obligations:
            qids = obl.get("question_ids", [])
            trigger_answers = [str(a).upper() for a in obl.get("trigger_answers", ["YES"])]
            status = "UNKNOWN"
            matched = False
            for qid in qids:
                if qid in answers:
                    matched = True
                    if answers[qid].upper() in trigger_answers:
                        status = "YES"
                    else:
                        status = "NO"
            if not matched:
                status = "UNKNOWN"
            results.append(
                ObligationResult(
                    id=obl.get("id"),
                    title=obl.get("title", ""),
                    status=status,
                    ai_act_refs=obl.get("ai_act_references", []),
                    question_ids=qids,
                    required_evidence=obl.get("required_evidence", []),
                )
            )
        return results

    def _find_repo_root(self) -> Path:
        current = Path(__file__).resolve()
        for parent in current.parents:
            if (parent / "rules").exists():
                return parent
        return Path.cwd()
