"""Small Redis-backed fixed-window limiter for intake endpoints."""

from __future__ import annotations

from fastapi import HTTPException, Request, status
from redis import Redis

from app.core.config import Settings


def enforce_submission_rate_limit(request: Request, settings: Settings) -> None:
    """Limit a source address when Redis is configured; local dev remains usable."""

    if not settings.redis_url:
        return
    client_host = request.client.host if request.client else "unknown"
    key = f"civicpulse:rate-limit:requests:{client_host}"
    try:
        client = Redis.from_url(settings.redis_url, decode_responses=True, socket_connect_timeout=1, socket_timeout=1)
        count = client.incr(key)
        if count == 1:
            client.expire(key, 60)
        client.close()
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "RATE_LIMIT_STORE_UNAVAILABLE", "message": "Request intake is temporarily unavailable"},
        ) from error
    if count > settings.rate_limit_requests_per_minute:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "RATE_LIMITED", "message": "Too many submissions; try again shortly"},
            headers={"Retry-After": "60"},
        )
