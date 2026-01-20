from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import assessments, projects, questionnaires
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="AI Act Compliance Support",
    version="0.1.0",
    docs_url="/api/docs",
    openapi_url="/api/openapi.json",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

api_prefix = settings.api_prefix
app.include_router(projects.router, prefix=api_prefix)
app.include_router(questionnaires.router, prefix=api_prefix)
app.include_router(assessments.router, prefix=api_prefix)
