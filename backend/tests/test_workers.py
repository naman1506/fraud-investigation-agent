from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from app.agent.graph import thread
from app.core.config import settings
from app.db.session import Session
from app.models.entities import Audit, Case, now
from app.services import cases
from sqlalchemy import select
from test_api import payment


def queue_job(client):

    tx = client.post("transactions", json=payment).json()
    with Session.begin() as db:
        row, _ = cases.enqueue(db, tx["transaction_id"], None)
    return row.id


def test_observability_and_analyst_gate(client):
    from test_api import opened

    path, case = opened(client)
    assert client.get("http://test/ready").status_code == 200
    assert client.get("operations").json()["queue"]["tool_calls"] == len(case["evidence"])
    assert client.app.state.graph.get_state(thread(case["id"])).interrupts
    assert client.get(path).json()["review"] is None


def test_lost_lease_cannot_commit(client, monkeypatch):

    # Stop the fixture's poller so two explicit claimers can be synchronized.
    client.app.state.dispatch.stopping.set()
    client.app.state.dispatch.wake.set()
    for worker in client.app.state.dispatch.threads:
        worker.join(10)
    uid = queue_job(client)
    with ThreadPoolExecutor(2) as pool:
        winners = [r for r in pool.map(cases.claim, [uid, uid]) if r]
    assert len(winners) == 1
    token, initial = winners[0]
    assert cases.claim(uid) is None
    graph = client.app.state.graph
    graph.invoke(initial, thread(uid))
    with Session.begin() as db:
        db.get(Case, uid).lease_until = now() - timedelta(seconds=1)
    cases.run(graph, uid)
    with Session.begin() as db:
        assert cases.release(db, uid, token) is None
        case = db.get(Case, uid)
        assert case.status == "AWAITING_REVIEW" and case.attempts == 2
        assert case.lease_id is None
        assert len(db.scalars(select(Audit).where(Audit.case_id == uid)).all()) == 4
    assert client.get("operations").json()["queue"]["recovered_attempts"] == 1


def test_bounded_recovery(client):
    client.app.state.dispatch.stopping.set()
    client.app.state.dispatch.wake.set()
    for worker in client.app.state.dispatch.threads:
        worker.join(10)
    uid = queue_job(client)
    with Session.begin() as db:
        case = db.get(Case, uid)
        case.status = "INVESTIGATING"
        case.attempts = settings.max_job_attempts
    assert cases.claim(uid) is None
    with Session() as db:
        assert db.get(Case, uid).status == "FAILED"
