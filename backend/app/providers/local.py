"""Free/local provider implementations. No paid service is required."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
from minio import Minio
from pydantic import ValidationError

from app.core.config import Settings
from app.providers.contracts import (
    AIDiagnostics,
    EmbeddingResult,
    GeocodingResult,
    LanguageDetection,
    ProviderOutputError,
    ProviderUnavailableError,
    SpeechToTextResult,
    StoredObject,
    StructuredExtraction,
    TranslationResult,
)
from app.schemas.requests import InfrastructureType


def _strip_json_fence(content: str) -> str:
    content = content.strip()
    if content.startswith("```"):
        content = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        content = re.sub(r"\s*```$", "", content)
    return content.strip()


class OllamaLLMProvider:
    """Talk to a locally hosted Ollama server through its documented HTTP API."""

    def __init__(self, base_url: str, model: str, timeout_seconds: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds

    def extract_request(self, text: str, language: str | None = None) -> StructuredExtraction:
        schema = StructuredExtraction.model_json_schema()
        system = (
            "You extract structured development-request facts. Preserve uncertainty. "
            "Do not invent a location, statistics, government project, or evidence. "
            "Return only JSON matching the supplied schema."
        )
        prompt = f"Original language: {language or 'unknown'}\nCitizen text:\n{text}"
        payload = self._chat(system, prompt, schema)
        try:
            return StructuredExtraction.model_validate(payload)
        except ValidationError as error:
            raise ProviderOutputError("Ollama returned invalid extraction schema") from error

    def explain_recommendation(self, evidence: dict[str, object]) -> str:
        system = (
            "Write a concise, neutral explanation using only the structured evidence provided. "
            "Do not invent values or make a binding policy decision."
        )
        result = self._chat(system, json.dumps(evidence, ensure_ascii=False), None)
        if isinstance(result, str) and result.strip():
            return result.strip()
        raise ProviderOutputError("Ollama returned an empty recommendation explanation")

    def diagnostics(self) -> AIDiagnostics:
        try:
            with httpx.Client(timeout=min(self.timeout_seconds, 5.0)) as client:
                response = client.get(f"{self.base_url}/api/tags")
                response.raise_for_status()
                models = response.json().get("models", [])
            available = {str(item.get("name", "")).split(":")[0] for item in models if isinstance(item, dict)}
            model_available = self.model.split(":")[0] in available
            return AIDiagnostics("ollama", True, True, model_available, True, False, self.model, None)
        except (httpx.HTTPError, OSError, ValueError):
            return AIDiagnostics("ollama", True, False, False, True, False, self.model, None, "Ollama endpoint is unavailable")

    def _chat(self, system: str, prompt: str, schema: dict[str, object] | None) -> dict[str, object] | str:
        body: dict[str, object] = {
            "model": self.model,
            "stream": False,
            "options": {"temperature": 0},
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        }
        if schema is not None:
            body["format"] = schema
        try:
            with httpx.Client(timeout=self.timeout_seconds) as client:
                response = client.post(f"{self.base_url}/api/chat", json=body)
                response.raise_for_status()
                content = response.json().get("message", {}).get("content")
        except (httpx.HTTPError, OSError, ValueError) as error:
            raise ProviderUnavailableError("Ollama is unavailable or its model is not ready") from error
        if not isinstance(content, str) or not content.strip():
            raise ProviderOutputError("Ollama response did not include message content")
        if schema is None:
            return content.strip()
        try:
            parsed = json.loads(_strip_json_fence(content))
        except json.JSONDecodeError as error:
            raise ProviderOutputError("Ollama response was not valid JSON") from error
        if not isinstance(parsed, dict):
            raise ProviderOutputError("Ollama response must be a JSON object")
        return parsed


class RuleBasedLanguageProvider:
    """Small local language detector used before a larger translation model."""

    def detect(self, text: str) -> LanguageDetection:
        if re.search(r"[\u0900-\u097F]", text):
            language = "hi"
        elif re.search(r"[\u0980-\u09FF]", text):
            language = "bn"
        elif re.search(r"[\u0B80-\u0BFF]", text):
            language = "ta"
        elif re.search(r"[\u0C00-\u0C7F]", text):
            language = "te"
        else:
            language = "en"
        return LanguageDetection(language, 0.85, "unicode_script", "language-v1")


class RuleBasedLLMFallback:
    """Explicitly labelled fallback used only when local inference is unavailable."""

    terms: dict[InfrastructureType, tuple[str, ...]] = {
        InfrastructureType.ROAD: ("road", "roads", "sadak", "सड़क", "रास्ता", "bridge", "पुल"),
        InfrastructureType.WATER: ("water", "drinking", "paani", "पानी", "जल", "tap", "pipeline"),
        InfrastructureType.HEALTHCARE: ("hospital", "clinic", "health centre", "doctor", "अस्पताल", "स्वास्थ्य"),
        InfrastructureType.EDUCATION: ("school", "teacher", "classroom", "विद्यालय", "स्कूल", "शिक्षा"),
        InfrastructureType.SANITATION: ("toilet", "drain", "sewage", "sanitation", "नाली", "शौचालय"),
        InfrastructureType.ENERGY: ("electricity", "power", "electric", "बिजली", "light"),
    }

    def extract_request(self, text: str, language: str | None = None) -> StructuredExtraction:
        normalized = text.casefold()
        counts = {sector: sum(term.casefold() in normalized for term in terms) for sector, terms in self.terms.items()}
        infrastructure_type = max(counts, key=counts.get)
        match_count = counts[infrastructure_type]
        if not match_count:
            infrastructure_type = InfrastructureType.OTHER
        severity_terms = ("unusable", "broken", "without", "danger", "emergency", "flood", "not working", "खराब", "नहीं", "बंद")
        urgency_terms = ("hospital", "emergency", "monsoon", "flood", "urgent", "danger", "अस्पताल", "बारिश")
        severity = min(0.75, 0.35 + 0.1 * sum(term in normalized for term in severity_terms) + 0.06 * match_count)
        urgency = min(0.75, 0.30 + 0.12 * sum(term in normalized for term in urgency_terms))
        return StructuredExtraction(
            intent="development_request",
            infrastructure_type=infrastructure_type,
            problem_type="service_gap" if any(term in normalized for term in ("without", "no ", "नहीं")) else "poor_condition",
            severity=round(severity, 2),
            urgency=round(urgency, 2),
            affected_services=["healthcare_access"] if any(term in normalized for term in ("hospital", "clinic", "अस्पताल")) else [],
            location_hints=[],
            confidence=0.48 if infrastructure_type == InfrastructureType.OTHER else 0.58,
        )

    def explain_recommendation(self, evidence: dict[str, object]) -> str:
        return "This proposed intervention is based on the recorded demand, infrastructure gap, affected population, and evidence confidence."


class LocalSentenceTransformerEmbeddingProvider:
    """Lazy local Sentence Transformers adapter; model setup is an explicit step."""

    def __init__(self, model_name: str, cache_dir: str, allow_download: bool) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.allow_download = allow_download
        self._model = None
        self._lock = threading.Lock()

    def _get_model(self):  # type: ignore[no-untyped-def]
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    self.model_name,
                    cache_folder=self.cache_dir,
                    local_files_only=not self.allow_download,
                )
            except Exception as error:
                raise ProviderUnavailableError(
                    "Local embedding model is unavailable. Run the explicit local-model setup command."
                ) from error
            return self._model

    def embed_text(self, text: str) -> EmbeddingResult:
        return self.embed_batch([text])[0]

    def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        if not texts:
            return []
        model = self._get_model()
        try:
            vectors = model.encode(texts, normalize_embeddings=True, convert_to_numpy=True)
        except Exception as error:
            raise ProviderUnavailableError("Local embedding inference failed") from error
        return [EmbeddingResult(vector=[float(value) for value in vector], model_name=self.model_name) for vector in vectors]


class LocalTransformersTranslationProvider:
    """Lazy local NLLB/IndicTrans-compatible translation provider."""

    def __init__(self, model_name: str, cache_dir: str, allow_download: bool) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.allow_download = allow_download
        self._pipeline = None
        self._lock = threading.Lock()

    def translate(self, text: str, source_language: str, target_language: str) -> TranslationResult:
        if source_language.casefold() == target_language.casefold():
            return TranslationResult(text, source_language, target_language, 1.0, "identity", "identity-v1")
        with self._lock:
            if self._pipeline is None:
                try:
                    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer, pipeline

                    tokenizer = AutoTokenizer.from_pretrained(
                        self.model_name,
                        cache_dir=self.cache_dir,
                        local_files_only=not self.allow_download,
                    )
                    model = AutoModelForSeq2SeqLM.from_pretrained(
                        self.model_name,
                        cache_dir=self.cache_dir,
                        local_files_only=not self.allow_download,
                    )
                    self._pipeline = pipeline("translation", model=model, tokenizer=tokenizer, device=-1)
                except Exception as error:
                    raise ProviderUnavailableError(
                        "Local translation model is unavailable. Run the explicit local-model setup command."
                    ) from error
        try:
            translated = self._pipeline(text, src_lang=source_language, tgt_lang=target_language)
            output = translated[0].get("translation_text") if translated else None
        except Exception as error:
            raise ProviderUnavailableError("Local translation inference failed") from error
        if not isinstance(output, str) or not output.strip():
            raise ProviderOutputError("Local translation returned no text")
        return TranslationResult(output.strip(), source_language, target_language, 0.70, "transformers", self.model_name)


class LocalSpeechToTextProvider:
    """Lazy faster-whisper adapter for CPU-capable asynchronous audio jobs."""

    def __init__(self, model_name: str, cache_dir: str, device: str, compute_type: str, allow_download: bool) -> None:
        self.model_name = model_name
        self.cache_dir = cache_dir
        self.device = device
        self.compute_type = compute_type
        self.allow_download = allow_download
        self._model = None
        self._lock = threading.Lock()

    def _get_model(self):  # type: ignore[no-untyped-def]
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from faster_whisper import WhisperModel

                self._model = WhisperModel(
                    self.model_name,
                    device=self.device,
                    compute_type=self.compute_type,
                    download_root=self.cache_dir,
                    local_files_only=not self.allow_download,
                )
            except Exception as error:
                raise ProviderUnavailableError(
                    "Local Whisper model is unavailable. Run the explicit local-model setup command."
                ) from error
            return self._model

    def transcribe(self, audio_path: Path) -> SpeechToTextResult:
        try:
            segments, info = self._get_model().transcribe(str(audio_path), beam_size=3)
            text = " ".join(segment.text.strip() for segment in segments).strip()
        except ProviderUnavailableError:
            raise
        except Exception as error:
            raise ProviderUnavailableError("Local Whisper transcription failed") from error
        if not text:
            raise ProviderOutputError("Local Whisper returned no transcription")
        probability = getattr(info, "language_probability", None)
        return SpeechToTextResult(
            text=text,
            language=getattr(info, "language", None),
            confidence=float(probability) if probability is not None else 0.55,
            provider="faster_whisper",
            model_version=self.model_name,
        )


class NominatimGeocodingProvider:
    """Nominatim adapter with a conservative in-process one-request-per-second limiter."""

    _lock = threading.Lock()
    _last_request_at = 0.0

    def __init__(self, base_url: str, user_agent: str, timeout_seconds: float, min_interval_seconds: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.user_agent = user_agent
        self.timeout_seconds = timeout_seconds
        self.min_interval_seconds = min_interval_seconds

    def geocode(self, query: str) -> GeocodingResult | None:
        payload = self._get("/search", {"q": query, "format": "jsonv2", "addressdetails": 1, "limit": 1})
        if not isinstance(payload, list) or not payload:
            return None
        return self._parse(payload[0])

    def reverse_geocode(self, latitude: float, longitude: float) -> GeocodingResult | None:
        payload = self._get("/reverse", {"lat": latitude, "lon": longitude, "format": "jsonv2", "addressdetails": 1})
        return self._parse(payload) if isinstance(payload, dict) else None

    def _get(self, path: str, params: dict[str, object]) -> object:
        with self._lock:
            wait_for = self.min_interval_seconds - (time.monotonic() - self._last_request_at)
            if wait_for > 0:
                time.sleep(wait_for)
            try:
                with httpx.Client(timeout=self.timeout_seconds, headers={"User-Agent": self.user_agent, "Referer": self.user_agent}) as client:
                    response = client.get(f"{self.base_url}{path}", params=params)
                    response.raise_for_status()
                    data = response.json()
            except (httpx.HTTPError, OSError, ValueError) as error:
                raise ProviderUnavailableError("Nominatim is unavailable") from error
            finally:
                self._last_request_at = time.monotonic()
        return data

    @staticmethod
    def _parse(data: dict[str, object]) -> GeocodingResult:
        try:
            latitude = float(str(data["lat"]))
            longitude = float(str(data["lon"]))
        except (KeyError, TypeError, ValueError) as error:
            raise ProviderOutputError("Nominatim response is missing coordinates") from error
        address = data.get("address") if isinstance(data.get("address"), dict) else {}
        assert isinstance(address, dict)
        return GeocodingResult(
            latitude=latitude,
            longitude=longitude,
            formatted_label=str(data.get("display_name", "")),
            country_code=str(address.get("country_code")).upper() if address.get("country_code") else None,
            state=str(address.get("state")) if address.get("state") else None,
            district=str(address.get("state_district") or address.get("county")) if address.get("state_district") or address.get("county") else None,
            village=str(address.get("village") or address.get("town") or address.get("city")) if address.get("village") or address.get("town") or address.get("city") else None,
            confidence=0.70,
            raw=data,
        )


class MinioObjectStorageProvider:
    """S3-compatible MinIO implementation used by the local Compose stack."""

    def __init__(self, endpoint: str, access_key: str, secret_key: str, bucket: str, secure: bool) -> None:
        parsed = urlparse(endpoint if "://" in endpoint else f"http://{endpoint}")
        host = parsed.netloc or parsed.path
        self.client = Minio(host, access_key=access_key, secret_key=secret_key, secure=secure or parsed.scheme == "https")
        self.bucket = bucket

    def put_file(self, source_path: Path, object_key: str, mime_type: str) -> StoredObject:
        try:
            self._ensure_bucket()
            self.client.fput_object(self.bucket, object_key, str(source_path), content_type=mime_type)
        except Exception as error:
            raise ProviderUnavailableError("MinIO object storage is unavailable") from error
        return StoredObject(
            object_key=object_key,
            size_bytes=source_path.stat().st_size,
            sha256=_file_sha256(source_path),
            mime_type=mime_type,
        )

    def download_file(self, object_key: str, destination: Path) -> Path:
        destination.parent.mkdir(parents=True, exist_ok=True)
        try:
            self.client.fget_object(self.bucket, object_key, str(destination))
        except Exception as error:
            raise ProviderUnavailableError("MinIO object storage is unavailable") from error
        return destination

    def _ensure_bucket(self) -> None:
        if not self.client.bucket_exists(self.bucket):
            self.client.make_bucket(self.bucket)


class LocalFilesystemObjectStorageProvider:
    """Local S3-compatible contract fallback used only when MinIO is not configured."""

    def __init__(self, root: Path) -> None:
        self.root = root

    def put_file(self, source_path: Path, object_key: str, mime_type: str) -> StoredObject:
        destination = self.root / object_key
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source_path, destination)
        return StoredObject(object_key, destination.stat().st_size, _file_sha256(destination), mime_type)

    def download_file(self, object_key: str, destination: Path) -> Path:
        source = self.root / object_key
        if not source.is_file():
            raise ProviderUnavailableError("Local object was not found")
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return destination


def temporary_download_path(suffix: str = "") -> Path:
    handle = tempfile.NamedTemporaryFile(prefix="civicpulse-", suffix=suffix, delete=False)
    handle.close()
    return Path(handle.name)


def _file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
