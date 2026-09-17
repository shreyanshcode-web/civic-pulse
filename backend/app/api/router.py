"""Versioned REST routes for the CivicPulse modular-monolith MVP."""

from __future__ import annotations

import hashlib
import tempfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any
from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.logging import get_request_id
from app.core.rate_limit import enforce_submission_rate_limit
from app.core.security import Actor, Role, get_current_actor, hash_password, issue_access_token, require_roles, verify_password
from app.db.session import SessionLocal, get_db
from app.models import (
    AuditLog,
    CitizenRequest,
    Dataset,
    DatasetVersion,
    Location,
    MediaUpload,
    RequestMedia,
    RequestProcessingJob,
    Role as RoleModel,
    User,
    UserRole,
)
from app.schemas.auth import AuthSession, CitizenCredentials
from app.schemas.admin import DatasetRegistration, DatasetRegistrationRead, ProcessingJobRead
from app.schemas.analytics import (
    HotspotRead,
    OverviewRead,
    PriorityProjectCard,
    RecommendationRead,
    RegionDevelopmentSummary,
    SimulationCreate,
    SimulationRead,
)
from app.schemas.common import APIResponse, Meta
from app.schemas.requests import (
    CitizenRequestCreate,
    CitizenRequestRead,
    ClassificationRead,
    InfrastructureType,
    LocationHint,
    MediaUploadRead,
    RequestAccepted,
    RequestStatus,
    RequestStatusRead,
)
from app.services.analytics import AnalyticsService
from app.services.processing import RequestProcessor, normalized_content_hash
from app.services.queue import QueueUnavailableError, enqueue_request_processing
from app.providers import build_provider_set
from app.providers.contracts import AIDiagnostics, ProviderError


api_router = APIRouter()

DatabaseSession = Annotated[Session, Depends(get_db)]
AnalystActor = Annotated[Actor, Depends(require_roles(Role.ANALYST, Role.POLICYMAKER, Role.ADMIN, Role.DATA_MANAGER))]
PolicymakerActor = Annotated[Actor, Depends(require_roles(Role.POLICYMAKER, Role.ADMIN))]
AdminActor = Annotated[Actor, Depends(require_roles(Role.ADMIN, Role.DATA_MANAGER))]


def _meta(settings: Settings) -> Meta:
    return Meta(request_id=get_request_id(), data_mode=settings.data_mode)


def _response(data: Any, settings: Settings) -> APIResponse[Any]:
    return APIResponse(data=data, meta=_meta(settings))


def _not_found(resource: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail={"code": "NOT_FOUND", "message": f"{resource} was not found"},
    )


def _record_audit(session: Session, action: str, resource_type: str, resource_id: str, actor_id: str | None = None) -> None:
    session.add(
        AuditLog(
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
            actor_id=None,
            request_id=get_request_id(),
            after_hash=hashlib.sha256(f"{action}:{resource_id}".encode()).hexdigest(),
        )
    )


def _process_request_locally(request_id: UUID) -> None:
    with SessionLocal() as session:
        RequestProcessor().process(session, request_id)


def _media_extension(filename: str | None) -> str:
    suffix = Path(filename or "").suffix.casefold()
    return suffix if suffix and suffix[1:].isalnum() and len(suffix) <= 12 else ""


def _request_read(request: CitizenRequest) -> CitizenRequestRead:
    location = None
    if request.location is not None:
        location = LocationHint(
            latitude=request.location.latitude,
            longitude=request.location.longitude,
            country_code=request.location.country_code,
            state=request.location.state,
            district=request.location.district,
            village=request.location.village,
            free_text=request.location.formatted_label,
        )
    classification = None
    if request.classification is not None:
        classification = ClassificationRead(
            intent=request.classification.intent,
            infrastructure_type=InfrastructureType(request.classification.infrastructure_type),
            problem_type=request.classification.problem_type,
            severity=request.classification.severity,
            urgency=request.classification.urgency,
            confidence=request.classification.confidence,
            affected_services=request.classification.affected_services or [],
            model_version=request.classification.model_version,
        )
    return CitizenRequestRead(
        id=request.id,
        source=request.source,
        original_text=request.original_text,
        original_language=request.original_language,
        translated_text=request.translated_text,
        status=RequestStatus(request.status),
        duplicate_of_id=request.duplicate_of_id,
        cluster_id=request.cluster_id,
        created_at=request.created_at,
        processed_at=request.processed_at,
        location=location,
        classification=classification,
    )


