from datetime import date, datetime
from decimal import Decimal
from pydantic import BaseModel, ConfigDict, Field


class AssetCreate(BaseModel):
    asset_code: str = Field(min_length=1, max_length=100)
    name: str = Field(min_length=1, max_length=240)
    category: str = Field(min_length=1, max_length=80)
    sub_category: str | None = None
    make: str | None = None
    model: str | None = None
    serial_number: str | None = None
    desktop_name: str | None = None
    specification: str | None = None
    status: str = "stock"
    purchase_date: date | None = None
    warranty_expiry: date | None = None
    purchase_cost: Decimal | None = None
    vendor_name: str | None = None
    location: str | None = None
    department: str | None = None
    notes: str | None = None


class AssetUpdate(BaseModel):
    name: str | None = None
    category: str | None = None
    sub_category: str | None = None
    make: str | None = None
    model: str | None = None
    serial_number: str | None = None
    desktop_name: str | None = None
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
