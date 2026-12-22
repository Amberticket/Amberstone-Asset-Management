# Microsoft Entra ID Setup

The portal uses Microsoft Entra ID for sign-in and API access. There is no local password store or custom login system.

## App registrations
Create a dedicated API app registration and a separate SPA app registration for this portal. Do not reuse VMS or Amberticket app registrations.

Configure the API to expose a delegated scope for the frontend. Configure the SPA as a public client using the supported SPA redirect URIs for local development and the approved production host.

## API app roles
Define these application roles on the API registration and emit them in access tokens:

| Display name | Value | Allowed member types |
|---|---|---|
| Global Administrator | Asset.GlobalAdministrator | Users/Groups |
| HR Read Only | Asset.HR.ReadOnly | Users/Groups |
| GM Read Only | Asset.GM.ReadOnly | Users/Groups |

Assign approved Entra security groups to these app roles. The group object IDs and owners must be confirmed before deployment. The API maps only these exact role values; unknown or missing roles are denied.

## Token validation
The API validates signature against tenant JWKS, tenant ID, issuer, audience, expiry and issued-at claims. Every protected endpoint applies server-side role authorization. Frontend visibility is for usability only and is never the authorization boundary.

## Configuration
Frontend:
- VITE_ENTRA_TENANT_ID
- VITE_ENTRA_CLIENT_ID
- VITE_ENTRA_API_SCOPE
- VITE_API_BASE_URL

Backend:
- ENTRA_TENANT_ID
- ENTRA_API_AUDIENCE
- CORS_ORIGINS

No client secret belongs in the SPA. Prefer managed identity for Azure-to-Azure access. Keep any unavoidable secret in Key Vault.
