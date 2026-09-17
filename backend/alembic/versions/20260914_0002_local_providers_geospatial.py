"""Add local AI artifacts, RBAC, PostGIS geometry, and pgvector storage.

Revision ID: 20260914_0002
Revises: 20260914_0001
Create Date: 2026-09-14 00:02:00
"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


revision = "20260914_0002"
down_revision = "20260914_0001"
branch_labels = None
depends_on = None


def _is_postgresql() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    is_postgresql = _is_postgresql()
    if is_postgresql:
        from geoalchemy2 import Geometry
        from pgvector.sqlalchemy import VECTOR

        op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
        point_type = Geometry("POINT", srid=4326)
        polygon_type = Geometry("MULTIPOLYGON", srid=4326)
        vector_type = VECTOR(384)
    else:
        point_type = sa.JSON()
        polygon_type = sa.JSON()
        vector_type = sa.JSON()

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("subject", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
        sa.UniqueConstraint("subject", name=op.f("uq_users_subject")),
    )
    op.create_index(op.f("ix_users_subject"), "users", ["subject"], unique=False)
    op.create_table(
        "roles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=50), nullable=False),
        sa.Column("description", sa.String(length=255), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_roles")),
        sa.UniqueConstraint("name", name=op.f("uq_roles_name")),
    )
    op.create_index(op.f("ix_roles_name"), "roles", ["name"], unique=False)
    op.create_table(
        "user_roles",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("role_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["role_id"], ["roles.id"], name=op.f("fk_user_roles_role_id_roles")),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name=op.f("fk_user_roles_user_id_users")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_user_roles")),
        sa.UniqueConstraint("user_id", "role_id", name="uq_user_role"),
    )
    op.create_index(op.f("ix_user_roles_role_id"), "user_roles", ["role_id"], unique=False)
    op.create_index(op.f("ix_user_roles_user_id"), "user_roles", ["user_id"], unique=False)

    op.create_table(
        "media_uploads",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("sha256", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_uploads")),
        sa.UniqueConstraint("object_key", name=op.f("uq_media_uploads_object_key")),
        sa.UniqueConstraint("sha256", "object_key", name="uq_media_upload_object"),
    )
    op.create_index(op.f("ix_media_uploads_object_key"), "media_uploads", ["object_key"], unique=False)
    op.create_index(op.f("ix_media_uploads_sha256"), "media_uploads", ["sha256"], unique=False)
    op.create_index(op.f("ix_media_uploads_status"), "media_uploads", ["status"], unique=False)

    op.create_table(
        "geocoding_cache",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("cache_key", sa.String(length=64), nullable=False),
        sa.Column("query", sa.String(length=1000), nullable=False),
        sa.Column("response_json", sa.JSON(), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_geocoding_cache")),
        sa.UniqueConstraint("cache_key", name="uq_geocoding_cache_key"),
    )
    op.create_index(op.f("ix_geocoding_cache_cache_key"), "geocoding_cache", ["cache_key"], unique=False)

    op.create_table(
        "demographic_indicators",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("region_id", sa.Uuid(), nullable=False),
        sa.Column("metric", sa.String(length=100), nullable=False),
        sa.Column("value", sa.Float(), nullable=False),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("period", sa.String(length=30), nullable=False),
        sa.Column("dataset_version", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(["region_id"], ["administrative_regions.id"], name=op.f("fk_demographic_indicators_region_id_administrative_regions")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demographic_indicators")),
        sa.UniqueConstraint("region_id", "metric", "period", "dataset_version", name="uq_demographic_indicator"),
    )
    op.create_index(op.f("ix_demographic_indicators_metric"), "demographic_indicators", ["metric"], unique=False)
    op.create_index(op.f("ix_demographic_indicators_region_id"), "demographic_indicators", ["region_id"], unique=False)

    op.create_table(
        "investment_plans",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("region_id", sa.Uuid(), nullable=False),
        sa.Column("sector", sa.String(length=40), nullable=False),
        sa.Column("planned_amount", sa.Float(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("period", sa.String(length=30), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("dataset_version", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(["region_id"], ["administrative_regions.id"], name=op.f("fk_investment_plans_region_id_administrative_regions")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_investment_plans")),
    )
    op.create_index(op.f("ix_investment_plans_region_id"), "investment_plans", ["region_id"], unique=False)
    op.create_index(op.f("ix_investment_plans_sector"), "investment_plans", ["sector"], unique=False)
    op.create_index("ix_investment_plan_region_sector_period", "investment_plans", ["region_id", "sector", "period"], unique=False)

    op.create_table(
        "request_translations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("source_text_hash", sa.String(length=64), nullable=False),
        sa.Column("source_language", sa.String(length=12), nullable=False),
        sa.Column("target_language", sa.String(length=12), nullable=False),
        sa.Column("translated_text", sa.Text(), nullable=False),
        sa.Column("provider", sa.String(length=100), nullable=False),
        sa.Column("model_version", sa.String(length=200), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["citizen_requests.id"], name=op.f("fk_request_translations_request_id_citizen_requests")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_translations")),
        sa.UniqueConstraint("request_id", "source_text_hash", "target_language", name="uq_request_translation"),
    )
    op.create_index(op.f("ix_request_translations_request_id"), "request_translations", ["request_id"], unique=False)

    op.create_table(
        "request_embeddings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("model_name", sa.String(length=255), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column("embedding", vector_type, nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["citizen_requests.id"], name=op.f("fk_request_embeddings_request_id_citizen_requests")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_embeddings")),
        sa.UniqueConstraint("request_id", name=op.f("uq_request_embeddings_request_id")),
    )
    op.create_index(op.f("ix_request_embeddings_content_hash"), "request_embeddings", ["content_hash"], unique=False)
    op.create_index("ix_request_embeddings_model", "request_embeddings", ["model_name"], unique=False)
    if is_postgresql:
        op.execute("CREATE INDEX ix_request_embeddings_vector_hnsw ON request_embeddings USING hnsw (embedding vector_cosine_ops)")

    op.add_column("administrative_regions", sa.Column("boundary", polygon_type, nullable=True))
    op.add_column("locations", sa.Column("point", point_type, nullable=True))
    op.add_column("government_projects", sa.Column("geometry", point_type, nullable=True))
    op.add_column("request_clusters", sa.Column("geometry", point_type, nullable=True))
    op.add_column("demand_hotspots", sa.Column("geometry", point_type, nullable=True))
    if is_postgresql:
        op.create_index("ix_regions_boundary_gist", "administrative_regions", ["boundary"], unique=False, postgresql_using="gist")
        op.create_index("ix_locations_point_gist", "locations", ["point"], unique=False, postgresql_using="gist")
        op.create_index("ix_projects_geometry_gist", "government_projects", ["geometry"], unique=False, postgresql_using="gist")
        op.create_index("ix_clusters_geometry_gist", "request_clusters", ["geometry"], unique=False, postgresql_using="gist")
        op.create_index("ix_hotspots_geometry_gist", "demand_hotspots", ["geometry"], unique=False, postgresql_using="gist")

    op.add_column("citizen_requests", sa.Column("transcription_text", sa.Text(), nullable=True))
    op.add_column("citizen_requests", sa.Column("duplicate_probability", sa.Float(), nullable=True))
    op.add_column("citizen_requests", sa.Column("similarity_score", sa.Float(), nullable=True))
    op.add_column("citizen_requests", sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("request_classifications", sa.Column("location_hints", sa.JSON(), nullable=False, server_default=sa.text("'[]'")))
    op.add_column("request_classifications", sa.Column("provider", sa.String(length=100), nullable=False, server_default="unknown"))


def downgrade() -> None:
    is_postgresql = _is_postgresql()
    if is_postgresql:
        for index in (
            "ix_hotspots_geometry_gist",
            "ix_clusters_geometry_gist",
            "ix_projects_geometry_gist",
            "ix_locations_point_gist",
            "ix_regions_boundary_gist",
            "ix_request_embeddings_vector_hnsw",
        ):
            op.execute(f"DROP INDEX IF EXISTS {index}")
    op.drop_column("request_classifications", "provider")
    op.drop_column("request_classifications", "location_hints")
    op.drop_column("citizen_requests", "completed_at")
    op.drop_column("citizen_requests", "similarity_score")
    op.drop_column("citizen_requests", "duplicate_probability")
    op.drop_column("citizen_requests", "transcription_text")
    op.drop_column("demand_hotspots", "geometry")
    op.drop_column("request_clusters", "geometry")
    op.drop_column("government_projects", "geometry")
    op.drop_column("locations", "point")
    op.drop_column("administrative_regions", "boundary")
    op.drop_table("request_embeddings")
    op.drop_table("request_translations")
    op.drop_table("investment_plans")
    op.drop_table("demographic_indicators")
    op.drop_table("geocoding_cache")
    op.drop_table("media_uploads")
    op.drop_table("user_roles")
    op.drop_table("roles")
    op.drop_table("users")
