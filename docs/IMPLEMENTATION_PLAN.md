# Implementation plan

## Stage 1 — foundations
- Establish frontend and backend project structure.
- Configure environment-based settings; never commit secrets.
- Add database connectivity and migration baseline.
- Add Entra ID JWT validation and server-side role checks.

## Stage 2 — asset registry
- Asset categories: Laptop (LAP), Desktop (DESK), Tablet (TAB), Printer (PRN), Phone (PHN).
- Generate independent, permanent, non-reusable four-digit category sequences.
- Keep Asset ID separate from manufacturer serial number.
- Counting eligibility: Laptop, Desktop and Phone require a non-blank serial number; Tablet and Printer are exempt. I/O devices do not enter major-asset totals.
- Duplicate serial numbers and missing required serial numbers create reconciliation alerts. Preserve source rows and raw values.

## Stage 3 — I/O devices and lifecycle
- Keyboard: Model, Type (Wired/Wireless).
- Mouse: Model, Type (Wired/Wireless).
- Pendrive and Harddisk: Storage, Make, Model.
- I/O devices have no serial-number requirement; individual IDs use KBD/MOU/PEN/HDD prefixes. They can be individually assigned, linked to a major Asset ID and employee, and shown on printed Assign, Return and Surrender forms.
- Track each I/O device's movement and return independently.

## Stage 4 — QR and public asset page
- Unique QR per individual asset.
- Public read-only HTML page exposes only allowlisted static fields: Asset ID, category, make, model, serial number if present, approved technical specifications.
- Never expose status, assigned-user details, assignment history, internal notes or administrative APIs.

## Stage 5 — analytics and admin tools
- Separate Analytics & Reports experience.
- Clickable Laptop, Desktop, Tabs and Printers cards.
- Exclude the four dashboard indicators specified in README.
- Global Administrator-only research/reconciliation/technical profile/3D tools, protected at API level.

## Stage 6 — migration and release
- Export and validate legacy production data; reconcile against SharePoint workbook.
- Back up, test, obtain workflow and permission acceptance, verify rollback.
- Keep legacy portal live until cutover is approved.
- Keep development and production resources, credentials and databases isolated.

## Release gates
1. No production data or secrets in source control.
2. Entra token validation and deny-by-default authorization tests pass.
3. Public QR allowlist tests pass.
4. Asset ID concurrency and non-reuse tests pass.
5. Excel import preserves original values and records all reconciliation exceptions.
6. Assignment/return/surrender and I/O device history tests pass.
7. Migration reconciliation and rollback are verified.
