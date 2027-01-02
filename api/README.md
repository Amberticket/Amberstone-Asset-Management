# Amberstone Asset Management API

New backend implementation for the approved Asset Management platform. This is separate from the preserved frontend and does not reuse historical portal code or obsolete role models.

## Implemented foundation
- Entra ID v2 JWT validation for the existing `access_as_user` API scope.
- Single configured IT administrator identity for directory synchronisation.
- System-assigned App Service managed identity for Graph and Azure SQL.
- Microsoft Graph member-user pagination and synchronisation into `core.employees`.
- Liveness and SQL readiness endpoints.
- Azure SQL access-token authentication; no SQL username/password or stored secret.

Directory sync excludes guest accounts, updates existing directory records, inserts new records, and does not delete records that disappear from Graph. Disabled accounts are retained with `IsEnabled = 0`.

## Required App Service settings (not applied)
- `ENTRA_TENANT_ID`
- `PORTAL_ADMIN_ENTRA_OBJECT_ID`
- `SQL_SERVER` (FQDN)
- `SQL_DATABASE`
- `API_AUDIENCE` (defaults to existing API identifier URI)
- `CORS_ALLOWED_ORIGINS` (exact frontend origin(s), comma-separated)

No secrets are required. System-assigned managed identity needs Graph application permission `User.Read.All` and narrowly scoped SQL permissions before runtime use.

## Endpoints
- `GET /health/live`
- `GET /health/ready`
- `POST /api/admin/directory/sync` (validated Entra token, configured admin object ID)

The actor is derived from the validated token; the API accepts no caller-supplied actor ID.

## Tests
Install development requirements and run `pytest -q` from this directory. Tests cover Graph pagination, guest exclusion, pagination URL validation, the IT administrator gate, and liveness.

## Database prerequisite
Expects the approved `core.employees` table and unique indexes on `EntraObjectId` and `UserPrincipalName`. SQL grants are intentionally not included. Before enabling sync, grant only the exact required SELECT/INSERT/UPDATE permissions on `core.employees` to the API database principal.

## Excluded
No frontend files or visual changes, employee portal accounts/roles, asset or assignment endpoints, SQL migrations, SQL grants, Azure configuration changes, or deployment.
