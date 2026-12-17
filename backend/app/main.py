"""FastAPI application factory for CivicPulse AI."""

from __future__ import annotations

import importlib
import logging
import os
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, ORJSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_request_id, reset_request_id, set_request_id
from app.health import router as health_router
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.services.seed import seed_synthetic_data
import app.models  # noqa: F401 - registers SQLAlchemy models before development schema setup


logger = logging.getLogger(__name__)


def _new_request_id(request: Request) -> str:
    client_request_id = request.headers.get("X-Request-ID", "").strip()
    if 1 <= len(client_request_id) <= 128 and client_request_id.isascii():
        return client_request_id
    return str(uuid.uuid4())


def _error_payload(code: str, message: str, details: Any | None = None) -> dict[str, Any]:
    error: dict[str, Any] = {
        "code": code,
        "message": message,
        "request_id": get_request_id(),
    }
    if details is not None:
        error["details"] = details
    return {"error": error}


def _include_domain_router(app: FastAPI, settings: Settings) -> None:
    """Mount domain routes when the API package is available.

    Domain modules can expose either ``api_router`` or ``router`` from
    ``app.api.router``. This lets the foundation start before feature modules
    are added while preserving one versioned REST prefix.
    """

    try:
        module = importlib.import_module("app.api.router")
    except ModuleNotFoundError as error:
        if error.name not in {"app.api", "app.api.router"}:
            raise
        logger.info("domain router not installed", extra={"event": "domain_router_pending"})
        return

    domain_router = getattr(module, "api_router", None) or getattr(module, "router", None)
    if domain_router is None:
        raise RuntimeError("app.api.router must export 'api_router' or 'router'")
    app.include_router(domain_router, prefix=settings.api_v1_prefix)


def create_app() -> FastAPI:
    """Build the API application without triggering schema mutations."""

    settings = get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        try:
            if settings.auto_create_schema:
                Base.metadata.create_all(bind=engine)
            if settings.data_mode == "synthetic":
                with SessionLocal() as session:
                    seeded = seed_synthetic_data(session)
                logger.info(
                    "synthetic data check completed",
                    extra={"event": "synthetic_seeded", "seed_data_created": seeded},
                )
        except Exception as exc:
            logger.warning(
                "database startup initialization skipped",
                extra={"event": "startup_db_warning", "error": str(exc)},
            )
        logger.info(
            "application started",
            extra={"event": "application_started", "environment": settings.app_environment},
        )
        yield
        logger.info("application stopped", extra={"event": "application_stopped"})

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        default_response_class=ORJSONResponse,
        docs_url="/docs" if settings.enable_docs else None,
        redoc_url="/redoc" if settings.enable_docs else None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
        lifespan=lifespan,
    )
    app.state.settings = settings

    cors_origins = list(settings.cors_origins)
    for extra in (
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
        os.getenv("FRONTEND_URL", ""),
        *os.getenv("ALLOWED_ORIGINS", "").split(","),
    ):
        cleaned = extra.strip().rstrip("/")
        if cleaned and cleaned not in cors_origins:
            cors_origins.append(cleaned)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_origin_regex=r"https://.*\.vercel\.app",
        allow_credentials="*" not in cors_origins,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        expose_headers=["X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next: Any) -> Any:
        request_id = _new_request_id(request)
        token = set_request_id(request_id)
        started_at = time.perf_counter()
        status_code = 500
        try:
            response = await call_next(request)
            status_code = response.status_code
            response.headers["X-Request-ID"] = request_id
            response.headers["Cache-Control"] = "no-store"
            return response
        except Exception:
            logger.exception(
                "unhandled request error",
                extra={"event": "request_failed", "method": request.method, "path": request.url.path},
            )
            raise
        finally:
            logger.info(
                "request completed",
                extra={
                    "event": "request_completed",
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": status_code,
                    "duration_ms": round((time.perf_counter() - started_at) * 1000, 2),
                },
            )
            reset_request_id(token)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=422,
            content=_error_payload("VALIDATION_ERROR", "Request validation failed", jsonable_encoder(exc.errors())),
        )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        detail = exc.detail
        if isinstance(detail, dict):
            message = str(detail.get("message", "Request failed"))
            details = detail.get("details")
            code = str(detail.get("code", f"HTTP_{exc.status_code}"))
        else:
            message = str(detail)
            details = None
            code = f"HTTP_{exc.status_code}"
        return JSONResponse(status_code=exc.status_code, content=_error_payload(code, message, details))

    app.include_router(health_router)
    _include_domain_router(app, settings)
    frontend_dir = Path(__file__).resolve().parents[2]
    if (frontend_dir / "index.html").is_file():
        app.mount("/", StaticFiles(directory=frontend_dir, html=True), name="dashboard")
    return app


app = create_app()
