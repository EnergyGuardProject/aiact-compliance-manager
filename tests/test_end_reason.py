import os
import sys
import tempfile
import pathlib

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / "backend"))

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"
os.environ["STORAGE_ROOT"] = tempfile.mkdtemp(prefix="storage_test_")

from app.db.base import Base  # noqa: E402
from app.db import session as db_session  # noqa: E402
from app.main import app  # noqa: E402

engine = create_engine(
    os.environ["DATABASE_URL"],
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, future=True)


def override_get_session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[db_session.get_session] = override_get_session
Base.metadata.create_all(bind=engine)


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


@pytest.fixture()
def client():
    return TestClient(app)


def create_project(client):
    resp = client.post("/api/v1/projects", json={"name": "proj", "description": "desc"})
    assert resp.status_code == 201
    return resp.json()["id"]


def create_assessment(client, project_id, questionnaire="ai_system"):
    resp = client.post(
        "/api/v1/assessments", json={"project_id": project_id, "questionnaire_type": questionnaire}
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def drive_to_terminal(client, aid, default_answer="NO"):
    while True:
        nxt = client.get(f"/api/v1/assessments/{aid}/next").json()
        if "end_state" in nxt:
            return nxt["end_state"]
        client.post(
            f"/api/v1/assessments/{aid}/answer",
            json={"question_id": nxt["id"], "answer": default_answer},
        )


def fetch_card(client, aid, expect_status=200):
    resp = client.get(f"/api/v1/assessments/{aid}/card")
    assert resp.status_code == expect_status
    return resp.json().get("card") if expect_status == 200 else resp.json()


def test_end_reason_out_of_scope(client):
    pid = create_project(client)
    aid = create_assessment(client, pid, "ai_system")
    q1 = client.get(f"/api/v1/assessments/{aid}/next").json()["id"]
    client.post(f"/api/v1/assessments/{aid}/answer", json={"question_id": q1, "answer": "NO"})
    end = client.get(f"/api/v1/assessments/{aid}/next").json()
    assert end["end_state"] == "END_OUT_OF_SCOPE"
    card = fetch_card(client, aid)
    assert card["end_reason"] == "OUT_OF_SCOPE_CONFIRMED"
    assert card["end_reason_details"]["terminal_question_id"] == q1


def test_end_reason_complete(client):
    pid = create_project(client)
    aid = create_assessment(client, pid, "ai_system")
    end_state = drive_to_terminal(client, aid, default_answer="NO")
    assert end_state is not None
    card = fetch_card(client, aid)
    assert card["end_reason"] in {"COMPLETE", "OUT_OF_SCOPE_CONFIRMED", "EXCLUDED_OTHER", "PROHIBITED_PRACTICE_DETECTED"}
    assert "terminal_question_id" in card["end_reason_details"]


def test_end_reason_pending_review_scope(client):
    pid = create_project(client)
    aid = create_assessment(client, pid, "ai_system")
    q1 = client.get(f"/api/v1/assessments/{aid}/next").json()["id"]
    client.post(f"/api/v1/assessments/{aid}/answer", json={"question_id": q1, "answer": "UNKNOWN"})
    end = client.get(f"/api/v1/assessments/{aid}/next").json()
    assert "end_state" not in end  # still in flow
    resp = client.get(f"/api/v1/assessments/{aid}/card")
    assert resp.status_code == 409
    assert "Assessment not terminal" in resp.json()["detail"]


def test_end_reason_prohibited_vs_excluded_other(client):
    pid = create_project(client)
    aid = create_assessment(client, pid, "ai_system")
    q1 = client.get(f"/api/v1/assessments/{aid}/next").json()["id"]
    client.post(f"/api/v1/assessments/{aid}/answer", json={"question_id": q1, "answer": "YES"})
    q2 = client.get(f"/api/v1/assessments/{aid}/next").json()["id"]
    client.post(f"/api/v1/assessments/{aid}/answer", json={"question_id": q2, "answer": "YES"})
    q3 = client.get(f"/api/v1/assessments/{aid}/next").json()["id"]  # AS_PROHIBITED_CHECK
    client.post(f"/api/v1/assessments/{aid}/answer", json={"question_id": q3, "answer": "YES"})
    end = client.get(f"/api/v1/assessments/{aid}/next").json()
    assert end["end_state"] == "END_EXCLUDED"
    card = fetch_card(client, aid)
    assert card["end_reason"] == "PROHIBITED_PRACTICE_DETECTED"
    assert card["end_reason_details"]["terminal_question_id"] == q3


def test_card_no_answers_conflict(client):
    pid = create_project(client)
    aid = create_assessment(client, pid, "ai_system")
    resp = client.get(f"/api/v1/assessments/{aid}/card")
    assert resp.status_code == 409
    assert "Cannot generate card" in resp.json()["detail"]


def test_unknown_end_state_raises():
    import sys
    import pathlib
    sys.path.append(str(pathlib.Path(__file__).resolve().parents[1] / "backend"))
    from app.domain.end_reason import derive_end_reason, EndReasonError
    with pytest.raises(EndReasonError):
        derive_end_reason("END_SOMETHING_NEW", [{"question_id": "Q", "answer": "YES"}])
