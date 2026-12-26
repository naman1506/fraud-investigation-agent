from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.tools.registry import Name


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class Plan(Strict):
    tool: Literal["customer", "device", "merchant", "similar", "velocity", "policy", "finish"]
    minutes: Literal[15, 60, 1440] = 60


class Claim(Strict):
    evidence_id: str
    field: str
    kind: Literal["suspicious", "legitimate", "context"]


class Draft(Strict):
    claims: list[Claim] = Field(min_length=1, max_length=16)
    recommendation: Literal["FLAG", "CLEAR", "ESCALATE"]
    confidence: Literal["LOW", "MODERATE", "HIGH"]


class Finding(Claim):
    text: str


class InvestigationReport(Strict):
    summary: str
    fraud_probability: float = Field(ge=0, le=1)
    risk_level: Literal["HIGH", "MEDIUM", "LOW"]
    indicators: list[Finding] = Field(min_length=1)
    policy_refs: list[str]
    recommended_action: Literal["FLAG", "CLEAR", "ESCALATE"]
    confidence: Literal["LOW", "MODERATE", "HIGH"]
    limitations: list[str]
    missing_evidence: list[Name]
    model_version: str
    investigated_at: str


class ReviewInput(Strict):
    decision: Literal["CONFIRMED_FRAUD", "CONFIRMED_LEGITIMATE", "ESCALATED"]
    notes: str = Field(min_length=3, max_length=1500)


class Review(ReviewInput):
    reviewer: str = Field(min_length=2, max_length=60, pattern=r"^[\w .-]+$")
