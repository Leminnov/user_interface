# Proposal

## Why

Scripts and other tools reach the REST API with a WebUI user's password: long-lived, shared with
a person, impossible to limit to what the script needs, and in `oidc` mode not possible at all
(local passwords work only on the emergency listener). Each tool should have its own identity,
with tokens that expire, and only the permissions and hosts its bindings give.

## What Changes

- **Bearer tokens on the REST API** (`/api/` routes only, never on pages), in both modes:
  - `oidc` mode: JWT access tokens issued by the site's IdP (for example the client credentials
    flow), checked by Apache (signature with the IdP's published keys, issuer, audience, expiry),
    next to the browser session on the same addresses, when enabled.
  - `local` mode: **local API tokens** declared in the inventory, stored as hashes, each with a
    name, groups and an end date; a helper prints a new token and its hash.
- **Machine identities get permissions like users**: the groups or roles claim of an IdP token, or
  the groups of a local token, feed the bindings. Bindings may also name a **client** directly
  (an IdP client id or a local token name), for IdPs whose machine tokens carry no groups.
- Tokens are checked on every request, fail closed: unknown, expired, wrong audience or signature
  get 401; failed local tokens count as failed logins of the client address.
- AUDIT lines and My access name the machine identity (`client:<id>`, `token:<name>`).
- OpenAPI descriptions declare Bearer authentication next to Basic.
- Documentation: getting tokens from Keycloak, Entra ID and Dex, calling the API with `curl`;
  the OIDC lab gets a script client.

## Capabilities

### New Capabilities
- `webui-api-tokens`: Bearer tokens on the REST API, local tokens, machine identities.

### Modified Capabilities
- `webui-authorization`: bindings may name a client instead of a group.
- `pack-input-validation`: requests authenticated by a token.
- `pack-openapi-contracts`: operations declare Bearer authentication.

## Impact

- `webui_auth.py` (tokens in local mode, token identity in `oidc` mode, client bindings), the users
  template (tokens) and the access template (client bindings), the role checks, the shared Apache
  login file (`AuthType auth-openidc` on the API when enabled), each `openapi.yaml`, the OIDC lab,
  READMEs, tests.
- `mod_auth_openidc` marks its Bearer token (resource server) part as deprecated in favour of
  `mod_oauth2`, which is not packaged everywhere yet: used for now, the packs only read Apache's
  headers, so moving to `mod_oauth2` later changes only the Apache file.
