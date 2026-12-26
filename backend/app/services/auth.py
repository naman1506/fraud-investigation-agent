"""Opaque sessions, password verification and local operator account management."""

import secrets
from datetime import timedelta
from hashlib import sha256
from typing import Literal
from uuid import uuid4

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from fastapi import Depends, Request
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import delete, select, update

from app.agent.schemas import Strict
from app.core.config import settings
from app.db.session import Session
from app.models.entities import AccessEvent, LoginSession, User, now
from app.services.cases import Problem

Role = Literal["analyst", "reviewer"]
COOKIE = "investigation_session"
hasher = PasswordHasher(time_cost=3, memory_cost=19456, parallelism=1)
dummy = hasher.hash(secrets.token_urlsafe(32))


class SignIn(Strict):
    username: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{2,49}$")
    password: SecretStr = Field(min_length=1, max_length=256)


class Principal(BaseModel):
    id: str
    username: str
    role: Role


def digest(token):
    return sha256(token.encode()).hexdigest()


def record(db, uid, action):
    db.add(AccessEvent(id=uuid4().hex, user_id=uid, action=action))


def provision(username, command, password=None, role=None):
    """Only callable by an operator with database access. Never accepts a client role claim."""
    name = SignIn(username=username, password=password or "unused").username.lower()
    if command in ("create", "reset") and (
        not password or not 15 <= len(password) <= 256 or not password.strip()
    ):
        raise ValueError("Use a passphrase between 15 and 256 characters")
    with Session.begin() as db:
        user = db.scalar(select(User).filter_by(username=name).with_for_update())
        if command == "create":
            if user or role not in ("analyst", "reviewer"):
                raise ValueError("Username exists or role missing")
            user = User(id=uuid4().hex, username=name, role=role)
            db.add(user)
        elif not user:
            raise ValueError("Unknown account")
        if command in ("reset", "create"):
            user.password_hash = hasher.hash(password)
            user.enabled = True
            user.failures = 0
            user.locked_until = None
        elif command == "disable":
            user.enabled = False
        elif command == "role" and role in ("analyst", "reviewer"):
            user.role = role
        elif command != "revoke":
            raise ValueError("Unknown operation or missing role")
        db.flush()
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
        record(db, user.id, command + "_" + user.role)
    return user


def sign_in(data):
    name = data.username.lower()
    now_time = now()
    token = secrets.token_urlsafe(32)
    with Session.begin() as db:
        user = db.scalar(select(User).filter_by(username=name).with_for_update())
        try:
            valid = hasher.verify(
                user.password_hash if user else dummy, data.password.get_secret_value()
            )
        except VerifyMismatchError:
            valid = False
        if user and user.enabled and (not user.locked_until or user.locked_until <= now_time):
            if valid:
                user.failures = 0
                user.locked_until = None
                db.execute(delete(LoginSession).where(LoginSession.expires <= now_time))
                db.add(
                    LoginSession(
                        id=digest(token),
                        user_id=user.id,
                        expires=now_time + timedelta(hours=settings.session_hours),
                        last_activity=now_time,
                    )
                )
                record(db, user.id, "signed_in")
                return Principal.model_validate(user, from_attributes=True), token
            db.execute(update(User).where(User.id == user.id).values(failures=User.failures + 1))
            db.refresh(user)
            if user.failures >= 5:
                user.failures = 0
                user.locked_until = now_time + timedelta(minutes=5)
                record(db, user.id, "temporary_lock")
        record(db, user.id if user else None, "login_denied")
    raise Problem(401, "Sign-in failed. Check your credentials or try again later.")


def current(request: Request) -> Principal:
    token = request.cookies.get("__Host-" + COOKIE if settings.secure_cookies else COOKIE)
    if token:
        instant = now()
        with Session.begin() as db:
            row = db.execute(
                select(LoginSession, User)
                .join(User)
                .where(
                    LoginSession.id == digest(token),
                    LoginSession.expires > instant,
                    LoginSession.last_activity > instant - timedelta(minutes=settings.idle_minutes),
                    User.enabled.is_(True),
                )
            ).one_or_none()
            if row:
                session, user = row
                if (
                    request.headers.get("X-Workspace") == "active"
                    and (instant - session.last_activity).total_seconds() >= 30
                ):
                    session.last_activity = instant
                return Principal.model_validate(user, from_attributes=True)
    raise Problem(401, "Please sign in to continue")


def analyst(actor: Principal = Depends(current)):
    if actor.role != "analyst":
        raise Problem(403, "Analyst permission required")
    return actor


def reviewer(actor: Principal = Depends(current)):
    if actor.role != "reviewer":
        raise Problem(403, "Reviewer permission required")
    return actor


def revoke(token):
    if not token:
        return
    with Session.begin() as db:
        session = db.get(LoginSession, digest(token))
        if session:
            record(db, session.user_id, "signed_out")
            db.delete(session)
