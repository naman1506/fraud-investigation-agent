from time import sleep

import pytest
from app.core.config import settings
from app.db.session import Session, connect
from app.main import app
from app.models.entities import Base, Customer, Device, Merchant
from app.services.auth import provision
from fastapi.testclient import TestClient

from data.generator import generate


@pytest.fixture
def client(tmp_path, monkeypatch):
    url = "sqlite:///" + (tmp_path / "api.db").as_posix()
    db = connect(url)
    Base.metadata.create_all(db)
    original = Session.kw["bind"]
    Session.configure(bind=db)
    monkeypatch.setattr(settings, "database_url", url)
    _, entities = generate(1, customers=3, devices=3, merchants=3)
    with Session.begin() as session:
        session.add_all(Customer(**r) for r in entities["customers"])
        session.flush()
        session.add_all(Device(**r) for r in entities["devices"])
        session.add_all(Merchant(**r) for r in entities["merchants"])
    for role in ("analyst", "reviewer"):
        provision(role, "create", secret, role)
    try:
        with TestClient(app, base_url="http://test/api/v1/") as http:
            signin(http, "analyst")
            yield http
    finally:
        Session.configure(bind=original)
        db.dispose()


secret = "Test-only credential 4928"


def signin(client, role):
    client.headers["X-Workspace"] = "active"
    assert client.post("auth/login", json={"username": role, "password": secret}).status_code == 200


payment = dict(
    customer_id="CU0001",
    merchant_id="ME0002",
    device_id="DV0001",
    amount=300,
    region="West",
    channel="App",
)


def opened(client, body=payment):
    headers = {"Idempotency-Key": "unique"}
    tx = client.post("transactions", json=body, headers=headers)
    assert tx.status_code == 201, tx.text
    assert tx.json() == client.post("transactions", json=body, headers=headers).json()
    request = {"transaction_id": tx.json()["transaction_id"]}
    case = client.post("cases/investigate", json=request, headers=headers)
    assert case.status_code == 202, case.text
    assert client.post("cases/investigate", json=request).status_code == 409
    route = "cases/" + case.json()["id"]
    for _ in range(300):
        detail = client.get(route).json()
        if detail["status"] not in ("QUEUED", "INVESTIGATING"):
            break
        sleep(0.1)
    assert detail["status"] == "AWAITING_REVIEW", detail
    signin(client, "reviewer")
    return route, detail


def test_api(client):
    path, case = opened(client)
    assert case["report"] == client.get(path + "/report").json()
    assert case["trace"] == client.get(path + "/trace").json()
    assert client.get("metrics").json()["pending"] == 1
    assert client.get("cases?status=AWAITING_REVIEW").json()["total"] == 1
    assert case["evidence"] and case["prediction"] and "dispute" not in case["transaction"]
    review = dict(decision="CONFIRMED_LEGITIMATE", notes="Verified usual spending")
    assert client.post(path + "/review", json=review | {"notes": " "}).status_code == 422
    assert client.post(path + "/review", json=review).status_code == 200
    assert client.post(path + "/review", json=review).status_code == 409
    final = client.get(path).json()
    assert (
        final["review"] == review | {"reviewer": "reviewer"}
        and final["trace"][-1]["previous"] == "AWAITING_REVIEW"
    )
    assert final["status"] == review["decision"]


def test_bad_requests(client):
    for data in ({"amount": -5}, {"customer_id": "CU9999"}, {"fraud_label": 1}):
        assert client.post("transactions", json=payment | data).status_code in (404, 422)
    response = client.post("cases/investigate", json={"transaction_id": "bad"})
    assert (
        response.status_code == 422
        and response.headers["X-Correlation-ID"] == response.json()["correlation_id"]
    )
