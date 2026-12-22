"""Add manufacturer evidence and approved 3D model metadata.

Revision ID: 0001_asset_intelligence
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_asset_intelligence"
down_revision = "0000_core_asset_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "asset_research_evidence",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("asset_id", sa.String(36), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("make", sa.String(120), nullable=False),
        sa.Column("model", sa.String(160), nullable=False),
        sa.Column("source_title", sa.String(300), nullable=False),
        sa.Column("source_url", sa.String(1200), nullable=False),
        sa.Column("source_domain", sa.String(255), nullable=False),
        sa.Column("evidence_summary", sa.Text(), nullable=False),
        sa.Column("specifications_json", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("submitted_by", sa.String(320), nullable=False),
        sa.Column("reviewed_by", sa.String(320), nullable=True),
        sa.Column("review_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_asset_research_evidence_asset_id", "asset_research_evidence", ["asset_id"])
    op.create_index("ix_asset_research_evidence_status", "asset_research_evidence", ["status"])
    op.create_index("ix_asset_research_asset_status", "asset_research_evidence", ["asset_id", "status"])

    op.create_table(
        "asset_3d_models",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("asset_id", sa.String(36), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("make", sa.String(120), nullable=False),
        sa.Column("model", sa.String(160), nullable=False),
        sa.Column("file_url", sa.String(1600), nullable=False),
        sa.Column("file_format", sa.String(12), nullable=False),
        sa.Column("source_url", sa.String(1200), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("submitted_by", sa.String(320), nullable=False),
        sa.Column("reviewed_by", sa.String(320), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_asset_3d_models_asset_id", "asset_3d_models", ["asset_id"])
    op.create_index("ix_asset_3d_models_status", "asset_3d_models", ["status"])
    op.create_index("ix_asset_3d_asset_status", "asset_3d_models", ["asset_id", "status"])


def downgrade() -> None:
    op.drop_table("asset_3d_models")
    op.drop_table("asset_research_evidence")
