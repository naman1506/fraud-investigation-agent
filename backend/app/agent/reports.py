import json

from app.agent.schemas import Draft, Finding, InvestigationReport
from app.agent.tools.registry import TOOLS
from app.models.entities import now


def offline_draft(state):
    claims = []
    concerns = 0
    for item in state["evidence"]:
        if not item["ok"]:
            continue
        data = item["data"]
        match item["tool"]:
            case "velocity":
                key, flag = "count", data["count"] >= 2 or data["region_changes"] > 0
            case "customer":
                key, flag = "spend_ratio", (data.get("spend_ratio") or 0) > 3
                if key not in data:
                    key, flag = "count", None
            case "device":
                key, flag = "familiar", not data["familiar"] and data["shared"]
            case "merchant":
                key, flag = "dispute_rate", data["dispute_rate"] > 0.025
            case _:
                key, flag = "matches", None
        concerns += int(bool(flag))
        claims.append(
            dict(
                evidence_id=item["id"],
                field=key,
                kind="context" if flag is None else "suspicious" if flag else "legitimate",
            )
        )
    risk = state["prediction"]["risk_level"]
    recommend = (
        "FLAG"
        if concerns >= 2 or (risk == "HIGH" and concerns)
        else "CLEAR"
        if not concerns and risk != "HIGH"
        else "ESCALATE"
    )
    return Draft(
        claims=claims,
        recommendation=recommend,
        confidence="MODERATE" if len(claims) >= 3 else "LOW",
    )


def validate_claims(draft, items):
    registry = {e["id"]: e for e in items if e["ok"]}
    seen = set()
    findings = []
    for claim in draft.claims:
        item = registry.get(claim.evidence_id)
        key = (claim.evidence_id, claim.field)
        if not item or claim.field not in item["data"] or key in seen:
            raise ValueError("Invalid evidence reference")
        seen.add(key)
        value = item["data"][claim.field]
        if claim.field == "matches":
            value = [x["id"] for x in value]
        label = f"{item['tool'].capitalize()} · {claim.field.replace('_', ' ')}"
        findings.append(Finding(**claim.model_dump(), text=f"{label} = {json.dumps(value)}"))
    return findings


def report(state, draft):
    items = state["evidence"]
    findings = validate_claims(draft, items)
    prediction = state["prediction"]
    valid = {f.evidence_id for f in findings}
    missing = [name for name in TOOLS if not any(e["tool"] == name and e["ok"] for e in items)]
    refs = [
        m["id"]
        for e in items
        if e["tool"] == "policy" and e["id"] in valid
        for m in e["data"]["matches"]
    ]
    lead = next((f for f in findings if f.kind == "suspicious"), findings[0])
    actions = {
        "FLAG": "Review for possible fraud",
        "CLEAR": "Consider clearing this payment",
        "ESCALATE": "Request further investigation",
    }
    return InvestigationReport(
        summary=f"{actions[draft.recommendation]}. {lead.text} [{lead.evidence_id}].",
        fraud_probability=prediction["fraud_probability"],
        risk_level=prediction["risk_level"],
        indicators=findings,
        policy_refs=refs,
        recommended_action=draft.recommendation,
        confidence=draft.confidence,
        limitations=["Synthetic history only. SHAP explains model output, not causation."]
        + [f"{e['tool']} unavailable [{e['id']}]" for e in items if not e["ok"]],
        missing_evidence=missing,
        model_version=prediction["model_version"],
        investigated_at=now().isoformat() + "Z",
    )
