"""Google Gemini and Cloud Speech adapters used by the competition build.

Credentials stay on the backend. Gemini uses the Developer API key path or
Vertex Application Default Credentials; Cloud Speech always uses ADC.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from app.providers.contracts import (
    AIDiagnostics,
    EmbeddingResult,
    ProviderOutputError,
    ProviderUnavailableError,
    SpeechToTextResult,
    StructuredExtraction,
    TranslationResult,
)


class _TranslationPayload(BaseModel):
    model_config = ConfigDict(extra="forbid")

    translated_text: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)


class GoogleAIProvider:
    """Shared authenticated transport for Gemini text, JSON, and embeddings."""

    provider_name = "google_gemini"

    def __init__(
        self,
        api_key: str | None,
        model: str,
        embedding_model: str,
        embedding_dimensions: int,
        timeout_seconds: float,
        use_vertex: bool = False,
        cloud_project: str | None = None,
        cloud_location: str = "us-central1",
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.api_key = api_key
        self.model = model.removeprefix("models/")
        self.embedding_model = embedding_model.removeprefix("models/")
        self.embedding_dimensions = embedding_dimensions
        self.timeout_seconds = timeout_seconds
        self.use_vertex = use_vertex
        self.cloud_project = cloud_project
        self.cloud_location = cloud_location
        self.transport = transport

    @property
    def configured(self) -> bool:
        return bool(self.cloud_project) if self.use_vertex else bool(self.api_key)

    def extract_request(self, text: str, language: str | None = None) -> StructuredExtraction:
        system = (
            "Extract development-request facts from citizen input. Preserve uncertainty. "
            "Do not invent locations, numbers, government projects, or evidence."
        )
        prompt = f"Original language: {language or 'unknown'}\nCitizen text:\n{text}"
        payload = self._generate_json(system, prompt, StructuredExtraction.model_json_schema())
        try:
            return StructuredExtraction.model_validate(payload)
        except ValidationError as error:
            raise ProviderOutputError("Gemini returned invalid extraction schema") from error

    def explain_recommendation(self, evidence: dict[str, object]) -> str:
        system = "Explain only the supplied evidence in clear, neutral language. Do not invent metrics or policy decisions."
        text = self._generate_text(system, json.dumps(evidence, ensure_ascii=False))
        if not text.strip():
            raise ProviderOutputError("Gemini returned an empty recommendation explanation")
        return text.strip()

    def translate_text(self, text: str, source_language: str, target_language: str) -> TranslationResult:
        if source_language.casefold() == target_language.casefold():
            return TranslationResult(text, source_language, target_language, 1.0, self.provider_name, self.model)
        schema = _TranslationPayload.model_json_schema()
        payload = self._generate_json(
            "Translate faithfully. Return JSON only. Preserve place names and do not add facts.",
            f"Source language: {source_language}\nTarget language: {target_language}\nText:\n{text}",
            schema,
        )
        try:
            result = _TranslationPayload.model_validate(payload)
        except ValidationError as error:
            raise ProviderOutputError("Gemini returned invalid translation schema") from error
        return TranslationResult(result.translated_text, source_language, target_language, result.confidence, self.provider_name, self.model)

    def embed_text(self, text: str) -> EmbeddingResult:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        if not texts:
            return []
        return [self._embed_one(text) for text in texts]

    def diagnostics(self) -> AIDiagnostics:
        if not self.configured:
            return AIDiagnostics(self.provider_name, False, False, False, True, False, self.model, self.embedding_model, "Google credentials are not configured")
        try:
            payload = self._request("GET", "/models")
            models = payload.get("models", []) if isinstance(payload, dict) else []
            names = {str(item.get("name", "")).removeprefix("models/") for item in models if isinstance(item, dict)}
            return AIDiagnostics(
                self.provider_name,
                True,
                True,
                self.model in names,
                True,
                self.embedding_model in names,
                self.model,
                self.embedding_model,
            )
        except ProviderUnavailableError:
            return AIDiagnostics(self.provider_name, True, False, False, True, False, self.model, self.embedding_model, "Google AI endpoint is unavailable")

    def _embed_one(self, text: str) -> EmbeddingResult:
        payload = self._request(
            "POST",
            f"/models/{self.embedding_model}:embedContent",
            {"content": {"parts": [{"text": text}]}, "outputDimensionality": self.embedding_dimensions},
        )
        values = payload.get("embedding", {}).get("values") if isinstance(payload, dict) else None
        if not isinstance(values, list) or not all(isinstance(value, (int, float)) for value in values):
            raise ProviderOutputError("Gemini embedding response did not contain numeric values")
        if len(values) != self.embedding_dimensions:
            raise ProviderOutputError(f"Gemini returned {len(values)} embedding dimensions; expected {self.embedding_dimensions}")
        return EmbeddingResult([float(value) for value in values], self.embedding_model)

    def _generate_json(self, system: str, prompt: str, schema: dict[str, object]) -> dict[str, object]:
        content = self._generate(system, prompt, {"responseMimeType": "application/json", "responseJsonSchema": schema, "temperature": 0})
        try:
            parsed = json.loads(content)
        except json.JSONDecodeError as error:
            raise ProviderOutputError("Gemini structured output was not valid JSON") from error
        if not isinstance(parsed, dict):
            raise ProviderOutputError("Gemini structured output must be a JSON object")
        return parsed

    def _generate_text(self, system: str, prompt: str) -> str:
        return self._generate(system, prompt, {"temperature": 0})

    def _generate(self, system: str, prompt: str, generation_config: dict[str, object]) -> str:
        payload = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": generation_config,
        }
        response = self._request("POST", f"/models/{self.model}:generateContent", payload)
        try:
            parts = response["candidates"][0]["content"]["parts"]
            text = "".join(str(part["text"]) for part in parts if isinstance(part, dict) and "text" in part)
        except (KeyError, IndexError, TypeError) as error:
            raise ProviderOutputError("Gemini response did not contain candidate text") from error
        if not text.strip():
            raise ProviderOutputError("Gemini response was empty")
        return text

    def _request(self, method: str, path: str, payload: dict[str, object] | None = None) -> dict[str, Any]:
        if not self.configured:
            raise ProviderUnavailableError("Google AI credentials are not configured")
        url, headers = self._url_and_headers(path)
        try:
            with httpx.Client(timeout=self.timeout_seconds, transport=self.transport) as client:
                response = client.request(method, url, headers=headers, json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, OSError, ValueError) as error:
            raise ProviderUnavailableError("Google AI request failed") from error
        if not isinstance(body, dict):
            raise ProviderOutputError("Google AI response must be an object")
        return body

    def _url_and_headers(self, path: str) -> tuple[str, dict[str, str]]:
        if self.use_vertex:
            token = _application_default_token()
            if not self.cloud_project:
                raise ProviderUnavailableError("GOOGLE_CLOUD_PROJECT is required for Vertex AI")
            model_path = path.replace("/models/", "/publishers/google/models/")
            return (
                f"https://{self.cloud_location}-aiplatform.googleapis.com/v1/projects/{self.cloud_project}/locations/{self.cloud_location}{model_path}",
                {"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            )
        return (f"https://generativelanguage.googleapis.com/v1beta{path}", {"x-goog-api-key": self.api_key or "", "Content-Type": "application/json"})


class GoogleGeminiProvider(GoogleAIProvider):
    """Named competition provider alias used in diagnostics and documentation."""


class GoogleGeminiTranslationProvider:
    def __init__(self, google: GoogleAIProvider) -> None:
        self.google = google

    def translate(self, text: str, source_language: str, target_language: str) -> TranslationResult:
        return self.google.translate_text(text, source_language, target_language)


class GoogleSpeechToTextProvider:
    """Synchronous Cloud Speech adapter for short, explicitly supported files."""

    provider_name = "google_cloud_speech"

    _encodings = {
        ".wav": "LINEAR16",
        ".flac": "FLAC",
        ".ogg": "OGG_OPUS",
        ".webm": "WEBM_OPUS",
        ".mp3": "MP3",
        # Expo's Android low-quality preset records 3GP/AMR-NB. It is an
        # intentional mobile-compatible format supported by Cloud Speech.
        ".3gp": "AMR",
        ".amr": "AMR",
    }

    def __init__(self, language_codes: list[str], timeout_seconds: float) -> None:
        self.language_codes = language_codes
        self.timeout_seconds = timeout_seconds

    def transcribe(self, audio_path: Path) -> SpeechToTextResult:
        if audio_path.stat().st_size > 10_000_000:
            raise ProviderOutputError("Google synchronous speech accepts audio files up to 10 MB")
        encoding = self._encodings.get(audio_path.suffix.casefold())
        if not encoding:
            raise ProviderOutputError("Unsupported Google Speech audio format; use WAV, FLAC, OGG, WEBM, MP3, or 3GP/AMR")
        token = _application_default_token()
        config: dict[str, object] = {"encoding": encoding, "languageCode": self.language_codes[0], "enableAutomaticPunctuation": True}
        if len(self.language_codes) > 1:
            config["alternativeLanguageCodes"] = self.language_codes[1:4]
        payload = {"config": config, "audio": {"content": base64.b64encode(audio_path.read_bytes()).decode("ascii")}}
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post("https://speech.googleapis.com/v1/speech:recognize", headers={"Authorization": f"Bearer {token}"}, json=payload)
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, OSError, ValueError) as error:
            raise ProviderUnavailableError("Google Cloud Speech request failed") from error
        results = body.get("results", []) if isinstance(body, dict) else []
        alternatives = [item.get("alternatives", [])[0] for item in results if isinstance(item, dict) and item.get("alternatives")]
        text = " ".join(str(item.get("transcript", "")).strip() for item in alternatives).strip()
        if not text:
            raise ProviderOutputError("Google Cloud Speech returned no transcription")
        confidence_values = [float(item.get("confidence", 0.55)) for item in alternatives]
        return SpeechToTextResult(text, self.language_codes[0].split("-")[0], sum(confidence_values) / len(confidence_values), self.provider_name, "v1")


def _application_default_token() -> str:
    try:
        import google.auth
        from google.auth.transport.requests import Request

        credentials, _ = google.auth.default(scopes=["https://www.googleapis.com/auth/cloud-platform"])
        credentials.refresh(Request())
        if not credentials.token:
            raise ValueError("no token")
        return str(credentials.token)
    except Exception as error:
        raise ProviderUnavailableError("Google application default credentials are unavailable") from error
