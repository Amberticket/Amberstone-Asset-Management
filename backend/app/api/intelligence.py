import json
from datetime import datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, HttpUrl
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..config import get_settings
from ..models import Asset, Asset3DModel, AssetResearchEvidence, AuditEvent
from ..security import READ_ROLES, require_roles

router = APIRouter(prefix="/api", tags=["Asset intelligence"])

# Exact manufacturer domains only; arbitrary third-party specification sites are not accepted.
MANUFACTURER_DOMAINS = {
    "dell": ("dell.com",),
    "hp": ("hp.com",),
    "hewlett packard": ("hp.com",),
    "lenovo": ("lenovo.com",),
    "apple": ("apple.com",),
    "acer": ("acer.com",),
    "asus": ("asus.com",),
    "microsoft": ("microsoft.com",),
    "samsung": ("samsung.com",),
    "brother": ("brother.com", "brother.in"),
    "canon": ("canon.com", "in.canon"),
    "epson": ("epson.com", "epson.co.in"),
    "xerox": ("xerox.com",),
    "logitech": ("logitech.com",),
    "gigabyte": ("gigabyte.com",),
}
SPEC_FIELDS = {
    "processor", "memory", "storage", "graphics", "display", "operating_system",
    "dimensions", "weight", "ports", "connectivity", "camera", "battery",
    "power_adapter", "warranty", "release_year",
}


def official_domain(make: str, url: str, model: str | None = None) -> str:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https" or not host:
        raise HTTPException(status_code=422, detail="Source links must use HTTPS.")
    normalized_make = make.strip().lower().replace("-", " ")
    allowed = next((domains for name, domains in MANUFACTURER_DOMAINS.items() if name in normalized_make), None)
    # Component-maker documentation is allowed only for the identified board model.
    if "dell" in normalized_make and model and "b560m ds3h ac" in model.lower() and host.endswith(".gigabyte.com"):
        allowed = ("gigabyte.com",)
    if not allowed or not any(host == domain or host.endswith("." + domain) for domain in allowed):
        raise HTTPException(status_code=422, detail=f"{host or 'This host'} is not an approved official domain for {make}.")
    return host


class EvidenceCreate(BaseModel):
    asset_id: str
    source_title: str = Field(min_length=3, max_length=300)
    source_url: HttpUrl
    evidence_summary: str = Field(min_length=10, max_length=8000)
    specifications: dict[str, str] = Field(default_factory=dict)


class EvidenceReview(BaseModel):
    decision: str = Field(pattern="^(approved|rejected)$")
    review_notes: str | None = Field(default=None, max_length=4000)


class Model3DCreate(BaseModel):
    asset_id: str
    file_url: HttpUrl
    source_url: HttpUrl


def evidence_read(row: AssetResearchEvidence) -> dict:
    return {
        "id": row.id, "asset_id": row.asset_id, "make": row.make, "model": row.model,
        "source_title": row.source_title, "source_url": row.source_url,
        "source_domain": row.source_domain, "evidence_summary": row.evidence_summary,
        "specifications": json.loads(row.specifications_json), "status": row.status,
        "submitted_by": row.submitted_by, "reviewed_by": row.reviewed_by,
        "review_notes": row.review_notes, "created_at": row.created_at,
        "reviewed_at": row.reviewed_at,
    }


