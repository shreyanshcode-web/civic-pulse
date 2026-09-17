"""Spatial queries backed by PostGIS in production and deterministic fallback in SQLite."""

from __future__ import annotations

import math
from uuid import UUID

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import CitizenRequest, Location


def haversine_distance_metres(
    first_latitude: float,
    first_longitude: float,
    second_latitude: float,
    second_longitude: float,
) -> float:
    radius = 6_371_000
    phi_one, phi_two = math.radians(first_latitude), math.radians(second_latitude)
    delta_phi = math.radians(second_latitude - first_latitude)
    delta_lambda = math.radians(second_longitude - first_longitude)
    value = math.sin(delta_phi / 2) ** 2 + math.cos(phi_one) * math.cos(phi_two) * math.sin(delta_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(value))


def request_ids_within_radius(
    session: Session,
    latitude: float,
    longitude: float,
    radius_metres: float,
) -> list[UUID]:
    """Find signals near a point, using PostGIS geography when available."""

    if session.bind is not None and session.bind.dialect.name == "postgresql":
        rows = session.execute(
            text(
                """
                SELECT citizen_requests.id
                FROM citizen_requests
                JOIN locations ON locations.id = citizen_requests.location_id
                WHERE locations.point IS NOT NULL
                  AND ST_DWithin(
                    locations.point::geography,
                    ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography,
                    :radius_metres
                  )
                """
            ),
            {"latitude": latitude, "longitude": longitude, "radius_metres": radius_metres},
        ).scalars().all()
        return list(rows)

    rows = session.execute(
        select(CitizenRequest.id, Location.latitude, Location.longitude)
        .join(Location, CitizenRequest.location_id == Location.id)
        .where(Location.latitude.is_not(None), Location.longitude.is_not(None))
    ).all()
    return [
        request_id
        for request_id, candidate_latitude, candidate_longitude in rows
        if candidate_latitude is not None
        and candidate_longitude is not None
        and haversine_distance_metres(latitude, longitude, candidate_latitude, candidate_longitude) <= radius_metres
    ]
