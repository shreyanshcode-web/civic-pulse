"""Idempotent, provider-neutral citizen request processing pipeline."""

from __future__ import annotations

import hashlib
import math
import re
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.models import (
    CitizenRequest,
    GeocodingCache,
    Location,
    RequestClassification,
    RequestEmbedding,
    RequestProcessingJob,
    RequestTranslation,
)
from app.providers import ProviderSet, build_provider_set
from app.providers.contracts import ProviderError, ProviderOutputError, ProviderUnavailableError, StructuredExtraction
from app.providers.local import RuleBasedLLMFallback, temporary_download_path
from app.schemas.requests import RequestStatus
from app.services.intelligence import aggregate_request
from app.services.deduplication import semantic_matches
from app.services.geospatial import haversine_distance_metres


PIPELINE_VERSION = "processing-v2"


def normalized_content_hash(text: str | None) -> str | None:
    if not text:
        return None
    normalized = re.sub(r"\s+", " ", text.casefold()).strip()
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def cosine_similarity(left: list[float], right: list[float]) -> float:
    """Pure-Python fallback used for local SQLite and test environments."""

    if len(left) != len(right) or not left:
        return 0.0
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    if not left_norm or not right_norm:
        return 0.0
    return numerator / (left_norm * right_norm)


class RequestProcessor:
    """Run a durable sequence while preserving every source artifact."""

    def __init__(self, settings: Settings | None = None, providers: ProviderSet | None = None) -> None:
        self.settings = settings or get_settings()
        self.providers = providers or build_provider_set(self.settings)
        self.rule_fallback = RuleBasedLLMFallback()

    def process(self, session: Session, request_id: UUID) -> CitizenRequest | None:
        request = session.get(CitizenRequest, request_id)
        if request is None:
            return None
        if request.status == RequestStatus.COMPLETED.value:
            return request

        needs_review: list[str] = []
        request.status = RequestStatus.PROCESSING.value
        self._commit(session)

        try:
            text = self._obtain_text(session, request, needs_review)
            if not text:
                return self._review(session, request, needs_review or ["No text or usable audio evidence was available"])

            language = self._detect_language(session, request, text)
            canonical_text = self._translate(session, request, text, language, needs_review)
            extraction = self._classify(session, request, canonical_text, language, needs_review)
            self._resolve_location(session, request, extraction, needs_review)
            self._embed(session, request, canonical_text, needs_review)
            self._deduplicate(session, request)
            self._enrich_and_aggregate(session, request)

            if extraction.confidence < self.settings.minimum_review_confidence:
                needs_review.append("Structured extraction confidence is below the review threshold")
            if needs_review:
                return self._review(session, request, needs_review)
            request.status = RequestStatus.COMPLETED.value
            request.completed_at = datetime.now(UTC)
            request.processed_at = request.completed_at
            self._finish_step(session, request, "completed")
            self._commit(session)
            return request
        except Exception as error:
            session.rollback()
            request = session.get(CitizenRequest, request_id)
            if request is None:
                raise
            request.status = RequestStatus.FAILED.value
            request.review_reason = "Unexpected pipeline failure; original evidence was retained"
            self._fail_step(session, request, "pipeline", error)
            self._commit(session)
            raise

    def _obtain_text(self, session: Session, request: CitizenRequest, needs_review: list[str]) -> str | None:
        if request.original_text:
            return request.original_text
        audio = next((media for media in request.media if media.mime_type.startswith("audio/")), None)
        if audio is None:
            return None
        self._start_step(session, request, "transcribe")
        temporary_path = temporary_download_path(Path(audio.object_key).suffix)
        try:
            self.providers.object_storage.download_file(audio.object_key, temporary_path)
            transcription = self.providers.speech_to_text.transcribe(temporary_path)
            request.transcription_text = transcription.text
            request.original_text = transcription.text
            request.original_language = request.original_language or transcription.language
            request.content_hash = normalized_content_hash(transcription.text)
            request.status = RequestStatus.TRANSCRIBED.value
            self._finish_step(session, request, "transcribe")
            self._commit(session)
            return transcription.text
        except ProviderError as error:
            needs_review.append(f"Speech provider unavailable: {type(error).__name__}")
            self._fail_step(session, request, "transcribe", error)
            self._commit(session)
            return None
        finally:
            temporary_path.unlink(missing_ok=True)

    def _detect_language(self, session: Session, request: CitizenRequest, text: str) -> str:
        self._start_step(session, request, "language_detection")
        language = request.original_language or self.providers.language.detect(text).language
        request.original_language = language
        request.status = RequestStatus.LANGUAGE_DETECTED.value
        self._finish_step(session, request, "language_detection")
        self._commit(session)
        return language

    def _translate(
        self,
        session: Session,
        request: CitizenRequest,
        text: str,
        source_language: str,
        needs_review: list[str],
    ) -> str:
        self._start_step(session, request, "translation")
        content_hash = normalized_content_hash(text) or ""
        existing = session.scalar(
            select(RequestTranslation).where(
                RequestTranslation.request_id == request.id,
                RequestTranslation.source_text_hash == content_hash,
                RequestTranslation.target_language == self.settings.normalized_language,
            )
        )
        if existing is not None:
            request.translated_text = existing.translated_text
            request.status = RequestStatus.TRANSLATED.value
            self._finish_step(session, request, "translation")
            self._commit(session)
            return existing.translated_text
        try:
            result = self.providers.translation.translate(text, source_language, self.settings.normalized_language)
            request.translated_text = result.text
            session.add(
                RequestTranslation(
                    request_id=request.id,
                    source_text_hash=content_hash,
                    source_language=source_language,
                    target_language=self.settings.normalized_language,
                    translated_text=result.text,
                    provider=result.provider,
                    model_version=result.model_version,
                    confidence=result.confidence,
                )
            )
            request.status = RequestStatus.TRANSLATED.value
            self._finish_step(session, request, "translation")
            self._commit(session)
            return result.text
        except ProviderUnavailableError as error:
            request.translated_text = text
            needs_review.append(f"Translation provider unavailable: {type(error).__name__}")
            self._fail_step(session, request, "translation", error)
            self._commit(session)
            return text

    def _classify(
        self,
        session: Session,
        request: CitizenRequest,
        text: str,
        language: str,
        needs_review: list[str],
    ) -> StructuredExtraction:
        self._start_step(session, request, "classification")
        provider_name = getattr(self.providers.llm, "provider_name", "configured_llm")
        try:
            try:
                extraction = self.providers.llm.extract_request(text, language)
            except ProviderOutputError:
                extraction = self.providers.llm.extract_request(text, language)
        except ProviderError as error:
            if not self.settings.enable_rule_based_fallback:
                self._fail_step(session, request, "classification", error)
                self._commit(session)
                raise
            extraction = self.rule_fallback.extract_request(text, language)
            provider_name = "rule_based_fallback"
            needs_review.append(f"LLM provider unavailable: {type(error).__name__}")

        classification = request.classification
        if classification is None:
            classification = RequestClassification(request_id=request.id)
            session.add(classification)
        classification.intent = extraction.intent
        classification.infrastructure_type = extraction.infrastructure_type.value
        classification.problem_type = extraction.problem_type
        classification.severity = extraction.severity
        classification.urgency = extraction.urgency
        classification.confidence = extraction.confidence
        classification.affected_services = extraction.affected_services
        classification.location_hints = extraction.location_hints
        classification.provider = provider_name
        classification.model_version = getattr(self.providers.llm, "model", "rule-based") if provider_name != "rule_based_fallback" else "rules-v1"
        classification.review_status = "required" if needs_review else "not_required"
        classification.raw_output = extraction.model_dump(mode="json")
        request.status = RequestStatus.CLASSIFIED.value
        self._finish_step(session, request, "classification")
        self._commit(session)
        return extraction

    def _resolve_location(
        self,
        session: Session,
        request: CitizenRequest,
        extraction: StructuredExtraction,
        needs_review: list[str],
    ) -> None:
        self._start_step(session, request, "location_resolution")
        if request.location is None:
            hint = extraction.location_hints[0] if extraction.location_hints else None
            if hint:
                request.location = Location(formatted_label=hint, resolution_method="llm_hint", confidence=0.35)
                session.flush()
        location = request.location
        if location is None:
            needs_review.append("No trusted location was supplied or extracted")
            self._finish_step(session, request, "location_resolution")
            self._commit(session)
            return
        if location.latitude is not None and location.longitude is not None:
            location.point = {"type": "Point", "coordinates": [location.longitude, location.latitude]}
            location.confidence = max(location.confidence, 0.90)
            request.status = RequestStatus.LOCATION_RESOLVED.value
            self._finish_step(session, request, "location_resolution")
            self._commit(session)
            return
        query = location.formatted_label
        if not query:
            needs_review.append("Location has no coordinates or resolvable text")
            self._finish_step(session, request, "location_resolution")
            self._commit(session)
            return
        cache_key = hashlib.sha256(f"geocode:{query.casefold().strip()}".encode()).hexdigest()
        cached = session.scalar(select(GeocodingCache).where(GeocodingCache.cache_key == cache_key))
        result = None
        if cached is not None and (cached.expires_at is None or cached.expires_at > datetime.now(UTC)):
            cached.used_at = datetime.now(UTC)
            result = cached.response_json
        if result is None:
            try:
                geocoded = self.providers.geocoding.geocode(query)
            except ProviderUnavailableError as error:
                needs_review.append(f"Geocoding provider unavailable: {type(error).__name__}")
                self._fail_step(session, request, "location_resolution", error)
                self._commit(session)
                return
            if geocoded is None:
                needs_review.append("Location could not be resolved")
                self._finish_step(session, request, "location_resolution")
                self._commit(session)
                return
            result = geocoded.raw | {
                "latitude": geocoded.latitude,
                "longitude": geocoded.longitude,
                "country_code": geocoded.country_code,
                "state": geocoded.state,
                "district": geocoded.district,
                "village": geocoded.village,
                "formatted_label": geocoded.formatted_label,
                "confidence": geocoded.confidence,
            }
            session.merge(
                GeocodingCache(
                    cache_key=cache_key,
                    query=query,
                    response_json=result,
                    provider="nominatim",
                    expires_at=datetime.now(UTC) + timedelta(days=30),
                )
            )
        location.latitude = float(result["latitude"])
        location.longitude = float(result["longitude"])
        location.point = {"type": "Point", "coordinates": [location.longitude, location.latitude]}
        location.country_code = str(result.get("country_code") or location.country_code or "IN").upper()
        location.state = str(result.get("state") or location.state) if result.get("state") or location.state else None
        location.district = str(result.get("district") or location.district) if result.get("district") or location.district else None
        location.village = str(result.get("village") or location.village) if result.get("village") or location.village else None
        location.formatted_label = str(result.get("formatted_label") or location.formatted_label)
        location.confidence = float(result.get("confidence", 0.65))
        request.status = RequestStatus.LOCATION_RESOLVED.value
        self._finish_step(session, request, "location_resolution")
        self._commit(session)

    def _embed(self, session: Session, request: CitizenRequest, text: str, needs_review: list[str]) -> None:
        self._start_step(session, request, "embedding")
        content_hash = normalized_content_hash(text) or ""
        if request.embedding is not None and request.embedding.content_hash == content_hash:
            request.status = RequestStatus.EMBEDDED.value
            self._finish_step(session, request, "embedding")
            self._commit(session)
            return
        try:
            result = self.providers.embedding.embed_text(text)
            if len(result.vector) != self.settings.embedding_dimensions:
                raise ProviderError(
                    f"Embedding model returned {len(result.vector)} dimensions; expected {self.settings.embedding_dimensions}"
                )
        except ProviderError as error:
            needs_review.append(f"Embedding provider unavailable: {type(error).__name__}")
            self._fail_step(session, request, "embedding", error)
            self._commit(session)
            return
        if request.embedding is None:
            request.embedding = RequestEmbedding(
                request_id=request.id,
                model_name=result.model_name,
                dimensions=len(result.vector),
                embedding=result.vector,
                content_hash=content_hash,
            )
        else:
            request.embedding.model_name = result.model_name
            request.embedding.dimensions = len(result.vector)
            request.embedding.embedding = result.vector
            request.embedding.content_hash = content_hash
        request.status = RequestStatus.EMBEDDED.value
        self._finish_step(session, request, "embedding")
        self._commit(session)

    def _deduplicate(self, session: Session, request: CitizenRequest) -> None:
        self._start_step(session, request, "deduplication")
        exact = session.scalar(
            select(CitizenRequest)
            .where(CitizenRequest.content_hash == request.content_hash, CitizenRequest.id != request.id)
            .order_by(CitizenRequest.created_at.asc())
        )
        duplicate = exact
        similarity = 1.0 if exact else 0.0
        if duplicate is None and request.embedding is not None:
            for match in semantic_matches(session, request.embedding.embedding):
                if match.request_id == request.id:
                    continue
                candidate = session.get(CitizenRequest, match.request_id)
                if candidate is None:
                    continue
                category_similarity = 1.0
                if candidate.classification and request.classification:
                    category_similarity = float(
                        candidate.classification.infrastructure_type == request.classification.infrastructure_type
                        and candidate.classification.problem_type == request.classification.problem_type
                    )
                if not category_similarity:
                    continue
                geographic_similarity = 0.5
                if candidate.location and request.location and all(
                    value is not None
                    for value in (
                        candidate.location.latitude,
                        candidate.location.longitude,
                        request.location.latitude,
                        request.location.longitude,
                    )
                ):
                    distance = haversine_distance_metres(
                        request.location.latitude,
                        request.location.longitude,
                        candidate.location.latitude,
                        candidate.location.longitude,
                    )
                    geographic_similarity = max(0.0, 1.0 - distance / 10_000)
                score = 0.65 * match.similarity + 0.20 * geographic_similarity + 0.15 * category_similarity
                if score > similarity:
                    duplicate = candidate
                    similarity = score
        request.similarity_score = round(similarity, 4)
        request.duplicate_probability = round(similarity, 4)
        if duplicate is not None and similarity >= 0.88:
            request.duplicate_of_id = duplicate.id
        request.status = RequestStatus.DEDUPLICATED.value
        self._finish_step(session, request, "deduplication")
        self._commit(session)

    def _enrich_and_aggregate(self, session: Session, request: CitizenRequest) -> None:
        self._start_step(session, request, "enrichment")
        request.status = RequestStatus.ENRICHED.value
        self._finish_step(session, request, "enrichment")
        self._commit(session)
        self._start_step(session, request, "aggregation")
        aggregate_request(session, request)
        request.status = RequestStatus.AGGREGATED.value
        self._finish_step(session, request, "aggregation")
        self._commit(session)

    def _review(self, session: Session, request: CitizenRequest, reasons: list[str]) -> CitizenRequest:
        request.status = RequestStatus.REVIEW_REQUIRED.value
        request.review_reason = "; ".join(dict.fromkeys(reasons))[:500]
        request.processed_at = datetime.now(UTC)
        if request.classification is not None:
            request.classification.review_status = "required"
        self._finish_step(session, request, "review_required")
        self._commit(session)
        return request

    def _start_step(self, session: Session, request: CitizenRequest, step: str) -> RequestProcessingJob:
        key = f"{PIPELINE_VERSION}:{request.id}:{step}:{request.content_hash or 'media'}"
        job = session.scalar(select(RequestProcessingJob).where(RequestProcessingJob.idempotency_key == key))
        if job is None:
            job = RequestProcessingJob(
                request_id=request.id,
                step=step,
                status="running",
                idempotency_key=key,
                started_at=datetime.now(UTC),
            )
            session.add(job)
        elif job.status != "completed":
            job.status = "running"
            job.started_at = job.started_at or datetime.now(UTC)
        session.flush()
        return job

    def _finish_step(self, session: Session, request: CitizenRequest, step: str) -> None:
        job = self._start_step(session, request, step)
        job.status = "completed"
        job.completed_at = datetime.now(UTC)

    def _fail_step(self, session: Session, request: CitizenRequest, step: str, error: Exception) -> None:
        job = self._start_step(session, request, step)
        job.status = "failed"
        job.retry_count += 1
        job.error_code = type(error).__name__
        job.error_detail = str(error)[:1000]
        job.completed_at = datetime.now(UTC)

    @staticmethod
    def _commit(session: Session) -> None:
        session.commit()
