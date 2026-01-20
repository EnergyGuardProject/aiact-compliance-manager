from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field, UUID4

from app.db.models import AssessmentStatus


class AssessmentCreate(BaseModel):
    project_id: UUID4
    questionnaire_type: str = Field(..., description="ai_system or gpai_model")


class AssessmentRead(BaseModel):
    id: UUID4
    project_id: UUID4
    questionnaire_type: str
    status: AssessmentStatus
    current_question_id: Optional[str]
    created_at: datetime
    updated_at: datetime
    answered_count: int = 0
    total_questions: int = 0

    class Config:
        from_attributes = True


class AnswerSubmit(BaseModel):
    question_id: str
    answer: str
    notes: Optional[str] = None
    evidence_ids: Optional[list[str]] = None


class AnswerRead(BaseModel):
    id: UUID4
    question_id: str
    answer: str
    notes: Optional[str] = None
    ai_act_references: list[str] = []

    class Config:
        from_attributes = True