def _can_view_request(actor: Actor, request: CitizenRequest) -> bool:
    staff_roles = {Role.ANALYST, Role.POLICYMAKER, Role.ADMIN, Role.DATA_MANAGER}
    return actor.has_any_role(staff_roles) or request.reporter_subject == actor.subject


@api_router.get("/health/ai", response_model=APIResponse[dict[str, object]], tags=["health"], summary="Inspect configured AI provider readiness")
def ai_health(_: AdminActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[dict[str, object]]:
    """Return credential-safe AI diagnostics without sending a generation prompt."""

    try:
        provider = build_provider_set(settings).llm
        diagnostics = getattr(provider, "diagnostics", None)
        report = diagnostics() if callable(diagnostics) else AIDiagnostics(
            provider=getattr(provider, "provider_name", settings.ai_provider),
            configured=True,
            reachable=False,
            model_available=False,
            structured_output_supported=False,
            embedding_available=False,
            detail="The configured provider has no diagnostics implementation",
        )
    except (ProviderError, ValueError) as error:
        report = AIDiagnostics(
            provider=settings.ai_provider,
            configured=False,
            reachable=False,
            model_available=False,
            structured_output_supported=False,
            embedding_available=False,
            detail=type(error).__name__,
        )
    return _response({
        "provider": report.provider,
        "configured": report.configured,
        "reachable": report.reachable,
        "model_available": report.model_available,
        "structured_output_supported": report.structured_output_supported,
        "embedding_available": report.embedding_available,
        "model": report.model,
        "embedding_model": report.embedding_model,
        "detail": report.detail,
    }, settings)


@api_router.post("/auth/register", status_code=status.HTTP_201_CREATED, response_model=APIResponse[AuthSession], tags=["auth"], summary="Create a citizen account")
def auth_register(payload: CitizenCredentials, session: DatabaseSession, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[AuthSession]:
    email = str(payload.email).casefold()
    if session.scalar(select(User).where(User.email == email)) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail={"code": "EMAIL_IN_USE", "message": "An account with this email already exists"})
    citizen_role = session.scalar(select(RoleModel).where(RoleModel.name == Role.CITIZEN.value))
    if citizen_role is None:
        citizen_role = RoleModel(name=Role.CITIZEN.value, description="Citizen mobile and web user")
        session.add(citizen_role)
        session.flush()
    subject = f"citizen:{uuid4()}"
    user = User(subject=subject, email=email, display_name=payload.display_name, password_hash=hash_password(payload.password), preferred_language=payload.preferred_language)
    session.add(user)
    session.flush()
    session.add(UserRole(user_id=user.id, role_id=citizen_role.id))
    session.commit()
    roles = {Role.CITIZEN}
    return _response(AuthSession(access_token=issue_access_token(subject, roles, settings), subject=subject, roles=[Role.CITIZEN.value]), settings)


@api_router.post("/auth/login", response_model=APIResponse[AuthSession], tags=["auth"], summary="Sign in a citizen")
def auth_login(payload: CitizenCredentials, session: DatabaseSession, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[AuthSession]:
    user = session.scalar(select(User).where(User.email == str(payload.email).casefold()))
    if user is None or not verify_password(payload.password, user.password_hash) or user.status != "active":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail={"code": "INVALID_CREDENTIALS", "message": "Email or password is incorrect"})
    role_names = session.scalars(select(RoleModel.name).join(UserRole, UserRole.role_id == RoleModel.id).where(UserRole.user_id == user.id)).all()
    roles = {Role(name) for name in role_names}
    return _response(AuthSession(access_token=issue_access_token(user.subject, roles, settings), subject=user.subject, roles=sorted(role.value for role in roles)), settings)


@api_router.get("/auth/me", response_model=APIResponse[dict[str, Any]], tags=["auth"], summary="Inspect the current identity")
def auth_me(actor: Annotated[Actor, Depends(get_current_actor)], settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[dict[str, Any]]:
    return _response({"subject": actor.subject, "roles": sorted(role.value for role in actor.roles)}, settings)


@api_router.post(
    "/uploads",
    status_code=status.HTTP_201_CREATED,
    response_model=APIResponse[MediaUploadRead],
    tags=["uploads"],
    summary="Store an evidence file through the configured S3-compatible provider",
)
async def upload_evidence(
    request: Request,
    file: Annotated[UploadFile, File(...)],
    session: DatabaseSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> APIResponse[MediaUploadRead]:
    enforce_submission_rate_limit(request, settings)
    mime_type = file.content_type or "application/octet-stream"
    if not (mime_type.startswith("audio/") or mime_type.startswith("image/") or mime_type == "application/pdf"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail={"code": "UNSUPPORTED_MEDIA", "message": "Only audio, image, and PDF evidence is accepted"},
        )
    digest = hashlib.sha256()
    size_bytes = 0
    temporary = tempfile.NamedTemporaryFile(prefix="civicpulse-upload-", suffix=_media_extension(file.filename), delete=False)
    temporary_path = Path(temporary.name)
    try:
        while chunk := await file.read(1024 * 1024):
            size_bytes += len(chunk)
            if size_bytes > settings.max_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail={"code": "MEDIA_TOO_LARGE", "message": "Evidence exceeds the configured size limit"},
                )
            digest.update(chunk)
            temporary.write(chunk)
        temporary.close()
        if size_bytes == 0:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": "EMPTY_MEDIA", "message": "Evidence file is empty"},
            )
        checksum = digest.hexdigest()
        existing = session.scalar(select(MediaUpload).where(MediaUpload.sha256 == checksum, MediaUpload.status == "uploaded"))
        if existing is not None:
            return _response(
                MediaUploadRead(
                    upload_id=existing.id,
                    object_key=existing.object_key,
                    mime_type=existing.mime_type,
                    sha256=existing.sha256,
                    size_bytes=existing.size_bytes,
                    status=existing.status,
                ),
                settings,
            )
        object_key = f"evidence/{checksum[:2]}/{checksum}{_media_extension(file.filename)}"
        try:
            stored = build_provider_set(settings).object_storage.put_file(temporary_path, object_key, mime_type)
        except ProviderError as error:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"code": "OBJECT_STORAGE_UNAVAILABLE", "message": "Evidence storage is temporarily unavailable"},
            ) from error
        upload = MediaUpload(
            object_key=stored.object_key,
            mime_type=stored.mime_type,
            sha256=stored.sha256,
            size_bytes=stored.size_bytes,
        )
        session.add(upload)
        session.flush()
        _record_audit(session, "evidence_uploaded", "media_upload", str(upload.id))
        session.commit()
        return _response(
            MediaUploadRead(
                upload_id=upload.id,
                object_key=upload.object_key,
                mime_type=upload.mime_type,
                sha256=upload.sha256,
                size_bytes=upload.size_bytes,
                status=upload.status,
            ),
            settings,
        )
    finally:
        temporary.close()
        temporary_path.unlink(missing_ok=True)
        await file.close()


