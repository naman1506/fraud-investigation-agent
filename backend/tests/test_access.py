from datetime import timedelta

import pytest
from app.db.session import Session
from app.models.entities import Audit, Decision, LoginSession, User, now
from app.services.auth import provision
from sqlalchemy import select
from test_api import opened, payment, secret, signin

choice = {"decision": "ESCALATED", "notes": "Refer for a second opinion"}


@pytest.mark.parametrize(
    "route",
    [
        "transactions",
        "cases",
        "cases/missing",
        "cases/missing/trace",
        "cases/missing/report",
        "metrics",
        "model/info",
        "evaluations",
    ],
)
def test_session_required(client, route):
    client.cookies.clear()
    assert client.get(route).status_code == 401


def test_independent_roles_and_signed_audit(client):
    path, case = opened(client)
    assert client.post("transactions", json=payment).status_code == 403
    assert (
        client.post(
            "cases/investigate", json={"transaction_id": case["transaction_id"]}
        ).status_code
        == 403
    )
    assert client.post(path + "/review", json={**choice, "reviewer": "other"}).status_code == 422
    signin(client, "analyst")
    assert client.post(path + "/review", json=choice).status_code == 403
    client.cookies.clear()
    assert client.post(path + "/review", json=choice).status_code == 401
    signin(client, "reviewer")
    assert client.get(path).json()["review"] is None
    result = client.post(path + "/review", json=choice)
    assert result.status_code == 200 and result.json()["reviewer"] == "reviewer"
    with Session() as db:
        record = db.scalar(select(Decision).where(Decision.case_id == case["id"]))
        assert db.get(User, record.reviewer_id).username == "reviewer"
        events = db.scalars(select(Audit).where(Audit.case_id == case["id"])).all()
        assert any(a.data.get("actor_id") == record.reviewer_id for a in events)


def test_sessions_and_csrf(client):
    cookie = next(iter(client.cookies.keys()))
    previous = client.cookies[cookie]
    assert client.get("auth/session").json()["role"] == "analyst"
    assert (
        client.post(
            "transactions", headers={"Origin": "https://untrusted.invalid"}, json=payment
        ).status_code
        == 403
    )
    assert client.post("auth/logout", headers={"X-Workspace": ""}).status_code == 403
    assert client.post("auth/logout").status_code == 204
    client.cookies.set(cookie, previous)
    assert client.get("auth/session").status_code == 401
    client.cookies.clear()
    reply = client.post("auth/login", json={"username": "analyst", "password": secret})
    assert secret not in reply.text
    assert "httponly" in reply.headers["set-cookie"].lower()
    assert "samesite=strict" in reply.headers["set-cookie"].lower()
    assert "no-store" in reply.headers["cache-control"]
    with Session() as db:
        session = db.scalar(select(LoginSession))
        assert session.id != client.cookies[cookie]


@pytest.mark.parametrize("field", ["expires", "last_activity"])
def test_expired_sessions(client, field):
    with Session.begin() as db:
        setattr(db.scalar(select(LoginSession)), field, now() - timedelta(days=2))
    assert client.get("cases").status_code == 401


def test_revocation_and_lockout(client):
    provision("analyst", "role", role="reviewer")
    assert client.get("cases").status_code == 401
    signin(client, "analyst")
    assert client.post("transactions", json=payment).status_code == 403
    provision("analyst", "disable")
    assert client.get("cases").status_code == 401
    for _ in range(5):
        result = client.post("auth/login", json=dict(username="reviewer", password="bad"))
        assert result.status_code == 401
    assert (
        client.post("auth/login", json=dict(username="reviewer", password=secret)).status_code
        == 401
    )


def test_same_principal_cannot_review_after_promotion(client):
    path, case = opened(client)
    provision("analyst", "role", role="reviewer")
    signin(client, "analyst")
    assert client.post(path + "/review", json=choice).status_code == 403
    assert client.get(path).json()["status"] == "AWAITING_REVIEW"
    signin(client, "reviewer")
    assert client.post(path + "/review", json=choice).status_code == 200
