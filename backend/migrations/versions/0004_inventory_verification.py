"""Add physical inventory sessions and verification records.

Revision ID: 0004_inventory_verification
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_inventory_verification"
down_revision = "0003_merge_asset_intelligence_io"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inventory_sessions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="open"),
        sa.Column("created_by", sa.String(length=320), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_inventory_sessions_status", "inventory_sessions", ["status"])
    op.create_index("ix_inventory_sessions_status_created", "inventory_sessions", ["status", "created_at"])

    op.create_table(
        "inventory_verifications",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("session_id", sa.String(length=36), sa.ForeignKey("inventory_sessions.id"), nullable=False),
        sa.Column("asset_id", sa.String(length=36), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("asset_code", sa.String(length=100), nullable=False),
        sa.Column("expected_location", sa.String(length=160), nullable=True),
        sa.Column("observed_location", sa.String(length=160), nullable=True),
        sa.Column("condition", sa.String(length=32), nullable=False, server_default="not_assessed"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("verified_by", sa.String(length=320), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.UniqueConstraint("session_id", "asset_id", name="uq_inventory_session_asset"),
    )
    op.create_index("ix_inventory_verifications_session_id", "inventory_verifications", ["session_id"])
    op.create_index("ix_inventory_verifications_asset_id", "inventory_verifications", ["asset_id"])
    op.create_index("ix_inventory_verifications_session", "inventory_verifications", ["session_id"])


def downgrade() -> None:
    op.drop_table("inventory_verifications")
    op.drop_table("inventory_sessions")
