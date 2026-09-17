from __future__ import annotations

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Float, ForeignKey, Index, Integer, JSON, String, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import EmbeddingVector, GeometryJSON


def uuid_pk() -> Mapped[UUID]:
    return mapped_column(primary_key=True, default=uuid4)


class User(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = uuid_pk()
    subject: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(320), unique=True, nullable=True)
    display_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    password_hash: Mapped[str | None] = mapped_column(String(512), nullable=True)
    preferred_language: Mapped[str | None] = mapped_column(String(12), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    roles: Mapped[list[UserRole]] = relationship(back_populates="user", cascade="all, delete-orphan")


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(String(255), nullable=True)

    users: Mapped[list[UserRole]] = relationship(back_populates="role", cascade="all, delete-orphan")


class UserRole(Base):
    __tablename__ = "user_roles"
    __table_args__ = (UniqueConstraint("user_id", "role_id", name="uq_user_role"),)

    id: Mapped[UUID] = uuid_pk()
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    role_id: Mapped[UUID] = mapped_column(ForeignKey("roles.id"), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    user: Mapped[User] = relationship(back_populates="roles")
    role: Mapped[Role] = relationship(back_populates="users")


class AdministrativeRegion(Base):
    __tablename__ = "administrative_regions"
    __table_args__ = (
        UniqueConstraint("country_code", "level", "external_code", name="uq_region_external_code"),
        Index("ix_regions_parent_level", "parent_id", "level"),
    )

    id: Mapped[UUID] = uuid_pk()
    country_code: Mapped[str] = mapped_column(String(2), default="IN", index=True)
    level: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(180), index=True)
    external_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    parent_id: Mapped[UUID | None] = mapped_column(ForeignKey("administrative_regions.id"), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    boundary_geojson: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    boundary: Mapped[dict | None] = mapped_column(GeometryJSON("MULTIPOLYGON"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    parent: Mapped[AdministrativeRegion | None] = relationship(remote_side="AdministrativeRegion.id")
    hotspots: Mapped[list[DemandHotspot]] = relationship(back_populates="region")


class Location(Base):
    __tablename__ = "locations"
    __table_args__ = (Index("ix_locations_country_district", "country_code", "district"),)

    id: Mapped[UUID] = uuid_pk()
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    point: Mapped[dict | None] = mapped_column(GeometryJSON("POINT"), nullable=True)
    country_code: Mapped[str] = mapped_column(String(2), default="IN")
    state: Mapped[str | None] = mapped_column(String(120), nullable=True)
    district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    village: Mapped[str | None] = mapped_column(String(120), nullable=True)
    formatted_label: Mapped[str | None] = mapped_column(String(500), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    resolution_method: Mapped[str] = mapped_column(String(50), default="provided")


class CitizenRequest(Base):
    __tablename__ = "citizen_requests"
    __table_args__ = (
        Index("ix_requests_status_created", "status", "created_at"),
        Index("ix_requests_source_reference", "source", "source_reference"),
        Index("ix_requests_content_hash", "content_hash"),
    )

    id: Mapped[UUID] = uuid_pk()
    source: Mapped[str] = mapped_column(String(40), index=True)
    source_reference: Mapped[str | None] = mapped_column(String(255), nullable=True)
    reporter_subject: Mapped[str | None] = mapped_column(String(255), index=True, nullable=True)
    original_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_language: Mapped[str | None] = mapped_column(String(12), nullable=True, index=True)
    translated_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    transcription_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="received", index=True)
    privacy_level: Mapped[str] = mapped_column(String(32), default="standard")
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)
    location_id: Mapped[UUID | None] = mapped_column(ForeignKey("locations.id"), nullable=True)
    duplicate_of_id: Mapped[UUID | None] = mapped_column(ForeignKey("citizen_requests.id"), nullable=True)
    duplicate_probability: Mapped[float | None] = mapped_column(Float, nullable=True)
    similarity_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    cluster_id: Mapped[UUID | None] = mapped_column(ForeignKey("request_clusters.id"), nullable=True)
    review_reason: Mapped[str | None] = mapped_column(String(500), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    processed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    location: Mapped[Location | None] = relationship()
    classification: Mapped[RequestClassification | None] = relationship(back_populates="request", uselist=False, cascade="all, delete-orphan")
    jobs: Mapped[list[RequestProcessingJob]] = relationship(back_populates="request", cascade="all, delete-orphan")
    media: Mapped[list[RequestMedia]] = relationship(back_populates="request", cascade="all, delete-orphan")
    translations: Mapped[list[RequestTranslation]] = relationship(back_populates="request", cascade="all, delete-orphan")
    embedding: Mapped[RequestEmbedding | None] = relationship(back_populates="request", uselist=False, cascade="all, delete-orphan")


class RequestMedia(Base):
    __tablename__ = "request_media"
    __table_args__ = (UniqueConstraint("request_id", "sha256", name="uq_request_media_hash"),)

    id: Mapped[UUID] = uuid_pk()
    request_id: Mapped[UUID] = mapped_column(ForeignKey("citizen_requests.id"), index=True)
    object_key: Mapped[str] = mapped_column(String(512))
    mime_type: Mapped[str] = mapped_column(String(128))
    sha256: Mapped[str] = mapped_column(String(128))
    size_bytes: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    request: Mapped[CitizenRequest] = relationship(back_populates="media")


class MediaUpload(Base):
    __tablename__ = "media_uploads"
    __table_args__ = (UniqueConstraint("sha256", "object_key", name="uq_media_upload_object"),)

    id: Mapped[UUID] = uuid_pk()
    object_key: Mapped[str] = mapped_column(String(512), unique=True, index=True)
    mime_type: Mapped[str] = mapped_column(String(128))
    sha256: Mapped[str] = mapped_column(String(128), index=True)
    size_bytes: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(32), default="uploaded", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RequestTranslation(Base):
    __tablename__ = "request_translations"
    __table_args__ = (UniqueConstraint("request_id", "source_text_hash", "target_language", name="uq_request_translation"),)

    id: Mapped[UUID] = uuid_pk()
    request_id: Mapped[UUID] = mapped_column(ForeignKey("citizen_requests.id"), index=True)
    source_text_hash: Mapped[str] = mapped_column(String(64))
    source_language: Mapped[str] = mapped_column(String(12))
    target_language: Mapped[str] = mapped_column(String(12))
    translated_text: Mapped[str] = mapped_column(Text)
    provider: Mapped[str] = mapped_column(String(100))
    model_version: Mapped[str] = mapped_column(String(200))
    confidence: Mapped[float] = mapped_column(Float)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    request: Mapped[CitizenRequest] = relationship(back_populates="translations")


class RequestEmbedding(Base):
    __tablename__ = "request_embeddings"
    __table_args__ = (Index("ix_request_embeddings_model", "model_name"),)

    id: Mapped[UUID] = uuid_pk()
    request_id: Mapped[UUID] = mapped_column(ForeignKey("citizen_requests.id"), unique=True, index=True)
    model_name: Mapped[str] = mapped_column(String(255))
    dimensions: Mapped[int] = mapped_column(Integer)
    embedding: Mapped[list[float]] = mapped_column(EmbeddingVector(384))
    content_hash: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    request: Mapped[CitizenRequest] = relationship(back_populates="embedding")


class GeocodingCache(Base):
    __tablename__ = "geocoding_cache"
    __table_args__ = (UniqueConstraint("cache_key", name="uq_geocoding_cache_key"),)

    id: Mapped[UUID] = uuid_pk()
    cache_key: Mapped[str] = mapped_column(String(64), index=True)
    query: Mapped[str] = mapped_column(String(1000))
    response_json: Mapped[dict] = mapped_column(JSON, default=dict)
    provider: Mapped[str] = mapped_column(String(100))
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    used_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RequestClassification(Base):
    __tablename__ = "request_classifications"
    __table_args__ = (Index("ix_classification_type_review", "infrastructure_type", "review_status"),)

    id: Mapped[UUID] = uuid_pk()
    request_id: Mapped[UUID] = mapped_column(ForeignKey("citizen_requests.id"), unique=True, index=True)
    intent: Mapped[str] = mapped_column(String(80), default="development_request")
    infrastructure_type: Mapped[str] = mapped_column(String(40), index=True)
    problem_type: Mapped[str] = mapped_column(String(80), default="service_gap")
    severity: Mapped[float] = mapped_column(Float)
    urgency: Mapped[float] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    affected_services: Mapped[list] = mapped_column(JSON, default=list)
    location_hints: Mapped[list] = mapped_column(JSON, default=list)
    provider: Mapped[str] = mapped_column(String(100), default="unknown")
    model_version: Mapped[str] = mapped_column(String(100))
    review_status: Mapped[str] = mapped_column(String(40), default="not_required")
    raw_output: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    request: Mapped[CitizenRequest] = relationship(back_populates="classification")


class RequestProcessingJob(Base):
    __tablename__ = "request_processing_jobs"
    __table_args__ = (
        UniqueConstraint("idempotency_key", name="uq_processing_idempotency"),
        Index("ix_jobs_status_created", "status", "created_at"),
    )

    id: Mapped[UUID] = uuid_pk()
    request_id: Mapped[UUID] = mapped_column(ForeignKey("citizen_requests.id"), index=True)
    step: Mapped[str] = mapped_column(String(80))
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    idempotency_key: Mapped[str] = mapped_column(String(160))
    retry_count: Mapped[int] = mapped_column(Integer, default=0)
    error_code: Mapped[str | None] = mapped_column(String(120), nullable=True)
    error_detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    request: Mapped[CitizenRequest] = relationship(back_populates="jobs")


class InfrastructureIndicator(Base):
    __tablename__ = "infrastructure_indicators"
    __table_args__ = (UniqueConstraint("region_id", "infrastructure_type", "period", name="uq_gap_indicator"),)

    id: Mapped[UUID] = uuid_pk()
    region_id: Mapped[UUID] = mapped_column(ForeignKey("administrative_regions.id"), index=True)
    infrastructure_type: Mapped[str] = mapped_column(String(40), index=True)
    gap_score: Mapped[float] = mapped_column(Float)
    coverage_value: Mapped[float | None] = mapped_column(Float, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    period: Mapped[str] = mapped_column(String(30))
    dataset_version: Mapped[str] = mapped_column(String(100), default="synthetic-2025.1")


class DemographicIndicator(Base):
    __tablename__ = "demographic_indicators"
    __table_args__ = (UniqueConstraint("region_id", "metric", "period", "dataset_version", name="uq_demographic_indicator"),)

    id: Mapped[UUID] = uuid_pk()
    region_id: Mapped[UUID] = mapped_column(ForeignKey("administrative_regions.id"), index=True)
    metric: Mapped[str] = mapped_column(String(100), index=True)
    value: Mapped[float] = mapped_column(Float)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.8)
    period: Mapped[str] = mapped_column(String(30))
    dataset_version: Mapped[str] = mapped_column(String(100))


class Dataset(Base):
    __tablename__ = "datasets"
    __table_args__ = (UniqueConstraint("name", name="uq_dataset_name"),)

    id: Mapped[UUID] = uuid_pk()
    name: Mapped[str] = mapped_column(String(180))
    source_url: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    owner: Mapped[str | None] = mapped_column(String(180), nullable=True)
    license: Mapped[str | None] = mapped_column(String(180), nullable=True)
    data_mode: Mapped[str] = mapped_column(String(32), default="observed")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    versions: Mapped[list[DatasetVersion]] = relationship(back_populates="dataset", cascade="all, delete-orphan")


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = (UniqueConstraint("dataset_id", "version", name="uq_dataset_version"),)

    id: Mapped[UUID] = uuid_pk()
    dataset_id: Mapped[UUID] = mapped_column(ForeignKey("datasets.id"), index=True)
    version: Mapped[str] = mapped_column(String(100))
    checksum: Mapped[str | None] = mapped_column(String(128), nullable=True)
    coverage_level: Mapped[str] = mapped_column(String(80))
    country_code: Mapped[str | None] = mapped_column(String(3), nullable=True)
    update_frequency: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="registered", index=True)
    retrieved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    valid_from: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    valid_to: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    metadata_json: Mapped[dict] = mapped_column("metadata", JSON, default=dict)

    dataset: Mapped[Dataset] = relationship(back_populates="versions")


class GovernmentProject(Base):
    __tablename__ = "government_projects"
    __table_args__ = (Index("ix_projects_region_type_status", "region_id", "project_type", "status"),)

    id: Mapped[UUID] = uuid_pk()
    region_id: Mapped[UUID] = mapped_column(ForeignKey("administrative_regions.id"), index=True)
    name: Mapped[str] = mapped_column(String(300))
    project_type: Mapped[str] = mapped_column(String(40), index=True)
    status: Mapped[str] = mapped_column(String(40), index=True)
    budget: Mapped[float | None] = mapped_column(Float, nullable=True)
    overlap_probability: Mapped[float] = mapped_column(Float, default=0.0)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    geometry: Mapped[dict | None] = mapped_column(GeometryJSON("POINT"), nullable=True)
    dataset_version: Mapped[str] = mapped_column(String(100), default="synthetic-2025.1")


class InvestmentPlan(Base):
    __tablename__ = "investment_plans"
    __table_args__ = (Index("ix_investment_plan_region_sector_period", "region_id", "sector", "period"),)

    id: Mapped[UUID] = uuid_pk()
    region_id: Mapped[UUID] = mapped_column(ForeignKey("administrative_regions.id"), index=True)
    sector: Mapped[str] = mapped_column(String(40), index=True)
    planned_amount: Mapped[float] = mapped_column(Float)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    period: Mapped[str] = mapped_column(String(30))
    status: Mapped[str] = mapped_column(String(40), default="planned")
    dataset_version: Mapped[str] = mapped_column(String(100))


class RequestCluster(Base):
    __tablename__ = "request_clusters"
    __table_args__ = (Index("ix_clusters_region_type_window", "region_id", "infrastructure_type", "window_start"),)

    id: Mapped[UUID] = uuid_pk()
    region_id: Mapped[UUID | None] = mapped_column(ForeignKey("administrative_regions.id"), nullable=True, index=True)
    infrastructure_type: Mapped[str] = mapped_column(String(40), index=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    window_end: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    confidence: Mapped[float] = mapped_column(Float, default=0.5)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    geometry: Mapped[dict | None] = mapped_column(GeometryJSON("POINT"), nullable=True)


class DemandHotspot(Base):
    __tablename__ = "demand_hotspots"
    __table_args__ = (Index("ix_hotspots_priority_region", "priority_score", "region_id"),)

    id: Mapped[UUID] = uuid_pk()
    region_id: Mapped[UUID | None] = mapped_column(ForeignKey("administrative_regions.id"), nullable=True, index=True)
    cluster_id: Mapped[UUID | None] = mapped_column(ForeignKey("request_clusters.id"), nullable=True)
    infrastructure_type: Mapped[str] = mapped_column(String(40), index=True)
    priority_level: Mapped[str] = mapped_column(String(32), default="emerging")
    request_count: Mapped[int] = mapped_column(Integer, default=0)
    affected_population: Mapped[int] = mapped_column(Integer, default=0)
    demand_intensity: Mapped[float] = mapped_column(Float)
    priority_score: Mapped[float] = mapped_column(Float, index=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    geometry: Mapped[dict | None] = mapped_column(GeometryJSON("POINT"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())

    region: Mapped[AdministrativeRegion | None] = relationship(back_populates="hotspots")
    scores: Mapped[list[PriorityScore]] = relationship(back_populates="hotspot", cascade="all, delete-orphan")


class PriorityScore(Base):
    __tablename__ = "priority_scores"
    __table_args__ = (Index("ix_priority_scores_hotspot_calculated", "hotspot_id", "calculated_at"),)

    id: Mapped[UUID] = uuid_pk()
    hotspot_id: Mapped[UUID] = mapped_column(ForeignKey("demand_hotspots.id"), index=True)
    score: Mapped[float] = mapped_column(Float, index=True)
    components_json: Mapped[dict] = mapped_column(JSON, default=dict)
    weights_json: Mapped[dict] = mapped_column(JSON, default=dict)
    penalties_json: Mapped[dict] = mapped_column(JSON, default=dict)
    methodology_version: Mapped[str] = mapped_column(String(40), default="1.0")
    dataset_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    calculated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    hotspot: Mapped[DemandHotspot] = relationship(back_populates="scores")
    recommendation: Mapped[Recommendation | None] = relationship(back_populates="priority_score", uselist=False, cascade="all, delete-orphan")


class Recommendation(Base):
    __tablename__ = "recommendations"
    __table_args__ = (Index("ix_recommendations_status_score", "status", "priority_score_id"),)

    id: Mapped[UUID] = uuid_pk()
    priority_score_id: Mapped[UUID] = mapped_column(ForeignKey("priority_scores.id"), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(300))
    action_code: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(40), default="proposed")
    confidence: Mapped[float] = mapped_column(Float)
    estimated_cost: Mapped[float | None] = mapped_column(Float, nullable=True)
    estimated_beneficiaries: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="INR")
    explanation: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    priority_score: Mapped[PriorityScore] = relationship(back_populates="recommendation")
    evidence: Mapped[list[RecommendationEvidence]] = relationship(back_populates="recommendation", cascade="all, delete-orphan")


class RecommendationEvidence(Base):
    __tablename__ = "recommendation_evidence"
    __table_args__ = (Index("ix_recommendation_evidence_type", "recommendation_id", "evidence_type"),)

    id: Mapped[UUID] = uuid_pk()
    recommendation_id: Mapped[UUID] = mapped_column(ForeignKey("recommendations.id"), index=True)
    evidence_type: Mapped[str] = mapped_column(String(80))
    metric_name: Mapped[str] = mapped_column(String(120))
    value_json: Mapped[str] = mapped_column(Text)
    unit: Mapped[str | None] = mapped_column(String(50), nullable=True)
    source_ref: Mapped[str | None] = mapped_column(String(300), nullable=True)

    recommendation: Mapped[Recommendation] = relationship(back_populates="evidence")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_resource_time", "resource_type", "resource_id", "occurred_at"),)

    id: Mapped[UUID] = uuid_pk()
    actor_id: Mapped[UUID | None] = mapped_column(nullable=True, index=True)
    action: Mapped[str] = mapped_column(String(100), index=True)
    resource_type: Mapped[str] = mapped_column(String(100), index=True)
    resource_id: Mapped[str] = mapped_column(String(64))
    request_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    before_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    after_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
