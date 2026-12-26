from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.agent.schemas import InvestigationReport, Review, Strict
from app.agent.tools.registry import EvidenceRecord

Identifier = Annotated[str, Field(pattern=r"^TX[A-Z0-9]{5,32}$")]


class Investigate(Strict):
    transaction_id: Identifier


class Payment(Strict):
    customer_id: str = Field(pattern=r"^CU[0-9]{4,12}$")
    merchant_id: str = Field(pattern=r"^ME[0-9]{4,12}$")
    device_id: str = Field(pattern=r"^DV[0-9]{4,12}$")
    amount: float = Field(gt=0, le=1000000, allow_inf_nan=False)
    region: Literal["North", "East", "West", "South", "Central"]
    channel: Literal["App", "Web", "POS"]
    description: str = Field(default="", max_length=240)


class Receipt(BaseModel):
    transaction_id: str
    amount: float
    merchant_category: str
    timestamp: str


class Summary(BaseModel):
    id: str
    transaction_id: str
    amount: float
    merchant: str
    category: str
    created: datetime
    fraud_probability: float | None
    risk_level: str | None
    status: str
    provider: str


class Page(BaseModel):
    items: list[Summary]
    total: int


class Detail(Summary):
    transaction: dict
    prediction: dict | None
    evidence: list[EvidenceRecord]
    report: InvestigationReport | None
    review: Review | None
    trace: list[dict]
    usage: dict | None
    updated: datetime


class Metrics(BaseModel):
    total: int
    pending: int
    high: int
    fraud: int
    risk: dict[str, int]
    activity: list[dict]
    statuses: dict[str, int]


class ModelInfo(BaseModel):
    provider: str
    model: str
    metadata: dict
    embedding: str
    max_tools: int
    environment: str


class EvaluationView(BaseModel):
    id: str
    created: datetime
    size: int
    data: dict
