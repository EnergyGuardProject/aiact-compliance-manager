from fastapi import APIRouter, Depends

from app.domain.questionnaire_loader import QuestionnaireLoader

router = APIRouter(prefix="/questionnaires", tags=["questionnaires"])


def get_loader() -> QuestionnaireLoader:
    return QuestionnaireLoader()


@router.get("")
def list_questionnaires(loader: QuestionnaireLoader = Depends(get_loader)):
    return loader.list_questionnaires()

