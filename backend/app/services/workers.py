"""SQL-backed work queue. A crash leaves recoverable work in the case ledger."""

import logging
from contextlib import contextmanager
from datetime import timedelta
from threading import Event, Thread

from sqlalchemy import select, update

from app.core.config import settings
from app.db.session import Session
from app.models.entities import Case, now

logger = logging.getLogger(__name__)


@contextmanager
def heartbeat(case_id, token):
    stopping = Event()

    def renew():
        while not stopping.wait(settings.lease_seconds / 3):
            try:
                with Session.begin() as db:
                    touched = db.execute(
                        update(Case)
                        .where(
                            Case.id == case_id,
                            Case.lease_id == token,
                            Case.status == "INVESTIGATING",
                        )
                        .values(lease_until=now() + timedelta(seconds=settings.lease_seconds))
                    )
                    if not touched.rowcount:
                        return
            except Exception as exc:
                logger.warning("heartbeat_failed case=%s type=%s", case_id, type(exc).__name__)

    keeper = Thread(target=renew, daemon=True, name="claim-heartbeat")
    keeper.start()
    try:
        yield
    finally:
        stopping.set()
        keeper.join()


class Dispatcher:
    def __init__(self, graph):
        self.graph = graph
        self.stopping = Event()
        self.wake = Event()
        self.threads = [
            Thread(target=self.worker, name=f"case-worker-{i}", daemon=True)
            for i in range(settings.investigation_workers)
        ]

    def __enter__(self):
        for worker in self.threads:
            worker.start()
        return self

    def __exit__(self, *args):
        self.stopping.set()
        self.wake.set()
        for worker in self.threads:
            worker.join()

    def worker(self):
        from app.services.cases import eligible, run

        while not self.stopping.is_set():
            try:
                with Session() as db:
                    uid = db.scalar(
                        select(Case.id).where(eligible()).order_by(Case.created, Case.id).limit(1)
                    )
                if uid:
                    run(self.graph, uid)
                    continue
            except Exception as exc:
                logger.error("queue_unavailable type=%s", type(exc).__name__)
            self.wake.wait(2)
            self.wake.clear()
