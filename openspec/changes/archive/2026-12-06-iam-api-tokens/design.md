# Design

## Context

- `local` mode: packs check HTTP Basic against `users.yml` (and `users.d`), throttle failures per
  client address, then apply permissions and scopes (`webui-authorization`). Apache passes the
  `Authorization` header through.
- `oidc` mode: Apache (`mod_auth_openidc`, `AuthType openid-connect`) checks the browser session
  and sets `X-BlueBanquise-Auth/User/Groups` (removed from client requests first); API locations
  answer 401 without session (`OIDCUnAuthAction 401`). Packs listen on Unix sockets only Apache
  can open.
- `mod_auth_openidc` 2.4.15+ (every supported OS) also validates OAuth 2.0 Bearer JWTs: `AuthType
  auth-openidc` accepts a session or a Bearer token; `AUTH_TYPE` is then `openid-connect` or
  `oauth20`; token claims go to the same `OIDC_CLAIM_*` environment. This part is deprecated in
  favour of `mod_oauth2` (not packaged everywhere).
- No JWT or crypto library can be added to `bluebanquise-venv` from this repository.

## Goals / Non-Goals

**Goals:** the specs of this change; scripts never need a person's password; tokens expire; the
same bindings for people and machines; nothing new to trust in the packs beyond Apache's headers
(`oidc`) and hashes (`local`).

**Non-Goals:** issuing IdP tokens (the IdP does), token introspection (opaque tokens), tokens on
pages, personal tokens created from the WebUI, tokens in `oidc` mode issued by BlueBanquise.

## Decisions

### Local API tokens (`local` mode)

- Format `bbt_<name>_<secret>`: `name` is `[A-Za-z0-9.-]{1,64}` (so `_` separates), `secret` 32
  random bytes in base64url. The name selects the entry without trying every hash.
- Stored as `sha256:<hex>` of the whole token: the secret has 256 bits of entropy, so a fast hash
  is safe (unlike passwords), and it keeps API calls fast. Compared with `hmac.compare_digest`.
- Inventory `bluebanquise_webui_api_tokens: [{name, token_hash, groups, until}]`, rendered by the
  users template into `users.yml` under `tokens:` (same file, mode and reload as the users).
- `webui_auth.py token <name>` prints a new token and its hash: the token goes to the script's
  secret store, only the hash to the inventory.
- Accepted only on `/api/` routes and only in `local` mode (not on the emergency listener: it is
  for people). Unknown, malformed, wrong or expired: 401 with `WWW-Authenticate: Bearer` (no Basic
  challenge, so a browser shows no login window) and a failed login of the address.
- Identity: `token:<name>`, groups from the entry, client `<name>`.

### Identity provider tokens (`oidc` mode)

Enabled by `bluebanquise_webui_oidc_api_tokens: true` (off by default: no token accepted). The API
`LocationMatch` of the shared Apache file then uses `AuthType auth-openidc`, with:

| Directive | From |
|---|---|
| `OIDCOAuthVerifyJwksUri` | `bluebanquise_webui_oidc_jwks_uri` (required: Keycloak `<issuer>/protocol/openid-connect/certs`, Entra `https://login.microsoftonline.com/<tenant>/discovery/v2.0/keys`, Dex `<issuer>/keys`) |
| `Require claim "iss:..."` | `bluebanquise_webui_oidc_issuer` |
| `Require claim "aud:..."` (any of) | the client id, `bluebanquise_webui_oidc_api_audience` (default: the client id) |
| `OIDCOAuthRemoteUserClaim` | `sub` (always present) |

and, for token requests only (`expr=%{AUTH_TYPE} == 'oauth20'`), `X-BlueBanquise-Auth: token`,
`X-BlueBanquise-User` from the user claim (absent in most machine tokens), and a new
`X-BlueBanquise-Client` from `bluebanquise_webui_oidc_client_claim` (default `azp`), removed from
client requests like the others. Packs, `oidc` mode, `X-BlueBanquise-Auth: token`: only on `/api/`
routes; name = the user header, else `client:<client>`; groups from the groups header; client from
the client header; 401 when neither name nor client.

Alternatives: the packs validating JWTs (no library); introspection (an IdP call per request,
declined); `mod_oauth2` (not packaged on every OS yet; a later swap only changes the Apache file).

### Client bindings

A binding has `group` or `client` (exactly one). `client` matches only token requests whose client
is that name (IdP client id or local token name), never a browser user, so a person can not get a
client's access by choosing a user name. Rendered in `access.yml` as `"client": ...`; checked by the
role (one of the two, name format) and the packs (invalid: ignored, logged). The Access page shows
clients next to groups; "who can" lists clients too.

### OpenAPI

`components.securitySchemes.bearerAuth` (`http`, `bearer`), top-level `security: [{basicAuth: []},
{bearerAuth: []}]` (either), checked by `check_openapi.py`.

### Lab and demo

- Demo: a local token `demo-reader` (groups `auditors`), its value printed at start (public, demo
  only); tests use it.
- Lab: Dex gets a script client (`nightly-drain`, client credentials) trusted by the WebUI client
  (cross-client audience `audience:server:client_id:bluebanquise-webui`), a client binding in the
  demo access, short token lifetimes to check expiry; `curl` checks.

## As implemented

- **Issuer and audience by `Require claim`**: `mod_auth_openidc` 2.4.15 to 2.4.17 (the supported
  OS) has no `OIDCOAuthVerifyIssuer` or `OIDCOAuthVerifyAudience` (newer releases); the API
  location requires `iss` and `aud` (the client id or the API audience) with `Require claim`,
  which applies to sessions (their ID token) and tokens alike. Checked in the lab: a token of a
  client the WebUI does not trust (audience its own) gets 401.
- **Dex 2.46** gives client credentials tokens (2.44 does not); the WebUI client trusts the script
  client (`trustedPeers`), whose tokens then carry the WebUI audience and `azp`.
- **Local tokens** are parsed from `users.yml` with the access file (`access['tokens']`), so a
  change of either file is seen at the next request.
- **Lab results**: script token with a client binding drains in its scope only, no other
  permission; another service's token, a forged token and an expired one (2 min lifetime) get
  401; a token on a page is sent to the login; identity headers sent with or without a token are
  ignored; browser sessions unchanged (23/23, 6/6).

## Risks / Trade-offs

- [`mod_auth_openidc` resource-server part deprecated] → Still shipped by every supported OS;
  isolated in the shared Apache file; documented, with `mod_oauth2` as the later replacement.
- [A local token leaks] → Remove it from the inventory and run one pack role: refused at once
  everywhere; end dates limit unused tokens; every use is in the AUDIT lines with its name.
- [IdP tokens can not be revoked before expiry] → Short token lifetimes at the IdP (documented);
  removing the client binding or group takes effect at once.
- [JWKS fetched by Apache] → Cached, refreshed hourly; key rotation by the IdP is picked up.

## Migration Plan

Nothing changes until tokens are declared (`local`) or enabled (`oidc`). Scripts move from Basic
to their token one by one; then their users can be removed.
