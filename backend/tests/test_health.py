from __future__ import annotations

from datetime import datetime

from fastapi.testclient import TestClient

from app import health as health_module
from app.main import create_app


def _parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def test_health_returns_liveness_payload_and_correlates_request_id() -> None:
    request_id = "test-request-123"
    app = create_app()

    with TestClient(app) as client:
        response = client.get("/health", headers={"X-Request-ID": request_id})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == request_id
    assert response.headers["Cache-Control"] == "no-store"
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == app.state.settings.app_name
    assert payload["environment"] == app.state.settings.app_environment
    assert payload["request_id"] == request_id
    assert _parse_timestamp(payload["timestamp"]).tzinfo is not None


def test_live_health_generates_a_request_id_when_client_omits_one() -> None:
    with TestClient(create_app()) as client:
        response = client.get("/health/live")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["request_id"] == response.headers["X-Request-ID"]
    assert len(payload["request_id"]) >= 16


def test_readiness_is_ready_when_database_check_succeeds(monkeypatch) -> None:
    async def database_is_available() -> None:
        return None

    monkeypatch.setattr(health_module, "check_database", database_is_available)
    monkeypatch.setattr(health_module.settings, "redis_url", None)

    with TestClient(create_app()) as client:
        response = client.get("/health/ready")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ready"
    assert payload["checks"] == {"database": "ok"}
    assert payload["request_id"] == response.headers["X-Request-ID"]


def test_readiness_hides_dependency_exception_details(monkeypatch) -> None:
    async def database_is_unavailable() -> None:
        raise RuntimeError("database password must never be returned")

    monkeypatch.setattr(health_module, "check_database", database_is_unavailable)
    monkeypatch.setattr(health_module.settings, "redis_url", None)

    with TestClient(create_app()) as client:
        response = client.get("/health/ready")

    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "unready"
    assert payload["checks"] == {"database": "unavailable"}
    assert "password" not in response.text
