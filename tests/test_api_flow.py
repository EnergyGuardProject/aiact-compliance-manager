from pathlib import Path

from app.domain.card_generator import CardGenerator
from app.domain.questionnaire_loader import QuestionnaireLoader


def create_project(client):
    resp = client.post("/api/v1/projects", json={"name": "Proj", "description": "desc"})
    assert resp.status_code == 201
    return resp.json()["id"]


def create_assessment(client, project_id, questionnaire="ai_system"):
    resp = client.post(
        "/api/v1/assessments",
        json={"project_id": project_id, "questionnaire_type": questionnaire},
    )
    assert resp.status_code == 201
    return resp.json()["id"]


def test_routing_and_unknown_handling(client):
    project_id = create_project(client)
    assess_id = create_assessment(client, project_id)

    q1 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    assert q1["id"] == "AS_SCOPE_1"

    client.post(f"/api/v1/assessments/{assess_id}/answer", json={"question_id": q1["id"], "answer": "UNKNOWN"})
    q2 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    assert q2["id"] == "AS_RISK_ANNEX_III"

    score_unknown = client.get(f"/api/v1/assessments/{assess_id}/score").json()["score"]

    assess_yes = create_assessment(client, project_id)
    q1_yes = client.get(f"/api/v1/assessments/{assess_yes}/next").json()
    client.post(f"/api/v1/assessments/{assess_yes}/answer", json={"question_id": q1_yes["id"], "answer": "YES"})
    score_yes = client.get(f"/api/v1/assessments/{assess_yes}/score").json()["score"]

    assert score_yes > score_unknown


def test_routing_to_end_state_out_of_scope(client):
    project_id = create_project(client)
    assess_id = create_assessment(client, project_id)

    q1 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    client.post(f"/api/v1/assessments/{assess_id}/answer", json={"question_id": q1["id"], "answer": "NO"})
    end = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    assert end.get("end_state") == "END_OUT_OF_SCOPE"


def test_evidence_gating_and_penalty_clears_on_upload(client, tmp_path):
    project_id = create_project(client)
    assess_id = create_assessment(client, project_id)

    # answer through to AS_DATA_QUALITY (first three questions to reach it)
    q1 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    client.post(f"/api/v1/assessments/{assess_id}/answer", json={"question_id": q1["id"], "answer": "YES"})
    q2 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    client.post(f"/api/v1/assessments/{assess_id}/answer", json={"question_id": q2["id"], "answer": "YES"})
    q3 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    client.post(f"/api/v1/assessments/{assess_id}/answer", json={"question_id": q3["id"], "answer": "NO"})
    q4 = client.get(f"/api/v1/assessments/{assess_id}/next").json()
    assert q4["id"] == "AS_DATA_QUALITY"
    client.post(f"/api/v1/assessments/{assess_id}/answer", json={"question_id": q4["id"], "answer": "YES"})

    penalties_before = client.get(f"/api/v1/assessments/{assess_id}/score").json()["evidence_penalties"]
    assert "data_management_plan" in penalties_before

    file_path = tmp_path / "evidence.txt"
    file_path.write_text("test")
    with file_path.open("rb") as f:
        client.post(
            f"/api/v1/assessments/{assess_id}/evidence",
            data={"type_key": "data_management_plan", "title": "evidence", "question_id": q4["id"]},
            files={"file": (file_path.name, f, "text/plain")},
        )

    penalties_after = client.get(f"/api/v1/assessments/{assess_id}/score").json()["evidence_penalties"]
    assert "data_management_plan" not in penalties_after


def test_scoring_explainability_and_card_validity(client):
    project_id = create_project(client)
    assess_id = create_assessment(client, project_id)

    end_state = None
    while True:
        nxt = client.get(f"/api/v1/assessments/{assess_id}/next").json()
        if "end_state" in nxt:
            end_state = nxt["end_state"]
            break
        client.post(
            f"/api/v1/assessments/{assess_id}/answer",
            json={"question_id": nxt["id"], "answer": "NO"},
        )
    assert end_state is not None

    score = client.get(f"/api/v1/assessments/{assess_id}/score").json()
    assert score["obligations"], "obligations should be present for explainability"
    assert all("ai_act_refs" in ob for ob in score["obligations"])

    card_resp = client.get(f"/api/v1/assessments/{assess_id}/card")
    assert card_resp.status_code == 200
    card = card_resp.json()["card"]
    assert "card_id" in card and "artifact_type" in card

    CardGenerator().validator.validate(card)
