"""Provider-neutral contracts. Domain services depend on these only."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.requests import InfrastructureType


class ProviderError(RuntimeError):
    """Base exception for a failed provider operation."""


class ProviderUnavailableError(ProviderError):
    """A local provider or model cannot currently serve a request."""


class ProviderOutputError(ProviderError):
    """A provider returned output that fails CivicPulse validation."""


class StructuredExtraction(BaseModel):
    """Strict, language-neutral contract for locally inferred request meaning."""

    model_config = ConfigDict(extra="forbid")

    intent: str = Field(min_length=1, max_length=80)
    infrastructure_type: InfrastructureType
    problem_type: str = Field(min_length=1, max_length=80)
    severity: float = Field(ge=0, le=1)
    urgency: float = Field(ge=0, le=1)
    affected_services: list[str] = Field(default_factory=list, max_length=20)
    location_hints: list[str] = Field(default_factory=list, max_length=10)
    confidence: float = Field(ge=0, le=1)


@dataclass(frozen=True)
class LanguageDetection:
    language: str
    confidence: float
    provider: str
    model_version: str


@dataclass(frozen=True)
class TranslationResult:
    text: str
    source_language: str
    target_language: str
    confidence: float
    provider: str
    model_version: str


@dataclass(frozen=True)
class EmbeddingResult:
    vector: list[float]
    model_name: str


@dataclass(frozen=True)
class SpeechToTextResult:
    text: str
    language: str | None
    confidence: float
    provider: str
    model_version: str


@dataclass(frozen=True)
class GeocodingResult:
    latitude: float
    longitude: float
    formatted_label: str
    country_code: str | None
    state: str | None
    district: str | None
    village: str | None
    confidence: float
    raw: dict[str, object]


@dataclass(frozen=True)
class StoredObject:
    object_key: str
    size_bytes: int
    sha256: str
    mime_type: str


@dataclass(frozen=True)
class AIDiagnostics:
    """Credential-safe health information for the configured AI provider."""

    provider: str
    configured: bool
    reachable: bool
    model_available: bool
    structured_output_supported: bool
    embedding_available: bool
    model: str | None = None
    embedding_model: str | None = None
    detail: str | None = None


class LLMProvider(Protocol):
    def extract_request(self, text: str, language: str | None = None) -> StructuredExtraction: ...

    def explain_recommendation(self, evidence: dict[str, object]) -> str: ...


class EmbeddingProvider(Protocol):
    def embed_text(self, text: str) -> EmbeddingResult: ...

    def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]: ...


class SpeechToTextProvider(Protocol):
    def transcribe(self, audio_path: Path) -> SpeechToTextResult: ...


class TranslationProvider(Protocol):
    def translate(self, text: str, source_language: str, target_language: str) -> TranslationResult: ...


class GeocodingProvider(Protocol):
    def geocode(self, query: str) -> GeocodingResult | None: ...

    def reverse_geocode(self, latitude: float, longitude: float) -> GeocodingResult | None: ...


class ObjectStorageProvider(Protocol):
    def put_file(self, source_path: Path, object_key: str, mime_type: str) -> StoredObject: ...

    def download_file(self, object_key: str, destination: Path) -> Path: ...
