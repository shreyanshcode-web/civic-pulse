"""Celery worker configuration for slow, retryable CivicPulse processing."""

from __future__ import annotations

from uuid import UUID

from celery import Celery

from app.core.config import get_settings
from app.db.session import SessionLocal
from app.services.processing import RequestProcessor


settings = get_settings()
broker_url = settings.redis_url or "memory://"
celery_app = Celery("civicpulse", broker=broker_url, backend=broker_url)
celery_app.conf.update(
    task_default_queue="ai",
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    broker_connection_retry_on_startup=True,
)


@celery_app.task(
    bind=True,
    name="civicpulse.process_request",
    autoretry_for=(Exception,),
    retry_backoff=True,
    retry_backoff_max=300,
    retry_kwargs={"max_retries": 3},
)
def process_request_task(self, request_id: str) -> None:
    """Run a pipeline step idempotently from a worker-owned database session."""

    with SessionLocal() as session:
        RequestProcessor().process(session, UUID(request_id))
