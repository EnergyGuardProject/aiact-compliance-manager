"""Deterministic end-reason resolution based on end_state and routing trace."""

from __future__ import annotations

from typing import Dict, List, Tuple


class EndReasonError(ValueError):
    """Raised when end_reason cannot be determined deterministically."""


def derive_end_reason(end_state: str, routing_trace: List[Dict]) -> Tuple[str, Dict]:
    """
    Resolve a stable end_reason and minimal details from end_state and routing_trace.

    Parameters
    ----------
    end_state : str
        Terminal end_state (e.g., END_OUT_OF_SCOPE, END_EXCLUDED, END_PENDING_REVIEW_*).
    routing_trace : list[dict]
        Ordered trace of answered questions; last entry is treated as terminal.

    Returns
    -------
    (end_reason, details)
      end_reason: one of the allowed constants
      details: {"terminal_question_id": str, "terminal_answer": str}
    """
    if not end_state:
        raise EndReasonError("end_state is required for end_reason resolution")
    if not routing_trace:
        raise EndReasonError("routing_trace is required to resolve end_reason")

    terminal = routing_trace[-1]
    terminal_qid = terminal.get("question_id")
    terminal_ans = terminal.get("answer")
    details = {"terminal_question_id": terminal_qid, "terminal_answer": terminal_ans}

    es = end_state.upper()
    if es == "END_OUT_OF_SCOPE":
        return "OUT_OF_SCOPE_CONFIRMED", details
    if es == "END_COMPLETE":
        return "COMPLETE", details
    if es.startswith("END_PENDING_REVIEW_"):
        suffix = es.replace("END_PENDING_REVIEW_", "")
        mapping = {
            "SCOPE": "PENDING_REVIEW_SCOPE",
            "RISK": "PENDING_REVIEW_RISK",
            "EXCLUSION": "PENDING_REVIEW_EXCLUSION",
            "GPAI_RISK": "PENDING_REVIEW_GPAI_RISK",
            "GPAI_ROLE": "PENDING_REVIEW_GPAI_ROLE",
        }
        if suffix not in mapping:
            raise EndReasonError(f"Unknown pending review end_state suffix: {suffix}")
        return mapping[suffix], details
    if es == "END_EXCLUDED":
        if terminal_qid == "AS_PROHIBITED_CHECK" or (terminal_qid or "").startswith("AS_PROHIBITED_"):
            return "PROHIBITED_PRACTICE_DETECTED", details
        return "EXCLUDED_OTHER", details
    raise EndReasonError(f"Unknown end_state: {end_state}")
