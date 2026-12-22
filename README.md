# Amberstone Asset Management Portal

Secure internal asset lifecycle management and analytics for Amberstone Properties.

## Confirmed requirements
- Microsoft Entra ID sign-in; no separate portal passwords or custom login.
- Global Administrator: full administrative access.
- HR and GM: read-only access to asset details and related records.
- Other users: no access unless explicitly authorised.
- No standalone Users directory/view; employee details appear only where relevant to assets and assignments.
- Azure SQL is the operational system of record.
- Excel source moves to a restricted SharePoint document library, accessed through least-privilege Microsoft Graph integration.
- Preserve production data and history; validate exports, reconcile records, back up, test and retain rollback before cutover.
- Keep this application, database, identity configuration and secrets isolated from VMS and Amberticket.

## Approved visual identity
- Navy: #142643
- Gold: #D4B871
- Warm ivory: #F7F3E9
- White: #FFFFFF
- Typography: Inter
- Premium warm light theme, restrained gold accents, navy text, accessible contrast.

## Dashboard and Power BI
The operational dashboard excludes:
- Assets nearing warranty expiry
- Assets not accounted for
- Assets pending return
- Assets purchased this financial year

Power BI is a separate analytics experience with clickable category cards for Laptop, Desktop, Tabs and Printers. Selecting a category filters the relevant charts and asset details.

## Planned application areas
Dashboard; Asset Register; I/O Devices; Assignments; Asset Movements; Repairs & Maintenance; QR Verification; Lifecycle & Warranty; Reconciliation Alerts; Reports / Power BI; Audit Trail; Administration.

The legacy Users view is intentionally excluded.

## Migration safety
No production data has been copied and no live resources have been changed. The legacy portal must remain available until the replacement passes data reconciliation, permission tests, workflow acceptance and rollback verification.

## Asset identification and counting
- Major asset ID prefixes: Laptop `LAP-0001`, Desktop `DESK-0001`, Tablet `TAB-0001`, Printer `PRN-0001`, Phone `PHN-0001`.
- Each category has an independent four-digit sequence. IDs are permanent and never reused. Asset ID is distinct from the manufacturer serial number.
- Every individual major asset and individually tracked I/O device receives its own Asset ID and unique QR code. I/O prefixes: Keyboard `KBD-0001`, Mouse `MOU-0001`, Pendrive `PEN-0001`, Harddisk `HDD-0001`.
- Laptop, Desktop and Phone count only when a non-blank serial number is present. Tablet and Printer are serial-number exceptions and can count without a serial number. Missing required serial numbers and duplicate serial numbers create reconciliation alerts.
- I/O devices are tracked separately and are not added to major-asset totals.

## I/O devices
- Keyboard: Model and Type (Wired/Wireless) only.
- Mouse: Model and Type (Wired/Wireless) only.
- Pendrive: Storage, Make and Model.
- Harddisk: Storage, Make and Model.
- No serial number is required for I/O devices.
- Each individually tracked I/O device can be assigned to an employee, linked to a major Asset ID and shown on printed Assign, Return and Surrender forms. Return state and history are tracked per device.

## Public QR asset page
The public read-only HTML page shows only Asset ID, category, make, model, serial number when available, and approved static technical specifications (including Keyboard/Mouse Type and Pendrive/Harddisk Storage). It does not show asset status, assigned-user information, department, assignment/return/surrender history, or internal notes.


## Engineering notes
- [Implementation plan](docs/IMPLEMENTATION_PLAN.md)
- [Entra ID and role setup](docs/ENTRA_IDENTITY.md)
- [SharePoint Excel import controls](docs/SHAREPOINT_IMPORT.md)
- [Azure deployment and isolation plan](docs/AZURE_DEPLOYMENT.md)

Backend migrations are managed with Alembic from the backend directory. The SharePoint import is preview-first, hash-confirmed, read-only against the workbook and non-destructive to existing portal records.


## Manufacturer intelligence and technical profiles
- Research evidence is stored in a separate table from the source asset record.
- Only HTTPS links on the allowlisted official manufacturer domains for the asset make are accepted.
- Research submissions include a document title, source URL, evidence summary and explicitly extracted specification values.
- Evidence remains pending until Global Admin approval or rejection. Every submission/review is recorded in the audit trail.
- Approved manufacturer specifications appear in Technical Asset Profile with their source link and reviewer. They never overwrite the original Excel/source specification, OS, make or model fields.
- Supported specification keys: processor, memory, storage, graphics, display, operating_system, dimensions, weight, ports, connectivity, camera, battery, power_adapter, warranty and release_year.
- Manufacturer source links are opened from the official support portals for the asset make. Research must match the exact model/SKU; family-level similarity is not sufficient.

## Exact-model 3D assets
- Only .glb and .gltf model files are accepted.
- A 3D file is accepted only from the manufacturer's official domain or the configured ASSET_MODEL_STORAGE_HOST.
- A model is visible to read-only users only after Global Admin approval and an exact make/model match.
- The 3D viewer does not use generic stand-in models. ASSET_MODEL_STORAGE_HOST should point to the approved private asset-model storage host. Do not use public file-sharing links or unknown CDNs.

## Power BI secure embedding
- Reports & Power BI retains the live in-app asset charts and now supports an optional secure Power BI report embed.
- Configure POWERBI_WORKSPACE_ID and POWERBI_REPORT_ID on the Asset Portal API App Service.
- Configure AZURE_MANAGED_IDENTITY_CLIENT_ID only when using a user-assigned managed identity; leave blank for the system-assigned identity.
- Enable the App Service managed identity in the Power BI tenant's service-principal/managed-identity API access policy and add it to the approved workspace with permission to view the report and generate embed tokens.
- Power BI capacity/licensing and tenant settings must support app-owns-data embedding. The API obtains a short-lived view-only embed token; no Power BI credentials or client secrets are placed in frontend code.
- If workspace/report IDs or managed identity permissions are absent, the embed displays a clear not-configured state while live portal charts continue to work.


## 3D viewer readiness gate
- The 3D viewer is intentionally not shipped yet.
- The Global Admin can register an obtained exact-model GLB/GLTF file and its manufacturer/authorized source for verification.
- The actual viewer will be implemented only after the matching model files are obtained and approved. No generic or substitute models are displayed.
