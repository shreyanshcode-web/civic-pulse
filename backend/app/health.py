"""Unauthenticated liveness and dependency-readiness endpoints."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from redis.asyncio import Redis

from app.core.config import get_settings
from app.core.logging import get_request_id
from app.db.session import check_database


router = APIRouter(tags=["health"])
logger = logging.getLogger(__name__)
settings = get_settings()


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str
    environment: str
    timestamp: datetime
    request_id: str | None = None


class ReadinessResponse(BaseModel):
    status: Literal["ready", "unready"]
    checks: dict[str, Literal["ok", "unavailable"]]
    timestamp: datetime
    request_id: str | None = None


def _health_response() -> HealthResponse:
    return HealthResponse(
        status="ok",
        service=settings.app_name,
        environment=settings.app_environment,
        timestamp=datetime.now(UTC),
        request_id=get_request_id(),
    )


@router.get("/health", response_model=HealthResponse, include_in_schema=False)
async def health() -> HealthResponse:
    """Return process liveness without waiting on external dependencies."""

    return _health_response()


@router.get("/health/live", response_model=HealthResponse, include_in_schema=False)
async def health_live() -> HealthResponse:
    """Return process liveness for container orchestrators."""

    return _health_response()


async def _check_redis() -> None:
    if not settings.redis_url:
        return

    client = Redis.from_url(settings.redis_url, decode_responses=True)
    try:
        await client.ping()
    finally:
        await client.aclose()


@router.get("/health/ready", response_model=ReadinessResponse, include_in_schema=False)
async def health_ready() -> ReadinessResponse | JSONResponse:
    """Report dependency readiness while keeping detailed failures out of clients."""

    checks: dict[str, object] = {"database": check_database()}
    if settings.redis_url:
        checks["redis"] = _check_redis()

    names = list(checks)
    results = await asyncio.gather(*checks.values(), return_exceptions=True)
    statuses: dict[str, Literal["ok", "unavailable"]] = {}
    failed_dependencies: list[str] = []

    for name, result in zip(names, results, strict=True):
        if isinstance(result, BaseException):
            statuses[name] = "unavailable"
            failed_dependencies.append(name)
            logger.warning(
                "dependency readiness check failed",
                extra={"event": "health_check_failed", "dependency": name},
                exc_info=result,
            )
        else:
            statuses[name] = "ok"

    payload = ReadinessResponse(
        status="ready" if not failed_dependencies else "unready",
        checks=statuses,
        timestamp=datetime.now(UTC),
        request_id=get_request_id(),
    )
    if failed_dependencies:
        return JSONResponse(status_code=503, content=payload.model_dump(mode="json"))
    return payload
