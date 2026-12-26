"""Bounded in-process request telemetry and shared database queue gauges."""

from collections import Counter, deque
from threading import Lock
from time import monotonic

from sqlalchemy import func, select

from app.models.entities import Case, ToolCall, now


class Monitor:
    def __init__(self):
        self.lock = Lock()
        self.started = monotonic()
        self.codes = Counter()
        self.times = deque(maxlen=2000)

    def observe(self, status, duration):
        with self.lock:
            self.codes[status] += 1
            self.times.append(duration)

    def snapshot(self):
        with self.lock:
            timings = sorted(self.times)
            total = sum(self.codes.values())
            return dict(
                requests=total,
                server_errors=sum(n for code, n in self.codes.items() if code >= 500),
                rate_limited=self.codes[429],
                uptime_seconds=int(monotonic() - self.started),
                p95_ms=round(timings[(95 * len(timings) - 1) // 100], 2) if timings else None,
                window=len(timings),
            )


def gauges(db):
    counts = dict(db.execute(select(Case.status, func.count()).group_by(Case.status)).all())
    oldest = db.scalar(select(func.min(Case.created)).where(Case.status == "QUEUED"))
    expired = db.scalar(
        select(func.count())
        .select_from(Case)
        .where(Case.status == "INVESTIGATING", Case.lease_until < now())
    )
    retries = db.scalar(select(func.sum(Case.attempts - 1)).where(Case.attempts > 1))
    calls = db.scalar(select(func.count()).select_from(ToolCall))
    return dict(
        queued=counts.get("QUEUED", 0),
        in_progress=counts.get("INVESTIGATING", 0),
        failed=counts.get("FAILED", 0),
        expired_leases=expired,
        recovered_attempts=retries or 0,
        oldest_queued_seconds=max(0, int((now() - oldest).total_seconds())) if oldest else 0,
        tool_calls=calls,
    )
