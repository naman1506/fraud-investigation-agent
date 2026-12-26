import pytest
from app.agent import planner
from app.agent.graph import checkpoints, thread, workflow
from app.agent.reports import validate_claims
from app.agent.schemas import Draft, Plan, Review
from app.core.config import settings
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command


def start(tx="TX0029000", provider="fake"):
    return dict(case_id="demo", transaction_id=tx, provider=provider)


def test_persistence(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "database_url", "sqlite:///" + (tmp_path / "test.db").as_posix())
    with checkpoints() as saver:
        result = workflow(saver).invoke(start(), thread("demo"))
        assert result["__interrupt__"] and "status" not in result and result["report"]
        assert "fraud_label" not in result["transaction"]
        assert len(result["evidence"]) == len({e["tool"] for e in result["evidence"]}) <= 6
    with checkpoints() as saver:
        result = workflow(saver).invoke(
            Command(
                resume=Review(
                    decision="ESCALATED", reviewer="demo", notes="Need more evidence"
                ).model_dump()
            ),
            thread("demo"),
        )
        assert result["status"] == "ESCALATED"


def test_invalid_citation():
    with pytest.raises(ValueError):
        Draft.model_validate({})
    draft = Draft(
        claims=[dict(evidence_id="fake", field="uses", kind="context")],
        recommendation="CLEAR",
        confidence="LOW",
    )
    with pytest.raises(ValueError):
        validate_claims(draft, [])


@pytest.mark.parametrize("outage", [True, False])
def test_failure(monkeypatch, outage):
    def bad(schema, payload, usage):
        if outage:
            raise TimeoutError()
        if schema is Plan:
            return Plan(tool="customer" if not payload["evidence"] else "finish")
        return Draft(
            claims=[dict(evidence_id="FAKE", field="count", kind="context")],
            recommendation="FLAG",
            confidence="HIGH",
        )

    monkeypatch.setattr(planner, "structured", bad)
    result = workflow(InMemorySaver()).invoke(start(provider="gemini"), thread("demo"))
    assert result["manual"] and "report" not in result and result["__interrupt__"]
    assert result["usage"]["retries"] == settings.max_llm_retries
    assert bool(result["evidence"]) != outage


def test_paths():
    graph = workflow(InMemorySaver())
    routes = set()
    for i in range(29000, 29008):
        result = graph.invoke(start(f"TX00{i}"), thread(str(i)))
        routes.add(tuple(e["tool"] for e in result["evidence"]))
    assert len(routes) > 1
