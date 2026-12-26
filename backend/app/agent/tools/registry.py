from concurrent.futures import ThreadPoolExecutor
from time import perf_counter
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app.core.config import settings
from app.db.session import Session
from app.models.entities import Transaction as T
from app.retrieval.index import describe, search

Name = Literal["customer", "device", "merchant", "similar", "policy", "velocity"]


class Request(BaseModel):
    model_config = ConfigDict(extra="forbid")
    transaction_id: str = Field(pattern=r"^TX[A-Z0-9]{5,32}$")
    tool: Name
    minutes: Literal[15, 60, 1440] = 60


class History(BaseModel):
    count: int
    mean: float
    regions: list[str]
    spend_ratio: float | None
    recent_count: int
    last_five_average: float | None


class DeviceInfo(BaseModel):
    familiar: bool
    accounts: int
    uses: int
    shared: bool
    last_seen: str | None


class MerchantInfo(BaseModel):
    category: str
    count: int
    chargebacks: int
    last_day: int
    risk: float
    dispute_rate: float


class Velocity(BaseModel):
    minutes: int
    count: int
    total: float
    merchants: int
    devices: int
    region_changes: int
    per_hour: float


class Match(BaseModel):
    id: str
    similarity: float
    summary: str
    decision: str | None = None
    decided_at: str | None = None


class Retrieval(BaseModel):
    matches: list[Match]


class EvidenceRecord(BaseModel):
    id: str = Field(default_factory=lambda: "EV" + uuid4().hex[:12])
    tool: Name
    ok: bool
    data: dict
    duration_ms: float
    minutes: int | None = None


def customer(session, t, prior, minutes) -> History:
    rows = session.scalars(prior.where(T.customer_id == t.customer_id)).all()
    avg = sum(x.amount for x in rows) / max(1, len(rows))
    return History(
        count=len(rows),
        mean=round(avg, 2),
        regions=sorted({x.region for x in rows}),
        spend_ratio=round(t.amount / avg, 2) if rows else None,
        recent_count=sum((t.timestamp - x.timestamp).total_seconds() < 86400 for x in rows),
        last_five_average=round(sum(x.amount for x in rows[:5]) / min(5, len(rows)), 2)
        if rows
        else None,
    )


def device(session, t, prior, minutes) -> DeviceInfo:
    rows = session.scalars(prior.where(T.device_id == t.device_id)).all()
    accounts = {x.customer_id for x in rows}
    return DeviceInfo(
        familiar=t.customer_id in accounts,
        accounts=len(accounts),
        uses=len(rows),
        shared=len(accounts | {t.customer_id}) > 1,
        last_seen=rows[0].timestamp.isoformat() if rows else None,
    )


def merchant(session, t, prior, minutes) -> MerchantInfo:
    rows = session.scalars(prior.where(T.merchant_id == t.merchant_id)).all()
    count = sum(x.facts["dispute"] for x in rows)
    return MerchantInfo(
        count=len(rows),
        category=t.facts["merchant_category"],
        risk=t.facts["merchant_risk"],
        last_day=sum((t.timestamp - x.timestamp).total_seconds() <= 86400 for x in rows),
        chargebacks=count,
        dispute_rate=round(count / max(len(rows), 1), 4),
    )


def velocity(session, t, prior, minutes) -> Velocity:
    from datetime import timedelta

    rows = session.scalars(
        prior.where(
            T.customer_id == t.customer_id, T.timestamp >= t.timestamp - timedelta(minutes=minutes)
        )
    ).all()
    regions = [t.region] + [x.region for x in rows]
    return Velocity(
        minutes=minutes,
        count=len(rows),
        total=round(sum(x.amount for x in rows), 2),
        merchants=len({x.merchant_id for x in rows}),
        devices=len({x.device_id for x in rows}),
        region_changes=sum(a != b for a, b in zip(regions, regions[1:])),
        per_hour=len(rows) * 60 / minutes,
    )


def similar(session, t, prior, minutes) -> Retrieval:
    return Retrieval(matches=search("cases", describe(t.facts), t.timestamp.isoformat()))


def policy(session, t, prior, minutes) -> Retrieval:
    return Retrieval(matches=search("policies", describe(t.facts), t.timestamp.isoformat(), 2))


TOOLS = {f.__name__: f for f in (customer, device, merchant, similar, policy, velocity)}
pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="evidence")


def lookup(request: Request):
    with Session() as session:
        t = session.get(T, request.transaction_id)
        if not t:
            raise ValueError("Unknown transaction")
        prior = select(T).where(T.timestamp < t.timestamp).order_by(T.timestamp.desc())
        result = TOOLS[request.tool](session, t, prior, request.minutes)
        return result.model_dump(exclude_none=True)


def execute(request: Request) -> EvidenceRecord:
    start = perf_counter()
    job = pool.submit(lookup, request)
    try:
        data = job.result(timeout=settings.tool_timeout)
        success = True
    except Exception as error:
        job.cancel()
        success = False
        data = {"error": "Timed out" if isinstance(error, TimeoutError) else "Evidence unavailable"}
    return EvidenceRecord(
        tool=request.tool,
        ok=success,
        data=data,
        minutes=request.minutes if request.tool == "velocity" else None,
        duration_ms=(perf_counter() - start) * 1000,
    )
