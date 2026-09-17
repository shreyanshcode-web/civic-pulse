"""Queue dispatch that keeps API ingestion independent of Celery availability."""

from __future__ import annotations

import logging
from uuid import UUID

from app.core.config import get_settings


logger = logging.getLogger(__name__)


class QueueUnavailableError(RuntimeError):
    """The durable queue is configured but cannot accept work."""


def enqueue_request_processing(request_id: UUID) -> bool:
    """Dispatch a durable task; no configured queue failure is silently hidden."""

    if not get_settings().redis_url:
        return False
    try:
        from app.workers.celery_app import process_request_task

        process_request_task.delay(str(request_id))
        return True
    except Exception as error:
        logger.exception(
            "queue dispatch failed",
            extra={"event": "queue_dispatch_failed"},
        )
        raise QueueUnavailableError("Redis accepted no processing task") from error
