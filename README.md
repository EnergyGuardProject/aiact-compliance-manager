# AI Act Compliance Support Platform (EnergyGuard)

File-driven AI Act (Regulation EU 2024/1689) support for EnergyGuard testing/experimentation. YAML questionnaires, rules, and schemas remain the canonical inputs; the backend layers API, persistence, scoring, evidence handling, and Compliance Card generation on top.

> Non-binding readiness support only. No certification or legal advice.

## What's Included
- Canonical spec: `questionnaires/`, `rules/`, `schemas/`, `docs/`
- Backend: FastAPI + SQLAlchemy/Postgres (`backend/app`)
- Evidence-aware workflow + Compliance Card generator (JSON Schema validated)
- Simple text overlay + help overrides to present user-friendly questions

## Run locally (Docker)
```bash
cp .env.example .env
docker-compose up --build
```
- API: http://localhost:8000/api/docs
- Postgres: localhost:5432 (ai_act/ai_act)

### Run without Docker
```bash
python -m venv .venv
. .venv/bin/activate  # or .venv\\Scripts\\activate on Windows
pip install -r backend/requirements.txt
cd backend
alembic upgrade head
uvicorn app.main:app --reload --app-dir .
```

## Database migrations
Alembic is bundled. Containers run `alembic upgrade head` automatically. For local dev:
```bash
cd backend
alembic upgrade head
```

## Key Endpoints (`/api/v1`)
- `POST /projects` – create project
- `GET /questionnaires` – list available questionnaires
- `POST /assessments` – start assessment (project_id + questionnaire_type)
- `GET /assessments/{id}` – assessment summary
- `GET /assessments/{id}/next` – next question (ui_question + help + routing preview)
- `POST /assessments/{id}/answer` – submit YES/NO/UNKNOWN
- `POST /assessments/{id}/evidence` – upload evidence + metadata
- `GET /assessments/{id}/score` – explainable scoring + obligations
- `GET /assessments/{id}/card` – draft Compliance Card (JSON + YAML)

## Question overlays & evidence
- Friendly UI text overrides: `questionnaires/_shared/simple_text_overrides.yaml`
- Help overrides: `questionnaires/_shared/help_overrides.yaml`
- Evidence catalog: `questionnaires/_shared/evidence_catalog.yaml`
- Canonical legal/long text stays in questionnaire YAML; UI defaults to simplified text when no override exists.

## Notes
- Storage: local filesystem by default (`STORAGE_ROOT`), S3 adapter stub included.
- Trust levels: Explorer, Prepared, Validated (non-certifying).
- Scoring uses `rules/scoring.yaml`; obligations map in `rules/obligations.yaml`. Unknown answers penalized less than NO. Missing required evidence reduces readiness.
- Optional seed helper: `python -m app.seed` (runs inside `backend` with DB available).