@router.get("/admin/assets/{asset_id}/intelligence")
def list_asset_intelligence(
    asset_id: str,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    query = select(AssetResearchEvidence).where(AssetResearchEvidence.asset_id == asset_id)
    if user["role"] != "global_admin":
        query = query.where(AssetResearchEvidence.status == "approved")
    rows = db.scalars(query.order_by(AssetResearchEvidence.created_at.desc())).all()
    return {"asset_id": asset_id, "asset_code": asset.asset_code, "make": asset.make, "model": asset.model,
            "evidence": [evidence_read(row) for row in rows]}


@router.post("/admin/asset-intelligence/evidence", status_code=201)
def submit_asset_evidence(
    payload: EvidenceCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    asset = db.get(Asset, payload.asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    if not asset.make or not asset.model:
        raise HTTPException(status_code=409, detail="Asset must have a recorded make and model before research.")
    host = official_domain(asset.make, str(payload.source_url), asset.model)
    if any(key not in SPEC_FIELDS for key in payload.specifications):
        raise HTTPException(status_code=422, detail="Unsupported technical specification field.")
    specs = {key: value.strip() for key, value in payload.specifications.items() if value and value.strip()}
    row = AssetResearchEvidence(
        id=str(uuid4()), asset_id=asset.id, make=asset.make, model=asset.model,
        source_title=payload.source_title, source_url=str(payload.source_url), source_domain=host,
        evidence_summary=payload.evidence_summary, specifications_json=json.dumps(specs),
        status="pending", submitted_by=user["email"],
    )
    db.add(row)
    db.add(AuditEvent(id=str(uuid4()), actor_email=user["email"], action="asset_intelligence.evidence_submitted",
        entity_type="asset", entity_id=asset.id, after_json=json.dumps(evidence_read(row), default=str)))
    db.commit()
    db.refresh(row)
    return evidence_read(row)


@router.post("/admin/asset-intelligence/evidence/{evidence_id}/review")
def review_asset_evidence(
    evidence_id: str,
    payload: EvidenceReview,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    row = db.get(AssetResearchEvidence, evidence_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Research evidence not found.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail="This evidence has already been reviewed.")
    before = evidence_read(row)
    row.status = payload.decision
    row.reviewed_by = user["email"]
    row.review_notes = payload.review_notes
    row.reviewed_at = datetime.now(timezone.utc)
    db.add(AuditEvent(id=str(uuid4()), actor_email=user["email"],
        action=f"asset_intelligence.evidence_{payload.decision}", entity_type="asset", entity_id=row.asset_id,
        before_json=json.dumps(before, default=str), after_json=json.dumps(evidence_read(row), default=str)))
    db.commit()
    db.refresh(row)
    return evidence_read(row)


@router.get("/assets/{asset_id}/technical-profile")
def technical_profile(
    asset_id: str,
    db: Session = Depends(get_db),
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    approved = db.scalars(select(AssetResearchEvidence).where(
        AssetResearchEvidence.asset_id == asset_id,
        AssetResearchEvidence.status == "approved",
    ).order_by(AssetResearchEvidence.reviewed_at.desc())).all()
    specifications: dict[str, list[dict]] = {}
    for row in approved:
        for key, value in json.loads(row.specifications_json).items():
            specifications.setdefault(key, []).append({
                "value": value, "source_title": row.source_title, "source_url": row.source_url,
                "reviewed_by": row.reviewed_by, "reviewed_at": row.reviewed_at,
            })
    return {
        "asset_id": asset.id, "asset_code": asset.asset_code, "make": asset.make, "model": asset.model,
        "source_record": {"specification": asset.specification, "operating_system": asset.operating_system,
                          "encryption": asset.encryption, "serial_number": asset.serial_number},
        "verified_specifications": specifications,
        "evidence_count": len(approved),
        "note": "Manufacturer-derived values are separate from source-record values. Only Global Admin-approved evidence appears here.",
    }


@router.get("/admin/assets/{asset_id}/3d-models")
def list_asset_3d_models(
    asset_id: str,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
):
    asset = db.get(Asset, asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    query = select(Asset3DModel).where(Asset3DModel.asset_id == asset_id)
    if user["role"] != "global_admin":
        query = query.where(Asset3DModel.status == "approved")
    rows = db.scalars(query.order_by(Asset3DModel.created_at.desc())).all()
    return [{"id": row.id, "asset_id": row.asset_id, "make": row.make, "model": row.model,
             "file_url": row.file_url, "file_format": row.file_format, "source_url": row.source_url,
             "status": row.status, "reviewed_by": row.reviewed_by} for row in rows]


@router.post("/admin/asset-intelligence/3d-models", status_code=201)
def submit_3d_model(
    payload: Model3DCreate,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    asset = db.get(Asset, payload.asset_id)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    if not asset.make or not asset.model:
        raise HTTPException(status_code=409, detail="Asset make and model are required.")
    file_url = str(payload.file_url)
    path = urlparse(file_url).path.lower()
    if not (path.endswith(".glb") or path.endswith(".gltf")):
        raise HTTPException(status_code=422, detail="Only GLB or GLTF model files are accepted.")
    source_host = official_domain(asset.make, str(payload.source_url))
    file_host = (urlparse(file_url).hostname or "").lower().rstrip(".")
    approved_storage_host = get_settings().asset_model_storage_host.lower().strip().rstrip(".")
    try:
        official_domain(asset.make, file_url, asset.model)
        file_host_allowed = True
    except HTTPException:
        file_host_allowed = bool(approved_storage_host and (file_host == approved_storage_host or file_host.endswith("." + approved_storage_host)))
    if not file_host_allowed:
        raise HTTPException(status_code=422, detail="3D files must be hosted on the exact manufacturer's official domain or the configured approved asset-model storage host.")
    row = Asset3DModel(id=str(uuid4()), asset_id=asset.id, make=asset.make, model=asset.model,
        file_url=file_url, file_format="glb" if path.endswith(".glb") else "gltf",
        source_url=str(payload.source_url), status="pending", submitted_by=user["email"])
    db.add(row)
    db.add(AuditEvent(id=str(uuid4()), actor_email=user["email"], action="asset_3d_model.submitted",
        entity_type="asset", entity_id=asset.id, after_json=json.dumps({"file_url": file_url, "source_url": str(payload.source_url), "source_host": source_host})))
    db.commit()
    db.refresh(row)
    return {"id": row.id, "status": row.status, "file_format": row.file_format}


@router.post("/admin/asset-intelligence/3d-models/{model_id}/approve")
def approve_3d_model(
    model_id: str,
    db: Session = Depends(get_db),
    user: dict[str, str] = Depends(require_roles("global_admin")),
):
    row = db.get(Asset3DModel, model_id)
    if row is None:
        raise HTTPException(status_code=404, detail="3D model record not found.")
    asset = db.get(Asset, row.asset_id)
    if not asset or (asset.make or "").casefold() != row.make.casefold() or (asset.model or "").casefold() != row.model.casefold():
        raise HTTPException(status_code=409, detail="The asset make/model no longer matches the submitted 3D model.")
    if row.status != "pending":
        raise HTTPException(status_code=409, detail="Only pending model records can be approved.")
    row.status = "approved"
    row.reviewed_by = user["email"]
    row.reviewed_at = datetime.now(timezone.utc)
    db.add(AuditEvent(id=str(uuid4()), actor_email=user["email"], action="asset_3d_model.approved",
        entity_type="asset", entity_id=asset.id, after_json=json.dumps({"model_id": row.id, "make": row.make, "model": row.model, "file_url": row.file_url})))
    db.commit()
    return {"id": row.id, "status": row.status, "reviewed_by": row.reviewed_by}
