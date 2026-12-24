# Microsoft Entra ID configuration

## Application registrations
Use separate single-tenant registrations for the browser SPA and the protected API.

### API registration
- Expose a delegated scope named `access_as_user`.
- Set the backend audience to the API Application ID URI (for example, `api://<API-CLIENT-ID>`). The API validator detects the signed token's `ver` claim and validates v1.0 tokens with the v1 issuer/URI audience or v2.0 tokens with the v2 issuer/GUID audience. Do not assume that requesting a v2 endpoint forces a v2 access token; the API registration controls the access-token version.
- Define these application roles exactly:
  - `Asset.GlobalAdministrator`
  - `Asset.HR.ReadOnly`
  - `Asset.GM.ReadOnly`
- Assign the Global Administrator role only to approved administrators.
- Assign HR and GM read-only roles only to the approved groups/accounts.
- Do not define or assign a GRE role.
- Do not grant a default role to all employees.

### Frontend SPA registration
- Platform: Single-page application.
- Redirect URI: the approved portal origin, plus localhost for development.
- Add delegated permission to the API `access_as_user` scope.
- Configure the frontend with:
  - `VITE_ENTRA_TENANT_ID`
  - `VITE_ENTRA_CLIENT_ID`
  - `VITE_ENTRA_API_SCOPE`
  - `VITE_API_BASE_URL`

### Backend App Service settings
- `ENTRA_TENANT_ID`
- `ENTRA_API_AUDIENCE`
- `DATABASE_URL`
- `CORS_ORIGINS`
- `PUBLIC_ASSET_BASE_URL`
- `SHAREPOINT_DRIVE_ID`
- `SHAREPOINT_ITEM_ID`

## Authorization
The API validates the access token signature, issuer, tenant, audience and expiry. It maps only the three approved app roles to internal roles. Unknown or unassigned users are denied. All write routes require Global Administrator on the server; hiding buttons in the SPA is not treated as security.

## SharePoint workbook access
The App Service managed identity is separate from employee sign-in. Grant Microsoft Graph `Sites.Selected` application permission and Read access only to the SharePoint site that hosts the workbook. Do not put client secrets, access tokens or connection strings in frontend variables or Git.
