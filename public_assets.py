from html import escape
from io import BytesIO

import qrcode
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse, Response
from qrcode.image.svg import SvgPathImage
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..security import READ_ROLES, require_roles
from ..models import Asset, IODevice

router = APIRouter(tags=["public-qr"])


def public_asset_query():
    # Explicit allowlist: never load or serialize employee, status, history or notes.
    return select(
        Asset.asset_code,
        Asset.category,
        Asset.make,
        Asset.model,
        Asset.serial_number,
        Asset.operating_system,
        Asset.encryption,
        Asset.specification,
    )


def public_asset_html(asset: dict[str, str | None]) -> str:
    rows = [
        ("Asset ID", asset["asset_code"]),
        ("Category", asset["category"]),
        ("Make", asset["make"]),
        ("Model", asset["model"]),
    ]
    if asset["serial_number"] and asset["serial_number"].strip():
        rows.append(("Serial Number", asset["serial_number"]))
    if asset.get("connection_type"):
        rows.append(("Type", asset["connection_type"]))
    if asset.get("storage_capacity"):
        rows.append(("Storage", asset["storage_capacity"]))
    if asset.get("operating_system"):
        rows.append(("Operating System", asset["operating_system"]))
    if asset.get("encryption"):
        rows.append(("Encryption", asset["encryption"]))
    if asset.get("specification") and asset["specification"].strip():
        rows.append(("Technical Specifications", asset["specification"]))

    table_rows = "".join(
        f"<tr><th>{escape(label)}</th><td>{escape(str(value))}</td></tr>"
        for label, value in rows
        if value is not None and str(value).strip()
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<meta name="theme-color" content="#142643">
<title>{escape(str(asset["asset_code"]))} | Amberstone Properties</title>
<style>
:root{{font-family:Inter,Arial,sans-serif;color:#142643;background:#F7F3E9}}
*{{box-sizing:border-box}}body{{margin:0;padding:28px 16px}}
main{{max-width:680px;margin:5vh auto;background:#fff;border:1px solid #e9e0ce;border-radius:14px;overflow:hidden}}
header{{background:#142643;color:#fff;padding:25px 28px;border-bottom:3px solid #D4B871}}
.brand{{font-size:12px;letter-spacing:2px;font-weight:700}}.sub{{font-size:10px;color:#e0d2ad;letter-spacing:1.5px;margin-top:5px}}
section{{padding:25px 28px}}h1{{font-size:25px;margin:0 0 20px;overflow-wrap:anywhere}}
table{{width:100%;border-collapse:collapse}}th,td{{padding:14px 8px;border-bottom:1px solid #eee8dc;text-align:left;vertical-align:top;font-size:13px;line-height:1.5}}
th{{width:40%;color:#7a8492;font-weight:500}}td{{font-weight:600;overflow-wrap:anywhere}}
footer{{padding:15px 28px;color:#8a8f98;font-size:10px;border-top:1px solid #eee8dc;letter-spacing:.5px}}
</style>
</head>
<body><main><header><div class="brand">AMBERSTONE PROPERTIES</div><div class="sub">ASSET INFORMATION</div></header>
<section><h1>{escape(str(asset["asset_code"]))}</h1><table>{table_rows}</table></section>
<footer>Static asset information · Public read-only view</footer></main></body></html>"""


@router.get("/a/{asset_code}", response_class=HTMLResponse)
def public_asset_page(asset_code: str, db: Session = Depends(get_db)):
    row = db.execute(
        public_asset_query().where(Asset.asset_code == asset_code)
    ).mappings().first()
    if row is None:
        io_row = db.execute(
            select(
                IODevice.asset_code,
                IODevice.device_category.label("category"),
                IODevice.make,
                IODevice.model,
                IODevice.connection_type,
                IODevice.storage_capacity,
            ).where(IODevice.asset_code == asset_code)
        ).mappings().first()
        if io_row is None:
            raise HTTPException(status_code=404, detail="Asset not found.")
        public_data = dict(io_row)
        public_data["category"] = str(public_data["category"]).title()
        public_data["serial_number"] = None
        public_data["specification"] = None
    else:
        public_data = dict(row)
    return HTMLResponse(
        public_asset_html(public_data),
        headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


@router.get("/api/assets/{asset_id}/qr.svg")
def asset_qr_svg(
    asset_id: str,
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    settings = get_settings()
    if not settings.public_asset_base_url.strip():
        raise HTTPException(status_code=503, detail="Public asset page URL is not configured.")
    asset_code = db.scalar(select(Asset.asset_code).where(Asset.id == asset_id))
    if asset_code is None:
        asset_code = db.scalar(select(IODevice.asset_code).where(IODevice.id == asset_id))
    if asset_code is None:
        raise HTTPException(status_code=404, detail="Asset not found.")

    base_url = settings.public_asset_base_url.rstrip("/")
    public_url = f"{base_url}/a/{asset_code}"
    qr = qrcode.QRCode(
        version=None,
        error_correction=qrcode.constants.ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    qr.add_data(public_url)
    qr.make(fit=True)
    image = qr.make_image(image_factory=SvgPathImage)
    output = BytesIO()
    image.save(output)
    return Response(
        content=output.getvalue(),
        media_type="image/svg+xml",
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


def _asset_public_url(asset_id: str, db: Session) -> tuple[str, str]:
    settings = get_settings()
    if not settings.public_asset_base_url.strip():
        raise HTTPException(status_code=503, detail="Public asset page URL is not configured.")
    asset_code = db.scalar(select(Asset.asset_code).where(Asset.id == asset_id))
    if asset_code is None:
        asset_code = db.scalar(select(IODevice.asset_code).where(IODevice.id == asset_id))
    if asset_code is None:
        raise HTTPException(status_code=404, detail="Asset not found.")
    return asset_code, f"{settings.public_asset_base_url.rstrip('/')}/a/{asset_code}"


@router.get("/api/assets/{asset_id}/qr.png")
def asset_qr_png(
    asset_id: str,
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    _asset_code, public_url = _asset_public_url(asset_id, db)
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
    qr.add_data(public_url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#142643", back_color="white").convert("RGB")
    output = BytesIO()
    image.save(output, format="PNG", optimize=True)
    return Response(
        content=output.getvalue(),
        media_type="image/png",
        headers={"Content-Disposition": 'attachment; filename="amberstone-asset-qr.png"', "X-Content-Type-Options": "nosniff"},
    )


@router.get("/api/assets/{asset_id}/qr.pdf")
def asset_qr_pdf(
    asset_id: str,
    _user: dict[str, str] = Depends(require_roles(*READ_ROLES)),
    db: Session = Depends(get_db),
):
    from reportlab.lib.pagesizes import mm
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    asset_code, public_url = _asset_public_url(asset_id, db)
    qr = qrcode.QRCode(version=None, error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=12, border=4)
    qr.add_data(public_url)
    qr.make(fit=True)
    image = qr.make_image(fill_color="#142643", back_color="white").convert("RGB")

    output = BytesIO()
    page_width, page_height = 90 * mm, 65 * mm
    pdf = canvas.Canvas(output, pagesize=(page_width, page_height), pageCompression=1)
    pdf.setFillColorRGB(20 / 255, 38 / 255, 67 / 255)
    pdf.rect(0, page_height - 12 * mm, page_width, 12 * mm, fill=1, stroke=0)
    pdf.setFillColorRGB(1, 1, 1)
    pdf.setFont("Helvetica-Bold", 8)
    pdf.drawString(5 * mm, page_height - 7.5 * mm, "AMBERSTONE PROPERTIES")
    pdf.setFillColorRGB(20 / 255, 38 / 255, 67 / 255)
    pdf.setFont("Helvetica-Bold", 13)
    pdf.drawCentredString(page_width / 2, page_height - 20 * mm, asset_code)
    qr_size = 37 * mm
    pdf.drawImage(ImageReader(image), (page_width - qr_size) / 2, 5 * mm, width=qr_size, height=qr_size, preserveAspectRatio=True, mask="auto")
    pdf.setFont("Helvetica", 6)
    pdf.drawCentredString(page_width / 2, 3 * mm, "Scan for asset information")
    pdf.showPage()
    pdf.save()
    return Response(
        content=output.getvalue(),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{asset_code}-QR-label.pdf"', "X-Content-Type-Options": "nosniff"},
    )
