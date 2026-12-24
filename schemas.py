from datetime import date, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class AssetCreate(BaseModel):
    asset_code: str | None = None
    name: str = Field(min_length=1, max_length=240)
    category: str = Field(min_length=1, max_length=80)
    sub_category: str | None = None
    make: str | None = None
    model: str | None = None
    serial_number: str | None = None
    desktop_name: str | None = None
    operating_system: str | None = None
    encryption: str | None = None
    specification: str | None = None
    status: str = "stock"
    purchase_date: date | None = None
    warranty_expiry: date | None = None
    purchase_cost: Decimal | None = None
    vendor_name: str | None = None
    location: str | None = None
    department: str | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def validate_required_major_asset_serial(self):
        category = self.category.strip().lower()
        if category in ("laptop", "desktop", "phone") and not (self.serial_number or "").strip():
            raise ValueError(f"A manufacturer serial number is required for {self.category}.")
        return self


class AssetUpdate(BaseModel):
    name: str | None = None
    sub_category: str | None = None
    make: str | None = None
    model: str | None = None
    serial_number: str | None = None
    desktop_name: str | None = None
    operating_system: str | None = None
    encryption: str | None = None
    specification: str | None = None
    status: str | None = None
    purchase_date: date | None = None
    warranty_expiry: date | None = None
    purchase_cost: Decimal | None = None
    vendor_name: str | None = None
    location: str | None = None
    department: str | None = None
    notes: str | None = None


class AssetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_code: str
    name: str
    category: str
    sub_category: str | None
    make: str | None
    model: str | None
    serial_number: str | None
    desktop_name: str | None
    operating_system: str | None
    encryption: str | None
    specification: str | None
    status: str
    purchase_date: date | None
    warranty_expiry: date | None
    purchase_cost: Decimal | None
    vendor_name: str | None
    location: str | None
    department: str | None
    assigned_employee_name: str | None
    assigned_employee_id: str | None
    assigned_employee_email: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime


class IODeviceCreate(BaseModel):
    device_category: Literal["keyboard", "mouse", "pendrive", "harddisk"]
    model: str = Field(min_length=1, max_length=160)
    connection_type: Literal["Wired", "Wireless"] | None = None
    storage_capacity: str | None = Field(default=None, max_length=80)
    make: str | None = Field(default=None, max_length=120)
    location: str | None = None
    department: str | None = None
    notes: str | None = None

    @model_validator(mode="after")
    def validate_device_fields(self):
        if self.device_category in ("keyboard", "mouse"):
            if self.connection_type not in ("Wired", "Wireless"):
                raise ValueError("Keyboard and Mouse require Type: Wired or Wireless.")
            if self.make is not None or self.storage_capacity is not None:
                raise ValueError("Keyboard and Mouse only accept Model and Type as device-specific fields.")
        else:
            if not self.make or not self.make.strip():
                raise ValueError("Pendrive and Harddisk require Make.")
            if not self.storage_capacity or not self.storage_capacity.strip():
                raise ValueError("Pendrive and Harddisk require Storage capacity.")
            if self.connection_type is not None:
                raise ValueError("Pendrive and Harddisk do not use a Wired/Wireless Type field.")
        return self


class IODeviceUpdate(BaseModel):
    model: str | None = Field(default=None, min_length=1, max_length=160)
    connection_type: Literal["Wired", "Wireless"] | None = None
    storage_capacity: str | None = Field(default=None, max_length=80)
    make: str | None = Field(default=None, max_length=120)
    location: str | None = None
    department: str | None = None
    notes: str | None = None


class IODeviceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_code: str
    device_category: str
    make: str | None
    model: str
    connection_type: str | None
    storage_capacity: str | None
    status: str
    location: str | None
    department: str | None
    created_at: datetime
    updated_at: datetime


class IODeviceAssignmentCreate(BaseModel):
    employee_name: str = Field(min_length=1, max_length=200)
    employee_id: str | None = None
    employee_email: str | None = None
    department: str | None = None
    major_asset_code: str | None = None
    notes: str | None = None


class AssignmentCreate(BaseModel):
    employee_name: str = Field(min_length=1, max_length=200)
    employee_id: str | None = None
    employee_email: str | None = None
    department: str | None = None
    notes: str | None = None


class ExcelImportCommit(BaseModel):
    expected_workbook_sha256: str = Field(min_length=64, max_length=64)
    expected_asset_rows: int = Field(ge=0)


class AssetMovementCreate(BaseModel):
    to_location: str = Field(min_length=1, max_length=160)
    reason: str | None = None


class AssetMovementRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_id: str
    from_location: str | None
    to_location: str
    moved_at: datetime
    moved_by: str
    reason: str | None


class RepairCreate(BaseModel):
    issue_description: str = Field(min_length=1)
    vendor_name: str | None = None
    estimated_cost: Decimal | None = None
    notes: str | None = None


class RepairUpdate(BaseModel):
    status: Literal["open", "in_progress", "completed", "cancelled"] | None = None
    actual_cost: Decimal | None = None
    notes: str | None = None


class RepairRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    asset_id: str
    issue_description: str
    vendor_name: str | None
    estimated_cost: Decimal | None
    actual_cost: Decimal | None
    status: str
    opened_at: datetime
    closed_at: datetime | None
    created_by: str
    notes: str | None
