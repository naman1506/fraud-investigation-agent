from fastapi import FastAPI
from sqlalchemy import text

from app.api.auth import router as auth_router
from app.api.routes import router
from app.api.runtime import lifespan
from app.core.config import settings
from app.core.http import install
from app.db.session import engine

app = FastAPI(title="Fraud Investigation Agent", version="1.0", lifespan=lifespan)
install(app)
app.include_router(auth_router)
app.include_router(router)


@app.get("/health")
def health() -> dict[str, str]:
    with engine.connect() as conn:
        conn.execute(text("select 1"))
    return {"status": "ok", "mode": settings.llm_provider}


@app.get("/ready")
def readiness():
    from fastapi.responses import JSONResponse
    from sqlalchemy import select

    from app.models.entities import Case

    try:
        with engine.connect() as connection:
            connection.execute(select(Case.id).limit(1))
        workers = app.state.dispatch.threads
        if not all(worker.is_alive() for worker in workers):
            raise RuntimeError("Worker unavailable")
        return {"status": "ready", "retrieval": "ready" if app.state.retrieval_ok else "degraded"}
    except Exception:
        return JSONResponse({"status": "unavailable"}, status_code=503)
