# Proposal

## Why

Scripts and other tools reach the REST API with a WebUI user's password, or would use service
accounts in `users.d` (created by every role, unused so far): long-lived passwords, no expiry, no
way to limit a script to what it needs. Sites with an IdP can give each tool its own identity and
short-lived tokens instead. Depends on `iam-authorization-model` (permissions and bindings) and
`iam-oidc-login` (IdP settings).

## What Changes

- **Bearer tokens** on the REST API routes: an `Authorization: Bearer <JWT>` access token issued by
  the site's IdP, checked by Apache (signature against the IdP's keys, issuer, audience, expiry)
  before the request reaches a pack.
- **Machine identities**: a tool uses its own IdP client (client credentials flow); its groups or
  roles claim feeds the same bindings as people, so a tool gets only the permissions and hosts its
  bindings give.
- **Pages keep sessions**: Bearer tokens are accepted on `/api/` routes only, never on pages.
- **`users.d` service accounts** stay for `local` mode only; in `oidc` mode they are refused
  outside the emergency path.
- Documentation: getting a token from Keycloak, Entra ID and Dex, and calling the API with `curl`.

## Capabilities

### New Capabilities
- `webui-api-tokens`: Bearer tokens on the REST API, machine identities and their permissions.

### Modified Capabilities
- `pack-openapi-contracts`: operations declare Bearer authentication next to Basic.
- `pack-input-validation`: requests authenticated by a token.

## Impact

- Apache configuration (token checks on `/api/` locations), `webui_auth.py` (token identity),
  each `openapi.yaml` (security schemes), `check_openapi.py`, READMEs, demo (a Dex client for a
  script).
