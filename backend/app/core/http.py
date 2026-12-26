import json
import logging
import time
from collections import defaultdict, deque
from uuid import uuid4

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException

from app.core.config import settings
from app.services.cases import Problem


def install(app):
    logging.basicConfig(level=settings.log_level, format="%(message)s")
    from app.services.operations import Monitor

    app.state.monitor = Monitor()
    app.state.budget = defaultdict(deque)
    # SDK request logs can contain raw URLs, headers or model responses.
    for name in (
        "httpx",
        "httpcore",
        "google.genai",
        "langchain_google_genai",
        "urllib3",
        "sqlalchemy.engine",
    ):
        logging.getLogger(name).setLevel(logging.WARNING)

    def error(request, status, message):
        return JSONResponse(
            {"error": message, "correlation_id": request.state.correlation}, status_code=status
        )

    @app.exception_handler(HTTPException)
    @app.exception_handler(Problem)
    async def handle(request, exc):
        return error(
            request, exc.status if isinstance(exc, Problem) else exc.status_code, exc.detail
        )

    @app.exception_handler(RequestValidationError)
    async def invalid(request, exc):
        item = exc.errors()[0]
        return error(request, 422, "Invalid " + str(item["loc"][-1]))

    @app.exception_handler(IntegrityError)
    async def conflict(request, exc):
        return error(request, 409, "Record already exists or violates a constraint")

    @app.middleware("http")
    async def logged(request: Request, call_next):
        request.state.correlation = uuid4().hex
        start = time.monotonic()
        response = None
        if request.method == "POST":
            origin = request.headers.get("origin")
            if request.headers.get("X-Workspace") != "active" or (
                origin and origin not in settings.cors_origins.split(",")
            ):
                response = error(request, 403, "Invalid browser request")
            scope = "login" if request.url.path == "/api/v1/auth/login" else "write"
            key = (request.client.host if request.client else "local", scope)
            recent = request.app.state.budget[key]
            while recent and recent[0] < start - 60:
                recent.popleft()
            if len(recent) >= (
                min(15, settings.rate_limit) if scope == "login" else settings.rate_limit
            ):
                response = error(request, 429, "Request limit exceeded")
            else:
                recent.append(start)
        try:
            if response is None:
                response = await call_next(request)
        except Exception:
            response = error(request, 500, "Unexpected service error")
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Correlation-ID"] = request.state.correlation
        request.app.state.monitor.observe(response.status_code, (time.monotonic() - start) * 1000)
        logging.info(
            json.dumps(
                dict(
                    correlation=request.state.correlation,
                    method=request.method,
                    route=getattr(request.scope.get("route"), "path", "unknown"),
                    status=response.status_code,
                    ms=round((time.monotonic() - start) * 1000, 1),
                )
            )
        )
        return response

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins.split(","),
        allow_credentials=True,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "Idempotency-Key", "X-Workspace"],
        expose_headers=["X-Correlation-ID"],
    )
