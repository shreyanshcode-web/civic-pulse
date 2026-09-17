"""Small, transparent aggregation helpers used by the MVP processing path."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AdministrativeRegion, CitizenRequest, DemandHotspot


def aggregate_request(session: Session, request: CitizenRequest) -> None:
    """Add one processed request to its matching seeded/known hotspot.

    The production-scale replacement can use H3 or DBSCAN behind this same
    function boundary. The MVP intentionally aggregates by resolved district
    and infrastructure type so its behaviour is inspectable.
    """

    if request.location is None or request.classification is None:
        return
    if not request.location.district:
        return

    region = session.scalar(
        select(AdministrativeRegion).where(
            AdministrativeRegion.country_code == request.location.country_code,
            AdministrativeRegion.name.ilike(request.location.district),
        )
    )
    if region is None:
        return

    hotspot = session.scalar(
        select(DemandHotspot).where(
            DemandHotspot.region_id == region.id,
            DemandHotspot.infrastructure_type == request.classification.infrastructure_type,
        )
    )
    if hotspot is None:
        return

    hotspot.request_count += 1
    hotspot.demand_intensity = min(1.0, hotspot.demand_intensity + 0.0002)
