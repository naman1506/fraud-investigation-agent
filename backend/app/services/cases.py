import logging
from datetime import timedelta
from uuid import uuid4

from langgraph.types import Command
from sqlalchemy import func, select, update

from app.agent.graph import thread
from app.agent.schemas import Review
from app.core.config import settings
from app.db.session import Session
from app.models.entities import (
    Audit,
    Case,
    Customer,
    Decision,
    Device,
    Evidence,
    Merchant,
    Report,
    ToolCall,
    Transaction,
    now,
)
from data.generator import history


class Problem(Exception):
    def __init__(self, status, detail):
        self.status = status
        self.detail = detail


def required(session, model, key):
    record = session.get(model, key)
    if not record:
        raise Problem(404, f"{model.__name__} not found")
    return record


def create_payment(db, body, key):
    if key:
        existing = db.scalar(select(Transaction).where(Transaction.request_key == key))
        if existing:
            if any(existing.facts.get(k) != v for k, v in body.model_dump().items()):
                raise Problem(409, "Key already used for another transaction")
            return existing
    customer = required(db, Customer, body.customer_id)
    merchant = required(db, Merchant, body.merchant_id)
    required(db, Device, body.device_id)
    latest = db.scalar(select(func.max(Transaction.timestamp)))
    instant = max(now(), latest + timedelta(seconds=1)) if latest else now()
    past = db.scalars(
        select(Transaction)
        .where(Transaction.customer_id == customer.id, Transaction.timestamp < instant)
        .order_by(Transaction.timestamp)
    ).all()
    observations = [{**r.facts, "timestamp": r.timestamp} for r in past]
    uid = "TX" + uuid4().hex[:12].upper()
    facts = dict(
        **body.model_dump(),
        transaction_id=uid,
        merchant_category=merchant.category,
        merchant_risk=merchant.risk,
        currency="USD",
        timestamp=instant.isoformat(),
        home_region=customer.region,
        ip_region=body.region,
        account_age=(instant - customer.opened).days,
        device_familiar=any(t.device_id == body.device_id for t in past),
        merchant_known=any(t.merchant_id == merchant.id for t in past),
        **history(observations, instant),
    )
    row = Transaction(
        id=uid,
        request_key=key,
        timestamp=instant,
        facts={**facts, "dispute": 0},
        **body.model_dump(exclude={"description", "channel"}),
    )
    db.add(row)
    db.flush()
    return row


def audit(db, case, previous, event, **extra):
    db.add(
        Audit(
            id=uuid4().hex,
            case_id=case.id,
            data=dict(
                previous=previous,
                status=case.status,
                event=event,
                time=now().isoformat() + "Z",
                **extra,
            ),
        )
    )


def enqueue(db, tx, key, actor=None):
    required(db, Transaction, tx)
    if key:
        row = db.scalar(select(Case).where(Case.request_key == key))
        if row:
            if row.transaction_id != tx:
                raise Problem(409, "Key already used")
            return row, False
    if db.scalar(select(Case.id).where(Case.transaction_id == tx)):
        raise Problem(409, "Transaction already has a case")
    case = Case(
        id="FI-" + uuid4().hex[:10].upper(),
        transaction_id=tx,
        provider=settings.llm_provider,
        submitted_by=actor.id if actor else None,
        status="QUEUED",
        request_key=key,
    )
    db.add(case)
    db.flush()
    audit(
        db,
        case,
        None,
        "Queued",
        actor_id=actor.id if actor else None,
        actor=actor.username if actor else "synthetic import",
    )
    return case, True


def store_result(db, case, result):
    case.prediction = result["prediction"]
    case.risk = case.prediction["risk_level"]
    case.probability = case.prediction["fraud_probability"]
    case.usage = result["usage"]
    for item in result["evidence"]:
        db.add(Evidence(id=item["id"], case_id=case.id, tool=item["tool"], data=item))
        db.flush()
        db.add(
            ToolCall(
                id=uuid4().hex,
                case_id=case.id,
                evidence_id=item["id"],
                data={k: item[k] for k in ("tool", "minutes", "duration_ms", "ok")},
            )
        )
    if result.get("report"):
        db.add(Report(id=uuid4().hex, case_id=case.id, data=result["report"]))
    case.status = "AWAITING_REVIEW"
    audit(db, case, "INVESTIGATING", "Human review required", steps=result["trace"])


def eligible():
    return (Case.status == "QUEUED") | (
        (Case.status == "INVESTIGATING")
        & ((Case.lease_until.is_(None)) | (Case.lease_until < now()))
    )


