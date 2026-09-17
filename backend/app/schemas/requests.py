from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import Field, field_validator

from app.schemas.common import APIModel


class RequestSourceKind(StrEnum):
    WEB = "web"
    MOBILE = "mobile"
    SMS = "sms"
    WHATSAPP = "whatsapp"
    VOICE = "voice"
    IVR = "ivr"
    GOVERNMENT_PORTAL = "government_portal"
    API = "api"
    IMPORT = "import"


class RequestStatus(StrEnum):
    RECEIVED = "received"
    VALIDATED = "validated"
    PROCESSING = "processing"
    LANGUAGE_DETECTED = "language_detected"
    TRANSCRIBED = "transcribed"
    TRANSLATED = "translated"
    CLASSIFIED = "classified"
    LOCATION_RESOLVED = "location_resolved"
    EMBEDDED = "embedded"
    DEDUPLICATED = "deduplicated"
    PROCESSED = "processed"
    ENRICHED = "enriched"
    AGGREGATED = "aggregated"
    COMPLETED = "completed"
    REVIEW_REQUIRED = "review_required"
    FAILED = "failed"


class InfrastructureType(StrEnum):
    ROAD = "road"
    WATER = "water"
    HEALTHCARE = "healthcare"
    EDUCATION = "education"
    SANITATION = "sanitation"
    ENERGY = "energy"
    OTHER = "other"


class LocationHint(APIModel):
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    country_code: str = Field(default="IN", min_length=2, max_length=2)
    state: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    village: str | None = Field(default=None, max_length=120)
    free_text: str | None = Field(default=None, max_length=500)


class MediaReference(APIModel):
    object_key: str = Field(min_length=1, max_length=512)
    mime_type: str = Field(min_length=3, max_length=128)
    sha256: str = Field(min_length=32, max_length=128)
    size_bytes: int = Field(gt=0, le=25_000_000)


class MediaUploadRead(MediaReference):
    upload_id: UUID
    status: str = "uploaded"


class CitizenRequestCreate(APIModel):
    source: RequestSourceKind
    source_reference: str | None = Field(default=None, max_length=255)
    raw_text: str | None = Field(default=None, max_length=10_000)
    language: str | None = Field(default=None, min_length=2, max_length=12)
    location: LocationHint | None = None
    location_hint: str | None = Field(default=None, max_length=500)
    media: list[MediaReference] = Field(default_factory=list, max_length=5)
    metadata: dict[str, Any] = Field(default_factory=dict)

    @field_validator("raw_text")
    @classmethod
    def text_must_not_be_blank(cls, value: str | None) -> str | None:
        if value is not None and not value.strip():
            raise ValueError("raw_text cannot be blank")
        return value

    def model_post_init(self, __context: Any) -> None:
        if not self.raw_text and not self.media:
            raise ValueError("A request requires raw_text or at least one media item")


class ClassificationRead(APIModel):
    intent: str
    infrastructure_type: InfrastructureType
    problem_type: str
    severity: float
    urgency: float
    confidence: float
    affected_services: list[str] = Field(default_factory=list)
    model_version: str


class RequestAccepted(APIModel):
    request_id: UUID
    status: RequestStatus
    status_url: str


class CitizenRequestRead(APIModel):
    id: UUID
    source: RequestSourceKind
    original_text: str | None = None
    original_language: str | None = None
    translated_text: str | None = None
    status: RequestStatus
    duplicate_of_id: UUID | None = None
    cluster_id: UUID | None = None
    created_at: datetime
    processed_at: datetime | None = None
    location: LocationHint | None = None
    classification: ClassificationRead | None = None


class RequestStatusRead(APIModel):
    id: UUID
    status: RequestStatus
    updated_at: datetime
    latest_step: str | None = None
    retry_count: int = 0
    review_reason: str | None = None
