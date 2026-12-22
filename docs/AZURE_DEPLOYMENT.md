# Azure deployment and isolation plan

## Resource isolation
Deploy the Asset Management Portal as its own application with separate configuration, database and credentials. It must not share the VMS or Amberticket database, storage containers, app registrations or secrets.

## Planned Azure components
- Azure Static Web App for the React frontend.
- Linux Azure App Service for the FastAPI backend.
- Dedicated Azure SQL database for Asset Management. Reusing the existing Azure SQL logical server is acceptable only if the new database, identity and access controls remain isolated.
- App Service system-assigned managed identity.
- Dedicated application settings for Entra, SQL, CORS, public QR base URL and SharePoint workbook identifiers.
- Optional dedicated Blob container for approved attachments if attachments are added later.

## Database access
- Prefer Microsoft Entra authentication for the App Service managed identity.
- Create a contained database user for the managed identity with only the permissions required by the application and migrations.
- Run Alembic migrations from a controlled deployment step.
- Keep migration permissions separate from the runtime application's least-privilege permissions where practical.

## SharePoint access
- Use the App Service managed identity for Microsoft Graph.
- Grant Graph application permission Sites.Selected.
- Grant Read access only to the exact SharePoint site that contains the workbook.
- Configure the workbook drive and item IDs as App Service settings, not source-code constants.
- Do not use a public sharing link, client secret or tenant-wide Files.Read.All permission.

## Frontend configuration
- VITE_ENTRA_TENANT_ID
- VITE_ENTRA_CLIENT_ID
- VITE_ENTRA_API_SCOPE
- VITE_API_BASE_URL

## Backend configuration
- ENTRA_TENANT_ID
- ENTRA_API_AUDIENCE
- DATABASE_URL
- CORS_ORIGINS
- PUBLIC_ASSET_BASE_URL
- SHAREPOINT_DRIVE_ID
- SHAREPOINT_ITEM_ID

## Deployment safety
- Keep development and production resources separate.
- Use GitHub Actions with federated identity/OIDC rather than long-lived publish profiles or client secrets.
- Deploy the API and frontend independently.
- Verify /health, /ready, Entra role enforcement, Graph workbook preview, SQL migrations and QR public-field allowlisting.
- Do not import production data until the workbook preview, legacy data export, data reconciliation and rollback plan are approved.
- Keep the legacy portal live until workflow acceptance and rollback verification are complete.

## Current state
This document describes the target deployment. No Azure resources, production databases, DNS records, Entra registrations or live portal settings have been changed by the current repository work.
