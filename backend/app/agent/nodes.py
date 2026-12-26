from langgraph.types import interrupt

from app.agent import planner
from app.agent.schemas import Review
from app.agent.state import State
from app.agent.tools.registry import Request, execute
from app.core.config import settings
from app.db.session import Session
from app.ml.model import predict
from app.models.entities import Transaction, now


def event(state, name, **details):
    return [*state.get("trace", []), dict(event=name, time=now().isoformat() + "Z", **details)]


def load(state: State):
    with Session() as session:
        row = session.get(Transaction, state["transaction_id"])
        if not row:
            raise ValueError("Unknown transaction")
        facts = {
            k: v
            for k, v in row.facts.items()
            if k not in ("dispute", "description", "notes", "scenario", "fraud_label")
        }
    return {"transaction": facts, "trace": event(state, "Transaction loaded")}


def score(state: State):
    return {"prediction": predict(state["transaction"]), "trace": event(state, "XGBoost scored")}


def initialize(state: State):
    return {
        "usage": dict(input=0, output=0, retries=0, unknown=False),
        "evidence": [],
        "trace": event(state, "Investigation opened", provider=state["provider"]),
    }


def select_tool(state: State):
    usage = state["usage"].copy()
    try:
        plan = planner.choose(state, usage)
    except RuntimeError:
        return {"manual": True, "usage": usage, "trace": event(state, "Planner unavailable")}
    return {
        "plan": plan.model_dump(),
        "usage": usage,
        "trace": event(state, "Selected " + plan.tool),
    }


def collect(state: State):
    request = Request(transaction_id=state["transaction_id"], **state["plan"])
    if any(e["tool"] == request.tool for e in state["evidence"]):
        raise ValueError("Repeated tool")
    evidence = execute(request).model_dump()
    return {
        "evidence": [*state["evidence"], evidence],
        "trace": event(state, "Evidence recorded", id=evidence["id"], ok=evidence["ok"]),
    }


def validate(state: State):
    items = state["evidence"]
    valid = len(items) == len({x["id"] for x in items}) and any(x["ok"] for x in items)
    return {
        "manual": state.get("manual", False) or not valid,
        "trace": event(state, "Evidence checked", valid=valid),
    }


def write(state: State):
    usage = state["usage"].copy()
    if not state["manual"]:
        try:
            result = planner.compose(state, usage)
            return {
                "report": result.model_dump(),
                "usage": usage,
                "trace": event(state, "Citations validated"),
            }
        except RuntimeError:
            pass
    return {"manual": True, "usage": usage, "trace": event(state, "Manual investigation required")}


def pause(state: State):
    choice = interrupt({"case_id": state["case_id"], "requires": "human decision"})
    return {"review": Review.model_validate(choice).model_dump()}


def finalize(state: State):
    decision = Review.model_validate(state["review"])
    return {"status": decision.decision, "trace": event(state, "Analyst decision recorded")}


def after_plan(state: State):
    return "validate" if state.get("manual") or state["plan"]["tool"] == "finish" else "collect"


def after_tool(state: State):
    return "validate" if len(state["evidence"]) >= settings.max_tool_calls else "select_tool"
