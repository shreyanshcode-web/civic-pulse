"""Cross-database types that use PostGIS/pgvector in PostgreSQL and safe
development representations in SQLite.

The source of truth remains PostgreSQL in deployed environments. SQLite keeps
the same Python contracts available for unit tests and a no-service local demo.
"""

from __future__ import annotations

from typing import Any

from geoalchemy2 import Geometry, WKTElement
from pgvector.sqlalchemy import VECTOR
from sqlalchemy import JSON
from sqlalchemy.types import TypeDecorator


class GeometryJSON(TypeDecorator[Any]):
    """Store GeoJSON locally and a real PostGIS geometry in PostgreSQL."""

    impl = JSON
    cache_ok = True

    def __init__(self, geometry_type: str) -> None:
        super().__init__()
        self.geometry_type = geometry_type.upper()

    def load_dialect_impl(self, dialect):  # type: ignore[no-untyped-def]
        if dialect.name == "postgresql":
            return dialect.type_descriptor(Geometry(self.geometry_type, srid=4326))
        return dialect.type_descriptor(JSON())

    def process_bind_param(self, value: Any, dialect):  # type: ignore[no-untyped-def]
        if value is None:
            return None
        if dialect.name != "postgresql":
            return value
        if isinstance(value, WKTElement):
            return value
        if isinstance(value, dict):
            geometry_name = str(value.get("type", "")).upper()
            coordinates = value.get("coordinates")
            if geometry_name == "POINT" and isinstance(coordinates, (list, tuple)) and len(coordinates) == 2:
                return WKTElement(f"POINT({coordinates[0]} {coordinates[1]})", srid=4326)
        if isinstance(value, str):
            return WKTElement(value, srid=4326)
        raise ValueError(f"Expected GeoJSON/WKT for {self.geometry_type} geometry")

    def process_result_value(self, value: Any, dialect):  # type: ignore[no-untyped-def]
        return value


class EmbeddingVector(TypeDecorator[list[float]]):
    """Use pgvector in PostgreSQL while allowing JSON-backed local tests."""

    impl = JSON
    cache_ok = True

    def __init__(self, dimensions: int = 384) -> None:
        super().__init__()
        self.dimensions = dimensions

    def load_dialect_impl(self, dialect):  # type: ignore[no-untyped-def]
        if dialect.name == "postgresql":
            return dialect.type_descriptor(VECTOR(self.dimensions))
        return dialect.type_descriptor(JSON())
