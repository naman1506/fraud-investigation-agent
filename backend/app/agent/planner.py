import json
import time
from functools import lru_cache

from langchain_core.messages import HumanMessage, SystemMessage

from app.agent import prompts
from app.agent.reports import offline_draft, report
from app.agent.schemas import Draft, Plan
from app.agent.tools.registry import TOOLS
from app.core.config import settings


@lru_cache
def gemini():
    from langchain_google_genai import ChatGoogleGenerativeAI

    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.google_api_key.get_secret_value(),
        temperature=0,
        timeout=settings.llm_timeout,
        max_retries=0,
    )


def structured(schema, payload, usage):
    prompt = prompts.PLAN if schema is Plan else prompts.REPORT
    llm = gemini().with_structured_output(schema, method="json_schema", include_raw=True)
    result = llm.invoke(
        [SystemMessage(content=prompts.SYSTEM + prompt), HumanMessage(content=json.dumps(payload))]
    )
    tokens = result["raw"].usage_metadata
    if tokens:
        usage["input"] += tokens.get("input_tokens", 0)
        usage["output"] += tokens.get("output_tokens", 0)
    else:
        usage["unknown"] = True
    return schema.model_validate(result["parsed"])


def offline_plan(state, available):
    t = state["transaction"]
    # Change priorities after each observation, including inconclusive lookups.
    flags = {e["tool"]: e["data"] for e in state["evidence"] if e["ok"]}
    unusual = t["region"] != t["home_region"]
    priorities = {
        "device": 5 if not t["device_familiar"] or unusual else 1,
        "customer": 4 if unusual or t["amount"] > 2 * t["previous_average"] else 2,
        "velocity": 6 if t["velocity"] or t["amount"] < 6 else 1,
        "merchant": 5 if t["merchant_risk"] > 0.5 else 1,
        "similar": 3 if state["prediction"]["risk_level"] != "LOW" else 0,
        "policy": 2,
    }
    if flags.get("device", {}).get("shared"):
        priorities["customer"] = 7
        priorities["similar"] = 4
    if flags.get("velocity", {}).get("merchants", 0) > 1:
        priorities["merchant"] = 7
    best = max(available, key=priorities.get)
    if len(flags) >= 2 and priorities[best] < 2:
        best = "finish"
    return Plan(tool=best, minutes=15 if t["amount"] < 6 else 60)


def choose(state, usage):
    used = {e["tool"] for e in state["evidence"]}
    available = [name for name in TOOLS if name not in used]
    if state["provider"] == "fake":
        return offline_plan(state, available)

    def select():
        action = structured(
            Plan, payload(state) | {"available": available + (["finish"] if used else [])}, usage
        )
        if action.tool not in available and not (used and action.tool == "finish"):
            raise ValueError("Invalid selection")
        return action

    return retry(select, usage)


def payload(state):
    # Neither raw notes nor descriptions cross the model boundary.
    return {
        "transaction": {
            k: v for k, v in state["transaction"].items() if k not in ("description", "notes")
        },
        "prediction": state["prediction"],
        "evidence": [safe_item(item) for item in state["evidence"]],
    }


def safe_item(item):
    if "matches" not in item["data"]:
        return item
    # Summaries can contain user-like instructions. Expose identifiers and scores only.
    matches = [
        {k: v for k, v in m.items() if k in ("id", "similarity", "decision", "decided_at")}
        for m in item["data"]["matches"]
    ]
    return {**item, "data": {"matches": matches}}


def compose(state, usage):
    def attempt():
        draft = (
            offline_draft(state)
            if state["provider"] == "fake"
            else structured(Draft, payload(state), usage)
        )
        return report(state, draft)

    return retry(attempt, usage)


def retry(fn, usage):
    for attempt in range(settings.max_llm_retries + 1):
        try:
            return fn()
        except Exception as exc:
            if not isinstance(exc, ValueError):
                usage["unknown"] = True
            if attempt == settings.max_llm_retries:
                raise RuntimeError("Structured investigation failed") from None
            usage["retries"] += 1
            time.sleep(0.25 * 2**attempt)
