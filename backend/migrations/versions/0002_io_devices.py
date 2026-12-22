"""Create individually managed I/O devices and assignment history.

Revision ID: 0002_io_devices
"""
from alembic import op
import sqlalchemy as sa

revision = "0002_io_devices"
down_revision = "0001_asset_id_sequences"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "io_devices",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("asset_code", sa.String(length=100), nullable=False, unique=True),
        sa.Column("device_category", sa.String(length=32), nullable=False),
        sa.Column("make", sa.String(length=120), nullable=True),
        sa.Column("model", sa.String(length=160), nullable=False),
        sa.Column("connection_type", sa.String(length=20), nullable=True),
        sa.Column("storage_capacity", sa.String(length=80), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="stock"),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("department", sa.String(length=160), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.CheckConstraint(
            "(device_category IN ('keyboard','mouse') AND connection_type IN ('Wired','Wireless') AND make IS NULL AND storage_capacity IS NULL) "
            "OR (device_category IN ('pendrive','harddisk') AND make IS NOT NULL AND storage_capacity IS NOT NULL AND connection_type IS NULL)",
            name="ck_io_device_category_fields",
        ),
    )
    op.create_index("ix_io_devices_asset_code", "io_devices", ["asset_code"], unique=True)
    op.create_index("ix_io_devices_device_category", "io_devices", ["device_category"])
    op.create_index("ix_io_devices_status", "io_devices", ["status"])
    op.create_index("ix_io_devices_category_status", "io_devices", ["device_category", "status"])

    op.create_table(
        "io_device_assignments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("io_device_id", sa.String(length=36), sa.ForeignKey("io_devices.id"), nullable=False),
        sa.Column("major_asset_id", sa.String(length=36), sa.ForeignKey("assets.id"), nullable=True),
        sa.Column("employee_name", sa.String(length=200), nullable=False),
        sa.Column("employee_id", sa.String(length=160), nullable=True),
        sa.Column("employee_email", sa.String(length=320), nullable=True),
        sa.Column("department", sa.String(length=160), nullable=True),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("returned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column("assigned_by", sa.String(length=320), nullable=False),
        sa.Column("returned_by", sa.String(length=320), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_io_device_assignments_io_device_id", "io_device_assignments", ["io_device_id"])
    op.create_index("ix_io_device_assignments_major_asset_id", "io_device_assignments", ["major_asset_id"])
    op.create_index("ix_io_device_assignments_employee_email", "io_device_assignments", ["employee_email"])
    op.create_index("ix_io_assignments_device_status", "io_device_assignments", ["io_device_id", "status"])
    op.create_index("ix_io_assignments_major_asset", "io_device_assignments", ["major_asset_id"])


def downgrade() -> None:
    op.drop_table("io_device_assignments")
    op.drop_table("io_devices")