def claim(case_id):
    """Atomically acquire queued work or recover a worker whose lease expired."""
    token = uuid4().hex
    with Session.begin() as db:
        changed = db.execute(
            update(Case)
            .where(Case.id == case_id, eligible())
            .values(
                status="INVESTIGATING",
                lease_id=token,
                attempts=Case.attempts + 1,
                lease_until=now() + timedelta(seconds=settings.lease_seconds),
            )
        )
        if not changed.rowcount:
            return None
        case = required(db, Case, case_id)
        if case.attempts > settings.max_job_attempts or case.provider != settings.llm_provider:
            case.status = "FAILED"
            case.lease_id = case.lease_until = None
            audit(db, case, "INVESTIGATING", "Recovery budget exhausted or provider changed")
            return None
        previous = "QUEUED" if case.attempts == 1 else "INVESTIGATING"
        audit(
            db,
            case,
            previous,
            "Investigation started" if case.attempts == 1 else "Recovered expired job",
            attempt=case.attempts,
        )
        return token, dict(
            case_id=case_id, transaction_id=case.transaction_id, provider=case.provider
        )


def release(db, case_id, token):
    # Finalize only while we own this claim. This write serializes publication with takeover.
    changed = db.execute(
        update(Case)
        .where(Case.id == case_id, Case.status == "INVESTIGATING", Case.lease_id == token)
        .values(lease_id=None, lease_until=None)
    )
    return db.get(Case, case_id) if changed.rowcount else None


def run(graph, case_id):
    from app.services.workers import heartbeat

    job = claim(case_id)
    if not job:
        return
    token, initial = job
    try:
        with heartbeat(case_id, token):
            result = resume_investigation(graph, case_id, initial)
        with Session.begin() as db:
            case = release(db, case_id, token)
            if case is not None:
                store_result(db, case, result)
    except Exception as error:
        logging.error("investigation_failed case=%s type=%s", case_id, type(error).__name__)
        with Session.begin() as db:
            case = release(db, case_id, token)
            if case is not None:
                case.status = "FAILED"
                audit(db, case, "INVESTIGATING", "Processing failed", reason=type(error).__name__)


def resume_investigation(graph, case_id, initial):
    config = thread(case_id)
    snapshot = graph.get_state(config)
    if snapshot.values and snapshot.next == ("pause",) and snapshot.interrupts:
        return snapshot.values
    result = graph.invoke(None if snapshot.values else initial, config)
    if not result.get("__interrupt__"):
        raise ValueError("Missing analyst gate")
    return result


def review(graph, case_id, body: Review, actor_id=None):
    config = thread(case_id)
    # Claim inside a transaction. A rollback releases the claim, including on lost checkpoints.
    with Session.begin() as db:
        changed = db.execute(
            update(Case)
            .where(Case.id == case_id, Case.status == "AWAITING_REVIEW")
            .values(status=body.decision)
        )
        case = required(db, Case, case_id)
        if not changed.rowcount:
            raise Problem(409, "Case is not awaiting review")
        if actor_id is not None and case.submitted_by == actor_id:
            raise Problem(403, "Independent review required")
        snapshot = graph.get_state(config)
        if snapshot.interrupts:
            result = graph.invoke(Command(resume=body.model_dump()), config)
        else:
            result = snapshot.values
            if result.get("review") != body.model_dump():
                raise Problem(409, "Checkpoint has a different decision")
            if snapshot.next:
                result = graph.invoke(None, config)
        if result.get("status") != body.decision:
            raise Problem(409, "Review did not complete")
        db.add(
            Decision(id=uuid4().hex, case_id=case.id, data=body.model_dump(), reviewer_id=actor_id)
        )
        audit(
            db,
            case,
            "AWAITING_REVIEW",
            "Analyst decision",
            reviewer=body.reviewer,
            actor_id=actor_id,
        )
        return case


def summary(case, t):
    return dict(
        id=case.id,
        transaction_id=t.id,
        amount=t.amount,
        merchant=t.merchant_id,
        category=t.facts["merchant_category"],
        created=case.created,
        fraud_probability=case.probability,
        risk_level=case.risk,
        status=case.status,
        provider=case.provider,
    )


def detail(db, case_id):
    case = required(db, Case, case_id)
    row = required(db, Transaction, case.transaction_id)

    def children(model):
        return [
            c.data
            for c in db.scalars(
                select(model).where(model.case_id == case_id).order_by(model.created)
            )
        ]

    trace = []
    for item in children(Audit):
        trace.extend(item.pop("steps", []))
        trace.append(item)
    return dict(
        **summary(case, row),
        transaction={k: v for k, v in row.facts.items() if k != "dispute"},
        prediction=case.prediction,
        report=next(iter(children(Report)), None),
        review=next(iter(children(Decision)), None),
        trace=trace,
        evidence=children(Evidence),
        usage=case.usage,
        updated=case.updated,
    )
