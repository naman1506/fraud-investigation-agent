from datetime import timedelta
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Header, Query, Request
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session as DB

from app.agent.schemas import InvestigationReport, Review, ReviewInput
from app.core.config import settings
from app.db.session import Session
from app.ml.model import bundle
from app.models.entities import Case, Evaluation, now
from app.models.entities import Transaction as T
from app.schemas.api import (
    Detail,
    EvaluationView,
    Investigate,
    Metrics,
    ModelInfo,
    Page,
    Payment,
    Receipt,
    Summary,
)
from app.services import cases
from app.services.auth import Principal, analyst, current, reviewer

router = APIRouter(prefix="/api/v1", dependencies=[Depends(current)])


def database():
    with Session() as db:
        yield db


Store = Annotated[DB, Depends(database)]
Key = Annotated[
    str | None,
    Header(alias="Idempotency-Key", min_length=1, max_length=100, pattern=r"^[a-zA-Z0-9_.-]+$"),
]


@router.post("/transactions", status_code=201)
def submit(
    body: Payment, db: Store, actor: Annotated[Principal, Depends(analyst)], key: Key = None
) -> Receipt:
    with db.begin():
        row = cases.create_payment(db, body, key)
        return Receipt.model_validate(row.facts)


@router.get("/transactions")
def samples(
    db: Store, q: str = Query("", max_length=34), limit: int = Query(20, ge=1, le=100)
) -> list[Receipt]:
    query = select(T).where(
        ~T.id.in_(select(Case.transaction_id)), T.id.startswith(q.strip().upper(), autoescape=True)
    )
    return [
        Receipt.model_validate(r.facts)
        for r in db.scalars(query.order_by(T.timestamp.desc()).limit(limit))
    ]


@router.post("/cases/investigate", status_code=202)
def investigate(
    body: Investigate,
    request: Request,
    db: Store,
    actor: Annotated[Principal, Depends(analyst)],
    key: Key = None,
) -> Summary:
    with db.begin():
        case, new = cases.enqueue(db, body.transaction_id, key, actor)
        result = cases.summary(case, db.get(T, case.transaction_id))
    if new:
        request.app.state.dispatch.wake.set()
    return Summary(**result)


@router.get("/cases")
def queue(
    db: Store,
    q: str = Query("", max_length=64),
    status: str | None = Query(None, max_length=32),
    risk: Literal["LOW", "MEDIUM", "HIGH"] | None = None,
    sort: Literal["created", "amount", "probability", "id", "status"] = "created",
    direction: Literal["asc", "desc"] = "desc",
    page: int = Query(1, ge=1, le=1000000),
    limit: int = Query(10, ge=1, le=100),
) -> Page:
    query = select(Case, T).join(T)
    if q.strip():
        query = query.where(
            or_(
                Case.id.icontains(q.strip(), autoescape=True),
                T.id.icontains(q.strip(), autoescape=True),
            )
        )
    if status:
        query = query.where(Case.status == status)
    if risk:
        query = query.where(Case.risk == risk)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    field = {
        "amount": T.amount,
        "created": Case.created,
        "id": Case.id,
        "probability": Case.probability,
        "status": Case.status,
    }[sort]
    rows = db.execute(
        query.order_by((field.desc() if direction == "desc" else field.asc()).nullslast(), Case.id)
        .offset((page - 1) * limit)
        .limit(limit)
    )
    return Page(total=total, items=[cases.summary(c, t) for c, t in rows])


@router.get("/cases/{case_id}")
def detail(case_id: str, db: Store) -> Detail:
    return Detail(**cases.detail(db, case_id))


@router.get("/cases/{case_id}/trace")
def trace(case_id: str, db: Store) -> list[dict]:
    return cases.detail(db, case_id)["trace"]


@router.get("/cases/{case_id}/report")
def report(case_id: str, db: Store) -> InvestigationReport:
    item = cases.detail(db, case_id)["report"]
    if not item:
        raise cases.Problem(404, "No validated report available")
    return InvestigationReport.model_validate(item)


@router.post("/cases/{case_id}/review")
def review(
    case_id: str,
    body: ReviewInput,
    request: Request,
    actor: Annotated[Principal, Depends(reviewer)],
) -> Review:
    signed = Review(**body.model_dump(), reviewer=actor.username)
    cases.review(request.app.state.graph, case_id, signed, actor.id)
    return signed


@router.get("/metrics")
def metrics(db: Store, days: int | None = Query(None, ge=1, le=365)) -> Metrics:
    end = now().date()
    start = end - timedelta(days=(days or 7) - 1)

    def counts(column):
        query = select(column, func.count()).group_by(column)
        if days:
            query = query.where(Case.created >= start)
        return dict(db.execute(query).all())

    statuses = counts(Case.status)
    risk = counts(Case.risk)
    activity = {}
    for dt, level, status in db.execute(
        select(Case.created, Case.risk, Case.status).where(Case.created >= start)
    ):
        item = activity.setdefault(dt.date(), {"cases": 0, "high": 0, "fraud": 0, "pending": 0})
        item["fraud"] += int(status == "CONFIRMED_FRAUD")
        item["pending"] += int(status == "AWAITING_REVIEW")
        item["cases"] += 1
        item["high"] += int(level == "HIGH")
    return Metrics(
        total=sum(statuses.values()),
        pending=statuses.get("AWAITING_REVIEW", 0),
        high=risk.get("HIGH", 0),
        fraud=statuses.get("CONFIRMED_FRAUD", 0),
        risk={k: v for k, v in risk.items() if k},
        statuses=statuses,
        activity=[
            dict(
                date=d.isoformat(),
                **activity.get(d, {"cases": 0, "high": 0, "pending": 0, "fraud": 0}),
            )
            for d in (start + timedelta(days=i) for i in range((end - start).days + 1))
        ],
    )


@router.get("/operations")
def operations(request: Request, db: Store) -> dict:
    from app.services.operations import gauges

    active = sum(t.is_alive() for t in request.app.state.dispatch.threads)
    return {
        "http": request.app.state.monitor.snapshot(),
        "queue": gauges(db),
        "local_workers": active,
    }


@router.get("/model/info")
def info() -> ModelInfo:
    return ModelInfo(
        provider=settings.llm_provider,
        model=settings.gemini_model
        if settings.llm_provider == "gemini"
        else "Offline deterministic",
        metadata=bundle()["metadata"],
        embedding=settings.embedding_model,
        max_tools=settings.max_tool_calls,
        environment=settings.app_env,
    )


@router.get("/evaluations")
def evaluations(db: Store) -> list[EvaluationView]:
    return [
        EvaluationView(id=e.id, created=e.created, size=e.size, data=e.data)
        for e in db.scalars(select(Evaluation).order_by(Evaluation.created.desc()).limit(20))
    ]
