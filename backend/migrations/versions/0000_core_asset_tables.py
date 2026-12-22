"""Create core asset lifecycle tables.

Revision ID: 0000_core_asset_tables
"""
from alembic import op
import sqlalchemy as sa

revision = "0000_core_asset_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "assets",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("asset_code", sa.String(length=100), nullable=False),
        sa.Column("name", sa.String(length=240), nullable=False),
        sa.Column("category", sa.String(length=80), nullable=False),
        sa.Column("sub_category", sa.String(length=100), nullable=True),
        sa.Column("make", sa.String(length=120), nullable=True),
        sa.Column("model", sa.String(length=160), nullable=True),
        sa.Column("serial_number", sa.String(length=160), nullable=True),
        sa.Column("desktop_name", sa.String(length=160), nullable=True),
        sa.Column("operating_system", sa.String(length=160), nullable=True),
        sa.Column("encryption", sa.String(length=80), nullable=True),
        sa.Column("specification", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=40), nullable=False, server_default="stock"),
        sa.Column("purchase_date", sa.Date(), nullable=True),
        sa.Column("warranty_expiry", sa.Date(), nullable=True),
        sa.Column("purchase_cost", sa.Numeric(14, 2), nullable=True),
        sa.Column("vendor_name", sa.String(length=200), nullable=True),
        sa.Column("location", sa.String(length=160), nullable=True),
        sa.Column("department", sa.String(length=160), nullable=True),
        sa.Column("assigned_employee_name", sa.String(length=200), nullable=True),
        sa.Column("assigned_employee_id", sa.String(length=160), nullable=True),
        sa.Column("assigned_employee_email", sa.String(length=320), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("source_key", sa.String(length=240), nullable=True),
        sa.Column("source_fingerprint", sa.String(length=128), nullable=True),
        sa.Column("source_raw_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
    )
    op.create_index("ix_assets_asset_code", "assets", ["asset_code"], unique=True)
    op.create_index("ix_assets_category", "assets", ["category"])
    op.create_index("ix_assets_serial_number", "assets", ["serial_number"])
    op.create_index("ix_assets_status", "assets", ["status"])
    op.create_index("ix_assets_assigned_employee_email", "assets", ["assigned_employee_email"])
    op.create_index("ix_assets_source_key", "assets", ["source_key"])
    op.create_index("ix_assets_category_status", "assets", ["category", "status"])
    op.create_index("ix_assets_assigned_email", "assets", ["assigned_employee_email"])
    op.create_index("ix_assets_location_department", "assets", ["location", "department"])

    op.create_table(
        "assignments",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("asset_id", sa.String(length=36), sa.ForeignKey("assets.id"), nullable=False),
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
    op.create_index("ix_assignments_asset_id", "assignments", ["asset_id"])
    op.create_index("ix_assignments_employee_email", "assignments", ["employee_email"])
    op.create_index("ix_assignments_status", "assignments", ["status"])
    op.create_index("ix_assignments_asset_status", "assignments", ["asset_id", "status"])

    op.create_table(
        "asset_movements",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("asset_id", sa.String(length=36), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("from_location", sa.String(length=160), nullable=True),
        sa.Column("to_location", sa.String(length=160), nullable=False),
        sa.Column("moved_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("moved_by", sa.String(length=320), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
    )
    op.create_index("ix_asset_movements_asset_id", "asset_movements", ["asset_id"])

    op.create_table(
        "repairs",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("asset_id", sa.String(length=36), sa.ForeignKey("assets.id"), nullable=False),
        sa.Column("issue_description", sa.Text(), nullable=False),
        sa.Column("vendor_name", sa.String(length=200), nullable=True),
        sa.Column("estimated_cost", sa.Numeric(14, 2), nullable=True),
        sa.Column("actual_cost", sa.Numeric(14, 2), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="open"),
        sa.Column("opened_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by", sa.String(length=320), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_repairs_asset_id", "repairs", ["asset_id"])
    op.create_index("ix_repairs_status", "repairs", ["status"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("actor_email", sa.String(length=320), nullable=False),
        sa.Column("action", sa.String(length=80), nullable=False),
        sa.Column("entity_type", sa.String(length=80), nullable=False),
        sa.Column("entity_id", sa.String(length=36), nullable=False),
        sa.Column("before_json", sa.Text(), nullable=True),
        sa.Column("after_json", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.current_timestamp()),
        sa.Column("request_id", sa.String(length=100), nullable=True),
    )
    op.create_index("ix_audit_events_actor_email", "audit_events", ["actor_email"])
    op.create_index("ix_audit_events_action", "audit_events", ["action"])
    op.create_index("ix_audit_events_entity_id", "audit_events", ["entity_id"])
    op.create_index("ix_audit_entity_created", "audit_events", ["entity_type", "entity_id", "created_at"])


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("repairs")
    op.drop_table("asset_movements")
    op.drop_table("assignments")
    op.drop_table("assets")
