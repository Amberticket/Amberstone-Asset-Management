# Amberstone Asset Management API

New backend implementation for the approved Asset Management platform. This is separate from the frontend and does not reuse historical portal code or obsolete role models.

## Implemented foundation
- Entra ID v2 JWT validation for the existing `access_as_user` API scope.
- Single configured IT administrator identity for directory synchronisation.
- System-assigned App Service managed identity for Graph and Azure SQL.
- Microsoft Graph member-user pagination and upsert into `core.employees`.
- Liveness and SQL readiness endpoints.
- Azure SQL access-token authentication; no SQL username/password or stored secret.

Directory sync excludes guest accounts, updates existing directory records, inserts new records, and does not delete records that disappear from Graph. Disabled accounts are retained with `IsEnabled = 0`. Member records without a display name or user principal name are skipped and counted separately as `skipped_incomplete`.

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

## Database prerequisite
Expects the approved `core.employees` table and unique indexes on `EntraObjectId` and `UserPrincipalName`. SQL grants are intentionally not included. The current directory-sync endpoint requires only `INSERT` and `UPDATE` on `core.employees`; `SELECT` is not used by this endpoint. Add narrowly scoped `SELECT` only if a future employee-read endpoint requires it. Do not grant broad database roles.

The upsert locks the Entra-object-ID key lookup for the transaction to reduce concurrent insert races. A live SQL concurrency test remains outstanding. A conflicting UPN update is allowed to fail the transaction rather than silently merging two Entra identities.

## Excluded
No frontend files or visual changes, employee portal accounts/roles, asset or assignment endpoints, SQL migrations, SQL grants, Azure configuration changes, or deployment.