@api_router.post(
    "/requests",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=APIResponse[RequestAccepted],
    tags=["citizen requests"],
    summary="Submit a citizen development signal",
)
def create_citizen_request(
    payload: CitizenRequestCreate,
    background_tasks: BackgroundTasks,
    request: Request,
    session: DatabaseSession,
    actor: Annotated[Actor, Depends(get_current_actor)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> APIResponse[RequestAccepted]:
    """Persist evidence first, then dispatch asynchronous normalization."""

    enforce_submission_rate_limit(request, settings)

    if payload.source_reference:
        existing = session.scalar(
            select(CitizenRequest).where(
                CitizenRequest.source == payload.source.value,
                CitizenRequest.source_reference == payload.source_reference,
            )
        )
        if existing is not None:
            accepted = RequestAccepted(
                request_id=existing.id,
                status=RequestStatus(existing.status),
                status_url=f"/api/v1/requests/{existing.id}/status",
            )
            return _response(accepted, settings)

    for item in payload.media:
        if not (item.mime_type.startswith("audio/") or item.mime_type.startswith("image/") or item.mime_type == "application/pdf"):
            raise HTTPException(
                status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                detail={"code": "UNSUPPORTED_MEDIA", "message": "Only audio, image, and PDF evidence is accepted"},
            )
        if item.size_bytes > settings.max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail={"code": "MEDIA_TOO_LARGE", "message": "Evidence exceeds the configured size limit"},
            )
        uploaded_media = session.scalar(
            select(MediaUpload).where(
                MediaUpload.object_key == item.object_key,
                MediaUpload.sha256 == item.sha256,
                MediaUpload.status == "uploaded",
            )
        )
        if uploaded_media is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail={"code": "UNKNOWN_MEDIA", "message": "Evidence must be uploaded before it is attached to a request"},
            )

    location_id: UUID | None = None
    location_input = payload.location
    free_text = payload.location_hint or (location_input.free_text if location_input else None)
    if location_input is not None or free_text:
        location = Location(
            latitude=location_input.latitude if location_input else None,
            longitude=location_input.longitude if location_input else None,
            country_code=location_input.country_code if location_input else "IN",
            state=location_input.state if location_input else None,
            district=location_input.district if location_input else None,
            village=location_input.village if location_input else None,
            formatted_label=free_text,
            confidence=0.94 if location_input and location_input.latitude is not None else 0.55,
            resolution_method="provided" if location_input else "free_text",
        )
        session.add(location)
        session.flush()
        location_id = location.id

    request = CitizenRequest(
        source=payload.source.value,
        source_reference=payload.source_reference,
        reporter_subject=actor.subject,
        original_text=payload.raw_text,
        original_language=payload.language,
        content_hash=normalized_content_hash(payload.raw_text),
        status=RequestStatus.RECEIVED.value,
        metadata_json=payload.metadata,
        location_id=location_id,
    )
    session.add(request)
    session.flush()
    for item in payload.media:
        session.add(
            RequestMedia(
                request_id=request.id,
                object_key=item.object_key,
                mime_type=item.mime_type,
                sha256=item.sha256,
                size_bytes=item.size_bytes,
            )
        )
    session.add(
        RequestProcessingJob(
            request_id=request.id,
            step="normalize",
            status="queued",
            idempotency_key=f"normalize:{request.id}:{request.content_hash or 'media'}:v1",
        )
    )
    _record_audit(session, "request_submitted", "citizen_request", str(request.id))
    session.commit()
    session.refresh(request)

    try:
        queued = enqueue_request_processing(request.id)
    except QueueUnavailableError as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"code": "QUEUE_UNAVAILABLE", "message": "Submission was stored but processing is temporarily delayed"},
        ) from error
    if not queued:
        if settings.allow_in_process_tasks:
            background_tasks.add_task(_process_request_locally, request.id)
        else:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"code": "QUEUE_REQUIRED", "message": "A background processing queue is required for this deployment"},
            )
    accepted = RequestAccepted(
        request_id=request.id,
        status=RequestStatus(request.status),
        status_url=f"/api/v1/requests/{request.id}/status",
    )
    return _response(accepted, settings)


