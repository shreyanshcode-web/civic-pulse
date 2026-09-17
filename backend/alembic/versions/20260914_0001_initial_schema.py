"""Create the CivicPulse core schema.

Revision ID: 20260914_0001
Revises:
Create Date: 2026-09-14 00:00:00

"""

from __future__ import annotations

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = "20260914_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Create the portable initial schema for SQLite and PostgreSQL."""

    op.create_table(
        "administrative_regions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("level", sa.String(length=40), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("external_code", sa.String(length=100), nullable=True),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("boundary_geojson", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            ["administrative_regions.id"],
            name=op.f("fk_administrative_regions_parent_id_administrative_regions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_administrative_regions")),
        sa.UniqueConstraint("country_code", "level", "external_code", name="uq_region_external_code"),
    )
    op.create_index(op.f("ix_administrative_regions_country_code"), "administrative_regions", ["country_code"], unique=False)
    op.create_index(op.f("ix_administrative_regions_level"), "administrative_regions", ["level"], unique=False)
    op.create_index(op.f("ix_administrative_regions_name"), "administrative_regions", ["name"], unique=False)
    op.create_index("ix_regions_parent_level", "administrative_regions", ["parent_id", "level"], unique=False)

    op.create_table(
        "datasets",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=180), nullable=False),
        sa.Column("source_url", sa.String(length=1000), nullable=True),
        sa.Column("owner", sa.String(length=180), nullable=True),
        sa.Column("license", sa.String(length=180), nullable=True),
        sa.Column("data_mode", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_datasets")),
        sa.UniqueConstraint("name", name="uq_dataset_name"),
    )

    op.create_table(
        "locations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("country_code", sa.String(length=2), nullable=False),
        sa.Column("state", sa.String(length=120), nullable=True),
        sa.Column("district", sa.String(length=120), nullable=True),
        sa.Column("village", sa.String(length=120), nullable=True),
        sa.Column("formatted_label", sa.String(length=500), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("resolution_method", sa.String(length=50), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_locations")),
    )
    op.create_index("ix_locations_country_district", "locations", ["country_code", "district"], unique=False)

    op.create_table(
        "dataset_versions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("dataset_id", sa.Uuid(), nullable=False),
        sa.Column("version", sa.String(length=100), nullable=False),
        sa.Column("checksum", sa.String(length=128), nullable=True),
        sa.Column("coverage_level", sa.String(length=80), nullable=False),
        sa.Column("country_code", sa.String(length=3), nullable=True),
        sa.Column("update_frequency", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("valid_from", sa.DateTime(timezone=True), nullable=True),
        sa.Column("valid_to", sa.DateTime(timezone=True), nullable=True),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(
            ["dataset_id"], ["datasets.id"], name=op.f("fk_dataset_versions_dataset_id_datasets")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dataset_versions")),
        sa.UniqueConstraint("dataset_id", "version", name="uq_dataset_version"),
    )
    op.create_index(op.f("ix_dataset_versions_dataset_id"), "dataset_versions", ["dataset_id"], unique=False)
    op.create_index(op.f("ix_dataset_versions_status"), "dataset_versions", ["status"], unique=False)

    op.create_table(
        "government_projects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("region_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("project_type", sa.String(length=40), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("budget", sa.Float(), nullable=True),
        sa.Column("overlap_probability", sa.Float(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("dataset_version", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(
            ["region_id"],
            ["administrative_regions.id"],
            name=op.f("fk_government_projects_region_id_administrative_regions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_government_projects")),
    )
    op.create_index(op.f("ix_government_projects_project_type"), "government_projects", ["project_type"], unique=False)
    op.create_index(op.f("ix_government_projects_region_id"), "government_projects", ["region_id"], unique=False)
    op.create_index(op.f("ix_government_projects_status"), "government_projects", ["status"], unique=False)
    op.create_index("ix_projects_region_type_status", "government_projects", ["region_id", "project_type", "status"], unique=False)

    op.create_table(
        "infrastructure_indicators",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("region_id", sa.Uuid(), nullable=False),
        sa.Column("infrastructure_type", sa.String(length=40), nullable=False),
        sa.Column("gap_score", sa.Float(), nullable=False),
        sa.Column("coverage_value", sa.Float(), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("period", sa.String(length=30), nullable=False),
        sa.Column("dataset_version", sa.String(length=100), nullable=False),
        sa.ForeignKeyConstraint(
            ["region_id"],
            ["administrative_regions.id"],
            name=op.f("fk_infrastructure_indicators_region_id_administrative_regions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_infrastructure_indicators")),
        sa.UniqueConstraint("region_id", "infrastructure_type", "period", name="uq_gap_indicator"),
    )
    op.create_index(op.f("ix_infrastructure_indicators_infrastructure_type"), "infrastructure_indicators", ["infrastructure_type"], unique=False)
    op.create_index(op.f("ix_infrastructure_indicators_region_id"), "infrastructure_indicators", ["region_id"], unique=False)

    op.create_table(
        "request_clusters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("region_id", sa.Uuid(), nullable=True),
        sa.Column("infrastructure_type", sa.String(length=40), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.ForeignKeyConstraint(
            ["region_id"],
            ["administrative_regions.id"],
            name=op.f("fk_request_clusters_region_id_administrative_regions"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_clusters")),
    )
    op.create_index(op.f("ix_request_clusters_infrastructure_type"), "request_clusters", ["infrastructure_type"], unique=False)
    op.create_index(op.f("ix_request_clusters_region_id"), "request_clusters", ["region_id"], unique=False)
    op.create_index("ix_clusters_region_type_window", "request_clusters", ["region_id", "infrastructure_type", "window_start"], unique=False)

    op.create_table(
        "citizen_requests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("source", sa.String(length=40), nullable=False),
        sa.Column("source_reference", sa.String(length=255), nullable=True),
        sa.Column("original_text", sa.Text(), nullable=True),
        sa.Column("original_language", sa.String(length=12), nullable=True),
        sa.Column("translated_text", sa.Text(), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("privacy_level", sa.String(length=32), nullable=False),
        sa.Column("metadata", sa.JSON(), nullable=False),
        sa.Column("location_id", sa.Uuid(), nullable=True),
        sa.Column("duplicate_of_id", sa.Uuid(), nullable=True),
        sa.Column("cluster_id", sa.Uuid(), nullable=True),
        sa.Column("review_reason", sa.String(length=500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("processed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["cluster_id"], ["request_clusters.id"], name=op.f("fk_citizen_requests_cluster_id_request_clusters")
        ),
        sa.ForeignKeyConstraint(
            ["duplicate_of_id"], ["citizen_requests.id"], name=op.f("fk_citizen_requests_duplicate_of_id_citizen_requests")
        ),
        sa.ForeignKeyConstraint(
            ["location_id"], ["locations.id"], name=op.f("fk_citizen_requests_location_id_locations")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_citizen_requests")),
    )
    op.create_index(op.f("ix_citizen_requests_original_language"), "citizen_requests", ["original_language"], unique=False)
    op.create_index(op.f("ix_citizen_requests_source"), "citizen_requests", ["source"], unique=False)
    op.create_index(op.f("ix_citizen_requests_status"), "citizen_requests", ["status"], unique=False)
    op.create_index("ix_requests_content_hash", "citizen_requests", ["content_hash"], unique=False)
    op.create_index("ix_requests_source_reference", "citizen_requests", ["source", "source_reference"], unique=False)
    op.create_index("ix_requests_status_created", "citizen_requests", ["status", "created_at"], unique=False)

    op.create_table(
        "demand_hotspots",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("region_id", sa.Uuid(), nullable=True),
        sa.Column("cluster_id", sa.Uuid(), nullable=True),
        sa.Column("infrastructure_type", sa.String(length=40), nullable=False),
        sa.Column("priority_level", sa.String(length=32), nullable=False),
        sa.Column("request_count", sa.Integer(), nullable=False),
        sa.Column("affected_population", sa.Integer(), nullable=False),
        sa.Column("demand_intensity", sa.Float(), nullable=False),
        sa.Column("priority_score", sa.Float(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(
            ["cluster_id"], ["request_clusters.id"], name=op.f("fk_demand_hotspots_cluster_id_request_clusters")
        ),
        sa.ForeignKeyConstraint(
            ["region_id"], ["administrative_regions.id"], name=op.f("fk_demand_hotspots_region_id_administrative_regions")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_demand_hotspots")),
    )
    op.create_index(op.f("ix_demand_hotspots_infrastructure_type"), "demand_hotspots", ["infrastructure_type"], unique=False)
    op.create_index(op.f("ix_demand_hotspots_priority_score"), "demand_hotspots", ["priority_score"], unique=False)
    op.create_index(op.f("ix_demand_hotspots_region_id"), "demand_hotspots", ["region_id"], unique=False)
    op.create_index("ix_hotspots_priority_region", "demand_hotspots", ["priority_score", "region_id"], unique=False)

    op.create_table(
        "priority_scores",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("hotspot_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("components_json", sa.JSON(), nullable=False),
        sa.Column("weights_json", sa.JSON(), nullable=False),
        sa.Column("penalties_json", sa.JSON(), nullable=False),
        sa.Column("methodology_version", sa.String(length=40), nullable=False),
        sa.Column("dataset_snapshot", sa.JSON(), nullable=False),
        sa.Column("calculated_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(
            ["hotspot_id"], ["demand_hotspots.id"], name=op.f("fk_priority_scores_hotspot_id_demand_hotspots")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_priority_scores")),
    )
    op.create_index(op.f("ix_priority_scores_hotspot_id"), "priority_scores", ["hotspot_id"], unique=False)
    op.create_index(op.f("ix_priority_scores_score"), "priority_scores", ["score"], unique=False)
    op.create_index("ix_priority_scores_hotspot_calculated", "priority_scores", ["hotspot_id", "calculated_at"], unique=False)

    op.create_table(
        "recommendations",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("priority_score_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("action_code", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("estimated_cost", sa.Float(), nullable=True),
        sa.Column("estimated_beneficiaries", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(
            ["priority_score_id"], ["priority_scores.id"], name=op.f("fk_recommendations_priority_score_id_priority_scores")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendations")),
    )
    op.create_index("ix_recommendations_priority_score_id", "recommendations", ["priority_score_id"], unique=True)
    op.create_index("ix_recommendations_status_score", "recommendations", ["status", "priority_score_id"], unique=False)

    op.create_table(
        "recommendation_evidence",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("recommendation_id", sa.Uuid(), nullable=False),
        sa.Column("evidence_type", sa.String(length=80), nullable=False),
        sa.Column("metric_name", sa.String(length=120), nullable=False),
        sa.Column("value_json", sa.Text(), nullable=False),
        sa.Column("unit", sa.String(length=50), nullable=True),
        sa.Column("source_ref", sa.String(length=300), nullable=True),
        sa.ForeignKeyConstraint(
            ["recommendation_id"], ["recommendations.id"], name=op.f("fk_recommendation_evidence_recommendation_id_recommendations")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_recommendation_evidence")),
    )
    op.create_index(op.f("ix_recommendation_evidence_recommendation_id"), "recommendation_evidence", ["recommendation_id"], unique=False)
    op.create_index("ix_recommendation_evidence_type", "recommendation_evidence", ["recommendation_id", "evidence_type"], unique=False)

    op.create_table(
        "request_classifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("intent", sa.String(length=80), nullable=False),
        sa.Column("infrastructure_type", sa.String(length=40), nullable=False),
        sa.Column("problem_type", sa.String(length=80), nullable=False),
        sa.Column("severity", sa.Float(), nullable=False),
        sa.Column("urgency", sa.Float(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("affected_services", sa.JSON(), nullable=False),
        sa.Column("model_version", sa.String(length=100), nullable=False),
        sa.Column("review_status", sa.String(length=40), nullable=False),
        sa.Column("raw_output", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(
            ["request_id"], ["citizen_requests.id"], name=op.f("fk_request_classifications_request_id_citizen_requests")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_classifications")),
    )
    op.create_index("ix_request_classifications_request_id", "request_classifications", ["request_id"], unique=True)
    op.create_index(op.f("ix_request_classifications_infrastructure_type"), "request_classifications", ["infrastructure_type"], unique=False)
    op.create_index("ix_classification_type_review", "request_classifications", ["infrastructure_type", "review_status"], unique=False)

    op.create_table(
        "request_media",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("object_key", sa.String(length=512), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("sha256", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.ForeignKeyConstraint(
            ["request_id"], ["citizen_requests.id"], name=op.f("fk_request_media_request_id_citizen_requests")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_media")),
        sa.UniqueConstraint("request_id", "sha256", name="uq_request_media_hash"),
    )
    op.create_index(op.f("ix_request_media_request_id"), "request_media", ["request_id"], unique=False)

    op.create_table(
        "request_processing_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("request_id", sa.Uuid(), nullable=False),
        sa.Column("step", sa.String(length=80), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("retry_count", sa.Integer(), nullable=False),
        sa.Column("error_code", sa.String(length=120), nullable=True),
        sa.Column("error_detail", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["request_id"], ["citizen_requests.id"], name=op.f("fk_request_processing_jobs_request_id_citizen_requests")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_request_processing_jobs")),
        sa.UniqueConstraint("idempotency_key", name="uq_processing_idempotency"),
    )
    op.create_index(op.f("ix_request_processing_jobs_request_id"), "request_processing_jobs", ["request_id"], unique=False)
    op.create_index(op.f("ix_request_processing_jobs_status"), "request_processing_jobs", ["status"], unique=False)
    op.create_index("ix_jobs_status_created", "request_processing_jobs", ["status", "created_at"], unique=False)

    op.create_table(
        "audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=100), nullable=False),
        sa.Column("resource_type", sa.String(length=100), nullable=False),
        sa.Column("resource_id", sa.String(length=64), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("before_hash", sa.String(length=64), nullable=True),
        sa.Column("after_hash", sa.String(length=64), nullable=True),
        sa.Column("occurred_at", sa.DateTime(timezone=True), server_default=sa.text("CURRENT_TIMESTAMP"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_audit_logs")),
    )
    op.create_index(op.f("ix_audit_logs_action"), "audit_logs", ["action"], unique=False)
    op.create_index(op.f("ix_audit_logs_actor_id"), "audit_logs", ["actor_id"], unique=False)
    op.create_index(op.f("ix_audit_logs_resource_type"), "audit_logs", ["resource_type"], unique=False)
    op.create_index("ix_audit_resource_time", "audit_logs", ["resource_type", "resource_id", "occurred_at"], unique=False)


def downgrade() -> None:
    """Drop the CivicPulse core schema in dependency-safe order."""

    op.drop_table("audit_logs")
    op.drop_table("request_processing_jobs")
    op.drop_table("request_media")
    op.drop_table("request_classifications")
    op.drop_table("recommendation_evidence")
    op.drop_table("recommendations")
    op.drop_table("priority_scores")
    op.drop_table("demand_hotspots")
    op.drop_table("citizen_requests")
    op.drop_table("request_clusters")
    op.drop_table("infrastructure_indicators")
    op.drop_table("government_projects")
    op.drop_table("dataset_versions")
    op.drop_table("locations")
    op.drop_table("datasets")
    op.drop_table("administrative_regions")
