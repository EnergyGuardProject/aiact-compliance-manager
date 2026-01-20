"""Routing engine to navigate questionnaire based on answers and rule file."""

from __future__ import annotations

from pathlib import Path
from typing import Dict, List, Optional

import yaml

from app.domain.questionnaire_loader import Question

class RoutingResult:
    def __init__(self, next_question: Optional[Question], end_state: Optional[str]):
        self.next_question = next_question
        self.end_state = end_state


class RoutingEngine:
    def __init__(self, questions: List[Question]):
        self.questions = sorted(questions, key=lambda q: q.order)
        self.question_map = {q.id: q for q in self.questions}
        self.end_states = self._load_end_states()

    def next_question(self, answers: Dict[str, str]) -> RoutingResult:
        """Determine the next question based on existing answers."""
        if not self.questions:
            return RoutingResult(None, "END_COMPLETE")

        if not answers:
            return RoutingResult(self.questions[0], None)

        last_answered_id = self._last_answered_id(answers)
        last_question = self.question_map.get(last_answered_id)
        if not last_question:
            return RoutingResult(self.questions[0], None)

        route_target = self._resolve_route(last_question, answers[last_answered_id])
        if route_target is None:
            candidate = self._next_in_sequence(last_question)
            return RoutingResult(candidate, None if candidate else "END_COMPLETE")

        normalized_target = str(route_target).lower()
        if normalized_target in {"next", "continue"}:
            candidate = self._next_in_sequence(last_question)
            return RoutingResult(candidate, None if candidate else "END_COMPLETE")

        if normalized_target in self.end_states:
            return RoutingResult(None, normalized_target.upper())

        target_question = self.question_map.get(route_target)
        if target_question:
            return RoutingResult(target_question, None)

        # Unknown target, fallback to next sequence
        candidate = self._next_in_sequence(last_question)
        return RoutingResult(candidate, None if candidate else "END_COMPLETE")

    def _last_answered_id(self, answers: Dict[str, str]) -> str:
        ordered_ids = [q.id for q in self.questions]
        answered_order = [qid for qid in ordered_ids if qid in answers]
        return answered_order[-1] if answered_order else list(answers.keys())[-1]

    def _next_in_sequence(self, question: Question) -> Optional[Question]:
        for idx, q in enumerate(self.questions):
            if q.id == question.id and idx + 1 < len(self.questions):
                return self.questions[idx + 1]
        return None

    def _resolve_route(self, question: Question, answer: str) -> Optional[str]:
        if not question.routing:
            return None
        lookup = question.routing.get(answer.lower())
        if lookup:
            return lookup
        return question.routing.get(answer.upper())

    def _load_end_states(self) -> set:
        current = Path(__file__).resolve()
        for parent in current.parents:
            rules_path = parent / "rules" / "routing.yaml"
            if rules_path.exists():
                data = yaml.safe_load(rules_path.read_text()) or {}
                return {k.lower() for k in data.get("end_states", {}).keys()}
        return {"end_out_of_scope", "end_excluded", "end_complete"}
