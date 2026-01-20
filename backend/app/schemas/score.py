from typing import List

from pydantic import BaseModel


class ScoreResponse(BaseModel):
    score: float
    max_score: float
    trust_level: str
    obligations: List[dict]
    evidence_penalties: List[str]