@api_router.get("/my/requests", response_model=APIResponse[list[CitizenRequestRead]], tags=["citizen requests"], summary="List the authenticated citizen's reports")
def list_my_requests(
    session: DatabaseSession,
    actor: Annotated[Actor, Depends(get_current_actor)],
    settings: Annotated[Settings, Depends(get_settings)],
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> APIResponse[list[CitizenRequestRead]]:
    records = session.scalars(select(CitizenRequest).where(CitizenRequest.reporter_subject == actor.subject).order_by(CitizenRequest.created_at.desc()).limit(limit)).all()
    return _response([_request_read(record) for record in records], settings)


@api_router.get(
    "/requests/{request_id}",
    response_model=APIResponse[CitizenRequestRead],
    tags=["citizen requests"],
    summary="Read a citizen's own report or staff-reviewed evidence",
)
def read_citizen_request(
    request_id: UUID,
    session: DatabaseSession,
    actor: Annotated[Actor, Depends(get_current_actor)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> APIResponse[CitizenRequestRead]:
    request = session.get(CitizenRequest, request_id)
    if request is None:
        raise _not_found("Citizen request")
    if not _can_view_request(actor, request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"code": "FORBIDDEN", "message": "You cannot access this report"})
    _record_audit(session, "request_evidence_viewed", "citizen_request", str(request.id))
    session.commit()
    return _response(_request_read(request), settings)


@api_router.get(
    "/requests/{request_id}/status",
    response_model=APIResponse[RequestStatusRead],
    tags=["citizen requests"],
    summary="Check asynchronous processing status",
)
def request_status(
    request_id: UUID,
    session: DatabaseSession,
    actor: Annotated[Actor, Depends(get_current_actor)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> APIResponse[RequestStatusRead]:
    request = session.get(CitizenRequest, request_id)
    if request is None:
        raise _not_found("Citizen request")
    if not _can_view_request(actor, request):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail={"code": "FORBIDDEN", "message": "You cannot access this report"})
    latest_job = session.scalar(
        select(RequestProcessingJob)
        .where(RequestProcessingJob.request_id == request.id)
        .order_by(RequestProcessingJob.created_at.desc())
    )
    return _response(
        RequestStatusRead(
            id=request.id,
            status=RequestStatus(request.status),
            updated_at=request.updated_at,
            latest_step=latest_job.step if latest_job else None,
            retry_count=latest_job.retry_count if latest_job else 0,
            review_reason=request.review_reason,
        ),
        settings,
    )


@api_router.get(
    "/admin/requests/{request_id}/ai-trace",
    response_model=APIResponse[dict[str, object]],
    tags=["admin"],
    summary="Read privacy-safe AI processing evidence for a request",
)
def request_ai_trace(
    request_id: UUID,
    session: DatabaseSession,
    actor: AdminActor,
    settings: Annotated[Settings, Depends(get_settings)],
) -> APIResponse[dict[str, object]]:
    """Expose model provenance and validated outputs without returning citizen text."""

    citizen_request = session.get(CitizenRequest, request_id)
    if citizen_request is None:
        raise _not_found("Citizen request")
    classification = citizen_request.classification
    jobs = session.scalars(
        select(RequestProcessingJob)
        .where(RequestProcessingJob.request_id == request_id)
        .order_by(RequestProcessingJob.created_at.asc())
    ).all()
    _record_audit(session, "ai_trace_viewed", "citizen_request", str(request_id), actor.subject)
    session.commit()
    return _response(
        {
            "request_id": str(request_id),
            "input_language": citizen_request.original_language,
            "status": citizen_request.status,
            "classification": {
                "provider": classification.provider,
                "model": classification.model_version,
                "structured_output": classification.raw_output,
                "confidence": classification.confidence,
                "review_status": classification.review_status,
            }
            if classification is not None
            else None,
            "embedding": {
                "generated": citizen_request.embedding is not None,
                "model": citizen_request.embedding.model_name if citizen_request.embedding else None,
                "dimensions": citizen_request.embedding.dimensions if citizen_request.embedding else None,
            },
            "duplicate": {
                "matched": citizen_request.duplicate_of_id is not None,
                "similarity": citizen_request.similarity_score,
            },
            "steps": [{"step": job.step, "status": job.status} for job in jobs],
        },
        settings,
    )


@api_router.get("/analytics/overview", response_model=APIResponse[OverviewRead], tags=["analytics"], summary="Read national development overview")
def analytics_overview(session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[OverviewRead]:
    return _response(AnalyticsService(session, settings.data_mode).overview(), settings)


@api_router.get("/analytics/demand", response_model=APIResponse[dict[str, Any]], tags=["analytics"], summary="Read demand mix and hotspots")
def analytics_demand(session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[dict[str, Any]]:
    return _response(AnalyticsService(session, settings.data_mode).demand_breakdown(), settings)


@api_router.get("/analytics/infrastructure", response_model=APIResponse[list[dict[str, Any]]], tags=["analytics"], summary="Read infrastructure gaps")
def analytics_infrastructure(session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[list[dict[str, Any]]]:
    return _response(AnalyticsService(session, settings.data_mode).infrastructure_gaps(), settings)


@api_router.get("/hotspots", response_model=APIResponse[list[HotspotRead]], tags=["hotspots"], summary="List ranked development-demand hotspots")
def list_hotspots(
    session: DatabaseSession,
    _: AnalystActor,
    settings: Annotated[Settings, Depends(get_settings)],
    region_id: UUID | None = None,
    sector: InfrastructureType | None = None,
    minimum_score: Annotated[float | None, Query(ge=0, le=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> APIResponse[list[HotspotRead]]:
    return _response(AnalyticsService(session, settings.data_mode).hotspots(region_id, sector, minimum_score, limit), settings)


@api_router.get("/hotspots/{hotspot_id}", response_model=APIResponse[HotspotRead], tags=["hotspots"], summary="Read one hotspot")
def get_hotspot(hotspot_id: UUID, session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[HotspotRead]:
    hotspot = AnalyticsService(session, settings.data_mode).hotspot(hotspot_id)
    if hotspot is None:
        raise _not_found("Hotspot")
    return _response(hotspot, settings)


@api_router.get("/regions/{region_id}/development-summary", response_model=APIResponse[RegionDevelopmentSummary], tags=["regions"], summary="Read evidence and intelligence for one region")
def region_development_summary(region_id: UUID, session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[RegionDevelopmentSummary]:
    summary = AnalyticsService(session, settings.data_mode).region_summary(region_id)
    if summary is None:
        raise _not_found("Administrative region")
    return _response(summary, settings)


@api_router.get("/recommendations", response_model=APIResponse[list[PriorityProjectCard]], tags=["recommendations"], summary="List policy recommendations")
def list_recommendations(
    session: DatabaseSession,
    _: PolicymakerActor,
    settings: Annotated[Settings, Depends(get_settings)],
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> APIResponse[list[PriorityProjectCard]]:
    return _response(AnalyticsService(session, settings.data_mode).recommendation_cards(limit), settings)


@api_router.get("/recommendations/{recommendation_id}/evidence", response_model=APIResponse[list[dict[str, Any]]], tags=["recommendations"], summary="Read recommendation evidence")
def recommendation_evidence(recommendation_id: UUID, session: DatabaseSession, _: PolicymakerActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[list[dict[str, Any]]]:
    recommendation = AnalyticsService(session, settings.data_mode).recommendation(recommendation_id)
    if recommendation is None:
        raise _not_found("Recommendation")
    return _response([item.model_dump(mode="json") for item in recommendation.evidence], settings)


@api_router.get("/recommendations/{recommendation_id}", response_model=APIResponse[RecommendationRead], tags=["recommendations"], summary="Read explainable policy recommendation")
def get_recommendation(recommendation_id: UUID, session: DatabaseSession, _: PolicymakerActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[RecommendationRead]:
    recommendation = AnalyticsService(session, settings.data_mode).recommendation(recommendation_id)
    if recommendation is None:
        raise _not_found("Recommendation")
    return _response(recommendation, settings)


@api_router.get("/infrastructure/gaps", response_model=APIResponse[list[dict[str, Any]]], tags=["infrastructure"], summary="List versioned infrastructure gap indicators")
def list_infrastructure_gaps(session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)], region_id: UUID | None = None) -> APIResponse[list[dict[str, Any]]]:
    return _response(AnalyticsService(session, settings.data_mode).infrastructure_gaps(region_id), settings)


@api_router.get("/projects", response_model=APIResponse[list[dict[str, Any]]], tags=["projects"], summary="List public-project overlap candidates")
def list_projects(session: DatabaseSession, _: AnalystActor, settings: Annotated[Settings, Depends(get_settings)], region_id: UUID | None = None) -> APIResponse[list[dict[str, Any]]]:
    return _response(AnalyticsService(session, settings.data_mode).projects(region_id), settings)


@api_router.post("/simulations", response_model=APIResponse[SimulationRead], tags=["simulations"], summary="Run an explicitly simulated budget scenario")
def create_simulation(payload: SimulationCreate, session: DatabaseSession, _: PolicymakerActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[SimulationRead]:
    simulation = AnalyticsService(session, settings.data_mode).simulate(payload)
    return _response(simulation, settings)


@api_router.post("/admin/datasets", status_code=status.HTTP_202_ACCEPTED, response_model=APIResponse[DatasetRegistrationRead], tags=["admin"], summary="Register versioned dataset provenance")
def register_dataset(payload: DatasetRegistration, session: DatabaseSession, actor: AdminActor, settings: Annotated[Settings, Depends(get_settings)]) -> APIResponse[DatasetRegistrationRead]:
    dataset = session.scalar(select(Dataset).where(Dataset.name == payload.name))
    if dataset is None:
        dataset = Dataset(
            name=payload.name,
            source_url=str(payload.source_url) if payload.source_url else None,
            owner=payload.owner,
            license=payload.license,
            data_mode=payload.data_mode,
        )
        session.add(dataset)
        session.flush()
    existing_version = session.scalar(
        select(DatasetVersion).where(DatasetVersion.dataset_id == dataset.id, DatasetVersion.version == payload.version)
    )
    if existing_version is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"code": "DATASET_VERSION_EXISTS", "message": "This dataset version is already registered"},
        )
    dataset_version = DatasetVersion(
        dataset_id=dataset.id,
        version=payload.version,
        checksum=payload.checksum,
        coverage_level=payload.coverage_level,
        country_code=payload.country_code.upper() if payload.country_code else None,
        update_frequency=payload.update_frequency,
        status="registered",
        metadata_json=payload.metadata,
    )
    session.add(dataset_version)
    session.flush()
    _record_audit(session, "dataset_registered", "dataset_version", str(dataset_version.id), actor.subject)
    session.commit()
    session.refresh(dataset_version)
    return _response(
        DatasetRegistrationRead(
            dataset_id=dataset.id,
            dataset_version_id=dataset_version.id,
            name=dataset.name,
            version=dataset_version.version,
            status=dataset_version.status,
            registered_at=dataset_version.retrieved_at,
        ),
        settings,
    )


@api_router.get("/admin/jobs", response_model=APIResponse[list[ProcessingJobRead]], tags=["admin"], summary="Inspect processing job state")
def list_processing_jobs(
    session: DatabaseSession,
    _: AdminActor,
    settings: Annotated[Settings, Depends(get_settings)],
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> APIResponse[list[ProcessingJobRead]]:
    jobs = session.execute(select(RequestProcessingJob).order_by(RequestProcessingJob.created_at.desc()).limit(limit)).scalars().all()
    return _response(
        [
            ProcessingJobRead(
                id=job.id,
                request_id=job.request_id,
                step=job.step,
                status=job.status,
                retry_count=job.retry_count,
                error_code=job.error_code,
                created_at=job.created_at,
                completed_at=job.completed_at,
            )
            for job in jobs
        ],
        settings,
    )
