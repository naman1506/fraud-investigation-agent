import pytest
from app.agent.tools.registry import TOOLS, Request, execute
from app.db.session import Session
from app.models.entities import Transaction
from app.retrieval.index import search


@pytest.mark.parametrize("name", TOOLS)
def test_tools(name):
    result = execute(Request(transaction_id="TX0029000", tool=name))
    assert result.ok and result.id and result.data
    with Session() as db:
        t = db.get(Transaction, "TX0029000")
        if name == "customer":
            assert result.data["count"] == t.facts["previous_count"]
        if name == "device":
            assert result.data["familiar"] == t.facts["device_familiar"]
        if name == "velocity":
            assert result.data["count"] == t.facts["velocity"]
        if name == "merchant":
            assert result.data["category"] == t.facts["merchant_category"]
        if name in ("policy", "similar"):
            assert result.data["matches"][0]["similarity"] <= 1.00001
            assert all(
                m.get("decided_at", "") < t.timestamp.isoformat() for m in result.data["matches"]
            )


def test_archive_boundary():
    assert search("cases", "travel", "2025-01-01") == []
    top = search("cases", "travel", "2026-01-01")[0]
    assert all(
        x["decided_at"] < top["decided_at"] for x in search("cases", "travel", top["decided_at"])
    )
