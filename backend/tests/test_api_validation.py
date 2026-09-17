from fastapi.testclient import TestClient

from app.main import create_app


def test_model_validation_error_uses_the_documented_json_error_envelope() -> None:
    """Model-level Pydantic errors may carry a ValueError in their context."""

    with TestClient(create_app()) as client:
        response = client.post("/api/v1/requests", json={"source": "mobile"})

    assert response.status_code == 422
    payload = response.json()
    assert payload["error"]["code"] == "VALIDATION_ERROR"
    assert payload["error"]["message"] == "Request validation failed"
