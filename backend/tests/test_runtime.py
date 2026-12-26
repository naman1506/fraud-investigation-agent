from app.db.session import Session
from app.main import app
from app.models.entities import Audit, Case, Decision
from fastapi.testclient import TestClient
from sqlalchemy import select
from test_api import opened, signin


def test_http_restart(client):
    route, item = opened(client)
    # New lifespan creates a new saver and a fresh graph.
    with TestClient(app, base_url="http://test/api/v1/") as restarted:
        signin(restarted, "reviewer")
        response = restarted.post(
            route + "/review",
            json=dict(decision="ESCALATED", notes="Follow up in person"),
        )
        assert response.status_code == 200
    with Session() as db:
        assert db.get(Case, item["id"]).status == "ESCALATED"
        assert (
            db.scalar(select(Decision).where(Decision.case_id == item["id"])).data["notes"]
            == "Follow up in person"
        )
        assert any(
            a.data["status"] == "ESCALATED"
            for a in db.scalars(select(Audit).where(Audit.case_id == item["id"]))
        )


def test_secrets(client):
    config = client.get("model/info")
    assert config.status_code == 200
    assert all(
        name not in config.text.lower() for name in ("google_api_key", "database_url", "password")
    )
    assert client.get("cases/missing").status_code == 404
    assert client.get("cases?page=-1").status_code == 422
    assert client.get("cases?risk=UNKNOWN").status_code == 422
