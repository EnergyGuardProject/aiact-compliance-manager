from datetime import datetime
from typing import Any, Dict, Optional

from pydantic import BaseModel, Field, UUID4

from app.db.models import EvidenceStatus


class EvidenceCreate(BaseModel):
    question_id: Optional[str] = None
    type_key: str
    title: str
    description: Optional[str] = None
    metadata: Optional[Dict[str, Any]] = None


class EvidenceRead(BaseModel):
    id: UUID4
    question_id: Optional[str]
    type_key: str
    title: str
    description: Optional[str]
    filename: Optional[str]
    status: EvidenceStatus
    metadata: Optional[Dict[str, Any]] = Field(default=None, validation_alias="meta")
    created_at: datetime

    class Config:
        from_attributes = True
        populate_by_name = True
