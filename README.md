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
Dashboard; Asset Register; Assignments; Asset Movements; Repairs & Maintenance; QR Verification; Lifecycle & Warranty; Reports / Power BI; Audit Trail; Administration.

The legacy Users view is intentionally excluded.

## Migration safety
No production data has been copied and no live resources have been changed. The legacy portal must remain available until the replacement passes data reconciliation, permission tests, workflow acceptance and rollback verification.
