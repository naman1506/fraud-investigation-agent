from typing import TypedDict


class State(TypedDict, total=False):
    case_id: str
    transaction_id: str
    transaction: dict
    prediction: dict
    evidence: list[dict]
    plan: dict
    report: dict
    review: dict
    usage: dict
    trace: list[dict]
    provider: str
    manual: bool
    evaluation: bool
    status: str
