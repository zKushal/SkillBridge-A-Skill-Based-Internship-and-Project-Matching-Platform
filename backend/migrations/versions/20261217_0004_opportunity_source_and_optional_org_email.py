"""Add opportunity provenance fields and allow unavailable organization emails.

Revision ID: 0004
Revises: 0003
"""
import sqlalchemy as sa
from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.alter_column("organizations", "official_email", existing_type=sa.String(length=320), nullable=True)
    op.add_column("opportunities", sa.Column("source_url", sa.String(length=2000), nullable=True))
    op.add_column("opportunities", sa.Column("source_published_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("opportunities", "source_published_at")
    op.drop_column("opportunities", "source_url")
    op.alter_column("organizations", "official_email", existing_type=sa.String(length=320), nullable=False)
