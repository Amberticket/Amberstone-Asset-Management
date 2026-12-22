"""Create permanent per-category Asset ID counters.

Revision ID: 0001_asset_id_sequences
"""
from alembic import op
import sqlalchemy as sa

revision = "0001_asset_id_sequences"
down_revision = "0000_core_asset_tables"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "asset_id_sequences",
        sa.Column("prefix", sa.String(length=12), primary_key=True),
        sa.Column("last_value", sa.Integer(), nullable=False, server_default="0"),
    )
    counters = sa.table(
        "asset_id_sequences",
        sa.column("prefix", sa.String(length=12)),
        sa.column("last_value", sa.Integer()),
    )
    op.bulk_insert(
        counters,
        [
            {"prefix": "LAP", "last_value": 0},
            {"prefix": "DESK", "last_value": 0},
            {"prefix": "TAB", "last_value": 0},
            {"prefix": "PRN", "last_value": 0},
            {"prefix": "PHN", "last_value": 0},
            {"prefix": "KBD", "last_value": 0},
            {"prefix": "MOU", "last_value": 0},
            {"prefix": "PEN", "last_value": 0},
            {"prefix": "HDD", "last_value": 0},
        ],
    )


def downgrade() -> None:
    op.drop_table("asset_id_sequences")
