from contextlib import asynccontextmanager

from app.agent.graph import checkpoints, workflow
from app.db.session import Session
from app.ml.model import bundle
from app.models.entities import Metadata
from app.retrieval.index import warmup
from app.services.workers import Dispatcher


@asynccontextmanager
async def lifespan(app):
    app.state.retrieval_ok = warmup()
    app.state.budget.clear()
    with checkpoints() as saver:
        app.state.graph = workflow(saver)

        with Session.begin() as db:
            meta = bundle()["metadata"]
            db.merge(Metadata(id=meta["version"], data=meta))
        with Dispatcher(app.state.graph) as dispatch:
            app.state.dispatch = dispatch
            yield
