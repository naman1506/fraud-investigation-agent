from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
)
from sqlalchemy.orm import declarative_base


def now():
    return datetime.now(timezone.utc).replace(tzinfo=None)


Base = declarative_base()
statuses = (
    "QUEUED",
    "INVESTIGATING",
    "AWAITING_REVIEW",
    "CONFIRMED_FRAUD",
    "CONFIRMED_LEGITIMATE",
    "ESCALATED",
    "FAILED",
)


class Record(Base):
    __abstract__ = True
    id = Column(String(64), primary_key=True)
    created = Column(DateTime, default=now, nullable=False, index=True)


class User(Record):
    __tablename__ = "staff_accounts"
    username = Column(String(60), unique=True, nullable=False)
    role = Column(String(16), nullable=False)
    password_hash = Column(String(255), nullable=False)
    enabled = Column(Boolean, nullable=False, default=True)
    failures = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime)
    __table_args__ = (CheckConstraint("role IN ('analyst','reviewer')"),)


class LoginSession(Record):
    __tablename__ = "login_sessions"
    user_id = Column(ForeignKey("staff_accounts.id"), index=True, nullable=False)
    expires = Column(DateTime, nullable=False, index=True)
    last_activity = Column(DateTime, nullable=False)


class AccessEvent(Record):
    __tablename__ = "access_events"
    user_id = Column(ForeignKey("staff_accounts.id"), index=True)
    action = Column(String(32), nullable=False)


class Customer(Record):
    __tablename__ = "customers"
    region = Column(String, nullable=False)
    opened = Column(DateTime, nullable=False)


class Merchant(Record):
    __tablename__ = "merchants"
    category = Column(String, nullable=False)
    risk = Column(Float, nullable=False)


class Device(Record):
    __tablename__ = "devices"
    owner = Column(ForeignKey("customers.id"), nullable=False)


class Transaction(Record):
    __tablename__ = "transactions"
    customer_id = Column(ForeignKey("customers.id"), nullable=False)
    merchant_id = Column(ForeignKey("merchants.id"), nullable=False)
    device_id = Column(ForeignKey("devices.id"), nullable=False)
    timestamp = Column(DateTime, index=True, nullable=False)
    amount = Column(Float, nullable=False)
    region = Column(String, nullable=False)
    facts = Column(JSON, nullable=False)
    request_key = Column(String(100), unique=True)
    __table_args__ = (
        CheckConstraint("amount>0"),
        *(
            Index("ix_history_" + k, k + "_id", "timestamp")
            for k in ("customer", "merchant", "device")
        ),
    )


class Case(Record):
    __tablename__ = "cases"
    submitted_by = Column(ForeignKey("staff_accounts.id"))
    lease_id = Column(String(32))
    lease_until = Column(DateTime, index=True)
    attempts = Column(Integer, server_default="0", nullable=False)
    transaction_id = Column(ForeignKey("transactions.id"), unique=True, nullable=False)
    status = Column(String, index=True, nullable=False)
    probability = Column(Float, index=True)
    risk = Column(String, index=True)
    prediction = Column(JSON)
    provider = Column(String, nullable=False)
    usage = Column(JSON)
    request_key = Column(String(100), unique=True)
    updated = Column(DateTime, default=now, onupdate=now)
    __table_args__ = (CheckConstraint(f"status IN {statuses}"),)


class Child(Record):
    __abstract__ = True
    case_id = Column(ForeignKey("cases.id"), index=True, nullable=False)
    data = Column(JSON, nullable=False)


class Evidence(Child):
    __tablename__ = "evidence"
    tool = Column(String, nullable=False)


class ToolCall(Child):
    __tablename__ = "tool_calls"
    evidence_id = Column(ForeignKey("evidence.id"), unique=True, nullable=False)


class Audit(Child):
    __tablename__ = "audit_events"


class Report(Child):
    __tablename__ = "investigation_reports"
    case_id = Column(ForeignKey("cases.id"), unique=True, nullable=False)


class Decision(Child):
    __tablename__ = "review_decisions"
    reviewer_id = Column(ForeignKey("staff_accounts.id"))
    case_id = Column(ForeignKey("cases.id"), unique=True, nullable=False)


class Metadata(Record):
    __tablename__ = "model_metadata"
    data = Column(JSON, nullable=False)


class Evaluation(Record):
    __tablename__ = "evaluation_runs"
    data = Column(JSON, nullable=False)
    size = Column(Integer, nullable=False)
