"""Run separately from HTTP when INVESTIGATION_WORKERS=0 on the API host."""

import signal
from threading import Event

from app.agent.graph import checkpoints, workflow
from app.core.config import settings
from app.ml.model import bundle
from app.retrieval.index import warmup
from app.services.workers import Dispatcher


def main():
    if settings.investigation_workers < 1:
        raise SystemExit("Set INVESTIGATION_WORKERS to a positive count on the worker.")
    if settings.database_url.startswith("sqlite:"):
        raise SystemExit("Use PostgreSQL for standalone workers.")
    stop = Event()

    def shutdown(*_):
        stop.set()

    signal.signal(signal.SIGTERM, shutdown)
    signal.signal(signal.SIGINT, shutdown)
    bundle()
    warmup()
    with checkpoints() as saver, Dispatcher(workflow(saver)):
        stop.wait()


if __name__ == "__main__":
    main()
