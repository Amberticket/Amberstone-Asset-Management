# Security and Access Model

## Roles
| Role | Asset details | Create/update/delete | Assign/return/move | Administration |
|---|---|---|---|---|
| Global Administrator | Full | Yes | Yes | Full |
| HR | Read-only | No | No | No |
| GM | Read-only | No | No | No |
| Unauthorised identity | No access | No | No | No |

HR and GM read-only applies to all portal records and actions, not merely the asset form. They must not be able to mutate data through direct API calls.

## Enforcement requirements
- Entra ID authentication with server-side token validation.
- Deny-by-default authorization policy on every API endpoint.
- Read-only roles must be rejected on every write endpoint, including bulk import, export configuration, assignment, return, repair, merge, delete, sync, restore and administration.
- Audit every privileged write with actor, timestamp, action, target record and before/after values where appropriate.
- Do not trust client-side role flags, local/session storage, URL parameters or employee-supplied identity fields.
- No local passwords, hardcoded credentials or embedded secrets.
- Use managed identity where supported; otherwise store secrets in Azure Key Vault and rotate them.
- Restrict SharePoint workbook permissions to authorised owners/service identity; never use anonymous/Anyone links.
- Apply encryption in transit and at rest, least privilege, backup and restore tests.
- Avoid exposing a browsable employee directory. Employee information is shown only in the context of relevant asset assignments.

## Decisions still requiring owner confirmation
- Exact Entra security group object IDs for Global Administrators, HR and GM.
- Whether HR/GM membership is group-based or a small explicitly approved account allowlist.
- Whether a second Global Administrator account is required for continuity.
