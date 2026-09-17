"""Add password-backed citizen accounts and report ownership.

Revision ID: 20260915_0003
Revises: 20260914_0002
Create Date: 2026-09-15 00:03:00
"""

from alembic import op
import sqlalchemy as sa

revision = "20260915_0003"
down_revision = "20260914_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("display_name", sa.String(length=160), nullable=True))
        batch.add_column(sa.Column("password_hash", sa.String(length=512), nullable=True))
        batch.add_column(sa.Column("preferred_language", sa.String(length=12), nullable=True))
    with op.batch_alter_table("citizen_requests") as batch:
        batch.add_column(sa.Column("reporter_subject", sa.String(length=255), nullable=True))
        batch.create_index("ix_citizen_requests_reporter_subject", ["reporter_subject"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("citizen_requests") as batch:
        batch.drop_index("ix_citizen_requests_reporter_subject")
        batch.drop_column("reporter_subject")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("preferred_language")
        batch.drop_column("password_hash")
        batch.drop_column("display_name")
