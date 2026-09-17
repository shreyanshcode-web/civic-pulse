import json

import httpx

from app.providers.google import GoogleGeminiProvider
from app.schemas.requests import InfrastructureType


def _transport(request: httpx.Request) -> httpx.Response:
    if request.url.path.endswith(":generateContent"):
        payload = {
            "intent": "development_request",
            "infrastructure_type": "road",
            "problem_type": "poor_condition",
            "severity": 0.87,
            "urgency": 0.82,
            "affected_services": ["healthcare_access"],
            "location_hints": ["Kishanganj"],
            "confidence": 0.91,
        }
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]})
    if request.url.path.endswith(":embedContent"):
        return httpx.Response(200, json={"embedding": {"values": [0.25, 0.5, 0.75, 1.0]}})
    if request.url.path.endswith("/models"):
        return httpx.Response(200, json={"models": [{"name": "models/gemini-test"}, {"name": "models/embed-test"}]})
    return httpx.Response(404)


def test_google_provider_validates_structured_extraction_embedding_and_diagnostics() -> None:
    provider = GoogleGeminiProvider(
        api_key="not-a-real-key",
        model="gemini-test",
        embedding_model="embed-test",
        embedding_dimensions=4,
        timeout_seconds=5,
        transport=httpx.MockTransport(_transport),
    )

    extraction = provider.extract_request("गांव की सड़क टूट गई है", "hi")
    embedding = provider.embed_text("damaged village road")
    diagnostics = provider.diagnostics()

    assert extraction.infrastructure_type == InfrastructureType.ROAD
    assert extraction.severity == 0.87
    assert embedding.vector == [0.25, 0.5, 0.75, 1.0]
    assert diagnostics.reachable and diagnostics.model_available and diagnostics.embedding_available
