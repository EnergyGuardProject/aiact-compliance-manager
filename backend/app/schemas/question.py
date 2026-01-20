from typing import List, Optional

from pydantic import BaseModel


class EvidenceRequirementPayload(BaseModel):
    type_key: str
    requirement: str
    accepted_formats: List[str]
    notes: Optional[str] = None


class QuestionPayload(BaseModel):
    id: str
    group: str
    ui_question: str
    title: str
    help: dict
    answers: List[str]
    ai_act_references: List[str] = []
    evidence_requirements: List[EvidenceRequirementPayload] = []
    routing_preview: dict = {}

