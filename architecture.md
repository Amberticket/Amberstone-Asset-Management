# Target Architecture

## Application shape
A separately deployed internal web application and API. The browser must never connect directly to Azure SQL, Microsoft Graph with privileged credentials, or secret-bearing services.

## Identity and authorization
- Authenticate employees with Microsoft Entra ID.
- Validate access tokens server-side: issuer, tenant, audience, signature, expiry and scopes/roles.
- Authorize every API operation on the server; frontend route hiding is not security.
- Global Administrator: full application administration.
- HR and GM: read-only access to permitted asset and assignment details.
- All other identities: deny by default.
- No general Users page or employee directory.
- Role membership should be sourced from approved Entra security groups or explicitly configured identities. Group IDs and owners must be confirmed before production configuration.

## Data
- Azure SQL is the operational source of truth for assets, assignments, movements, repairs, audit events and migration metadata.
- SharePoint document library contains the controlled Excel source.
- Microsoft Graph access is server-side and least-privilege. No public/Anyone sharing links.
- Excel import is staged and validated before changes are applied; spreadsheet edits must not silently overwrite portal-managed history.

## Reporting
- Power BI is a separate analytics experience.
- Four clickable category cards: Laptop, Desktop, Tabs, Printers.
- Category selection filters the report visuals and supporting asset detail.
- Operational dashboard excludes warranty-expiry, unaccounted, pending-return and current-financial-year-purchase cards.

## Isolation
Use a dedicated database, app configuration, managed identity/service principal and secrets for this portal. Do not reuse VMS or Amberticket databases or application secrets.

## Environment strategy
Separate development/test and production configuration, databases and identities. Production cutover requires explicit approval.
