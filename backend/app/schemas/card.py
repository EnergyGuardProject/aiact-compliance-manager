from pydantic import BaseModel


class CardResponse(BaseModel):
    card: dict
    yaml: str

