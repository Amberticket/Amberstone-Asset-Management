"""Merge the independent asset-intelligence and I/O-device migration branches.

Revision ID: 0003_merge_asset_intelligence_io
"""
revision = "0003_merge_asset_intelligence_io"
down_revision = ("0001_asset_intelligence", "0002_io_devices")
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Both parent branches are already applied independently.
    pass


def downgrade() -> None:
    # A merge revision has no schema changes to reverse.
    pass
