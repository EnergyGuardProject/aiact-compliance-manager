from datetime import datetime
from typing import Optional

from pydantic import BaseModel, UUID4


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectRead(BaseModel):
    id: UUID4
    name: str
    description: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True
