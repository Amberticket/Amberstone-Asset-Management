from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        Index("ix_assets_category_status", "category", "status"),
        Index("ix_assets_assigned_email", "assigned_employee_email"),
        Index("ix_assets_location_department", "location", "department"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_code: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(240))
    category: Mapped[str] = mapped_column(String(80), index=True)
    sub_category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    make: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model: Mapped[str | None] = mapped_column(String(160), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(String(160), nullable=True, index=True)
    desktop_name: Mapped[str | None] = mapped_column(String(160), nullable=True)
    operating_system: Mapped[str | None] = mapped_column(String(160), nullable=True)
    encryption: Mapped[str | None] = mapped_column(String(80), nullable=True)
    specification: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="stock", index=True)
    purchase_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    warranty_expiry: Mapped[date | None] = mapped_column(Date, nullable=True)
    purchase_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    vendor_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    department: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assigned_employee_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    assigned_employee_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assigned_employee_email: Mapped[str | None] = mapped_column(String(320), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    source_key: Mapped[str | None] = mapped_column(String(240), nullable=True, index=True)
    source_fingerprint: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_raw_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    assignments: Mapped[list["Assignment"]] = relationship(back_populates="asset", order_by="Assignment.assigned_at.desc()")
    movements: Mapped[list["AssetMovement"]] = relationship(back_populates="asset", order_by="AssetMovement.moved_at.desc()")
    repairs: Mapped[list["Repair"]] = relationship(back_populates="asset", order_by="Repair.opened_at.desc()")


class Assignment(Base):
    __tablename__ = "assignments"
    __table_args__ = (Index("ix_assignments_asset_status", "asset_id", "status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    employee_name: Mapped[str] = mapped_column(String(200))
    employee_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    employee_email: Mapped[str | None] = mapped_column(String(320), nullable=True, index=True)
    department: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    assigned_by: Mapped[str] = mapped_column(String(320))
    returned_by: Mapped[str | None] = mapped_column(String(320), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    asset: Mapped[Asset] = relationship(back_populates="assignments")


class AssetMovement(Base):
    __tablename__ = "asset_movements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    from_location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    to_location: Mapped[str] = mapped_column(String(160))
    moved_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    moved_by: Mapped[str] = mapped_column(String(320))
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    asset: Mapped[Asset] = relationship(back_populates="movements")


class Repair(Base):
    __tablename__ = "repairs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    issue_description: Mapped[str] = mapped_column(Text)
    vendor_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    estimated_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    actual_cost: Mapped[Decimal | None] = mapped_column(Numeric(14, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="open", index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[str] = mapped_column(String(320))
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    asset: Mapped[Asset] = relationship(back_populates="repairs")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_entity_created", "entity_type", "entity_id", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    actor_email: Mapped[str] = mapped_column(String(320), index=True)
    action: Mapped[str] = mapped_column(String(80), index=True)
    entity_type: Mapped[str] = mapped_column(String(80))
    entity_id: Mapped[str] = mapped_column(String(36), index=True)
    before_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    after_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    request_id: Mapped[str | None] = mapped_column(String(100), nullable=True)


class AssetIdSequence(Base):
    __tablename__ = "asset_id_sequences"

    prefix: Mapped[str] = mapped_column(String(12), primary_key=True)
    last_value: Mapped[int] = mapped_column(default=0)


class IODevice(Base):
    __tablename__ = "io_devices"
    __table_args__ = (
        Index("ix_io_devices_category_status", "device_category", "status"),
        CheckConstraint(
            "(device_category IN ('keyboard','mouse') AND connection_type IN ('Wired','Wireless') AND make IS NULL AND storage_capacity IS NULL) "
            "OR (device_category IN ('pendrive','harddisk') AND make IS NOT NULL AND storage_capacity IS NOT NULL AND connection_type IS NULL)",
            name="ck_io_device_category_fields",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_code: Mapped[str] = mapped_column(String(100), unique=True, index=True)
    device_category: Mapped[str] = mapped_column(String(32), index=True)
    make: Mapped[str | None] = mapped_column(String(120), nullable=True)
    model: Mapped[str] = mapped_column(String(160))
    connection_type: Mapped[str | None] = mapped_column(String(20), nullable=True)
    storage_capacity: Mapped[str | None] = mapped_column(String(80), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="stock", index=True)
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    department: Mapped[str | None] = mapped_column(String(160), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now)

    assignments: Mapped[list["IODeviceAssignment"]] = relationship(
        back_populates="io_device",
        order_by="IODeviceAssignment.assigned_at.desc()",
    )


class IODeviceAssignment(Base):
    __tablename__ = "io_device_assignments"
    __table_args__ = (
        Index("ix_io_assignments_device_status", "io_device_id", "status"),
        Index("ix_io_assignments_major_asset", "major_asset_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    io_device_id: Mapped[str] = mapped_column(ForeignKey("io_devices.id"), index=True)
    major_asset_id: Mapped[str | None] = mapped_column(ForeignKey("assets.id"), nullable=True, index=True)
    employee_name: Mapped[str] = mapped_column(String(200))
    employee_id: Mapped[str | None] = mapped_column(String(160), nullable=True)
    employee_email: Mapped[str | None] = mapped_column(String(320), nullable=True, index=True)
    department: Mapped[str | None] = mapped_column(String(160), nullable=True)
    assigned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    returned_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", index=True)
    assigned_by: Mapped[str] = mapped_column(String(320))
    returned_by: Mapped[str | None] = mapped_column(String(320), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    io_device: Mapped[IODevice] = relationship(back_populates="assignments")
    major_asset: Mapped[Asset | None] = relationship()


class InventorySession(Base):
    __tablename__ = "inventory_sessions"
    __table_args__ = (Index("ix_inventory_sessions_status_created", "status", "created_at"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="open", index=True)
    created_by: Mapped[str] = mapped_column(String(320))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class InventoryVerification(Base):
    __tablename__ = "inventory_verifications"
    __table_args__ = (
        UniqueConstraint("session_id", "asset_id", name="uq_inventory_session_asset"),
        Index("ix_inventory_verifications_session", "session_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    session_id: Mapped[str] = mapped_column(ForeignKey("inventory_sessions.id"), index=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    asset_code: Mapped[str] = mapped_column(String(100))
    expected_location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    observed_location: Mapped[str | None] = mapped_column(String(160), nullable=True)
    condition: Mapped[str] = mapped_column(String(32), default="not_assessed")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    verified_by: Mapped[str] = mapped_column(String(320))
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)


class AssetResearchEvidence(Base):
    __tablename__ = "asset_research_evidence"
    __table_args__ = (
        Index("ix_asset_research_asset_status", "asset_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    make: Mapped[str] = mapped_column(String(120))
    model: Mapped[str] = mapped_column(String(160))
    source_title: Mapped[str] = mapped_column(String(300))
    source_url: Mapped[str] = mapped_column(String(1200))
    source_domain: Mapped[str] = mapped_column(String(255))
    evidence_summary: Mapped[str] = mapped_column(Text)
    specifications_json: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    submitted_by: Mapped[str] = mapped_column(String(320))
    reviewed_by: Mapped[str | None] = mapped_column(String(320), nullable=True)
    review_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

class Asset3DModel(Base):
    __tablename__ = "asset_3d_models"
    __table_args__ = (
        Index("ix_asset_3d_asset_status", "asset_id", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    asset_id: Mapped[str] = mapped_column(ForeignKey("assets.id"), index=True)
    make: Mapped[str] = mapped_column(String(120))
    model: Mapped[str] = mapped_column(String(160))
    file_url: Mapped[str] = mapped_column(String(1600))
    file_format: Mapped[str] = mapped_column(String(12))
    source_url: Mapped[str] = mapped_column(String(1200))
    status: Mapped[str] = mapped_column(String(20), default="pending", index=True)
    submitted_by: Mapped[str] = mapped_column(String(320))
    reviewed_by: Mapped[str | None] = mapped_column(String(320), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
