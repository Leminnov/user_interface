# Design

## Context

- Each pack role writes its own Apache file (`bluebanquise-webui-<pack>.conf`, `ProxyPass` to
  `127.0.0.1:<port>`); the federator's also redirects `/webui/` and serves `/webui/logged-out`
  (static, no login). Settings and the users and access files are shared by every pack, written
  identically by every role.
- `webui_auth.check_request()` checks HTTP Basic credentials against the local users, throttles
  failed logins per client address (the last `X-Forwarded-For` entry from Apache), then applies the
  permissions and scopes of `webui-authorization`. Log out works by making the browser keep the
  reserved user `logout`.
- `mod_auth_openidc` 2.4.15 or later is packaged on every supported OS (proposal).
- The demo (`webui_demo.py`) runs the four real pack apps in one process, without Apache.

## Goals / Non-Goals

**Goals:** the specs of this change with no password ever reaching the packs in `oidc` mode, one
Apache module doing the whole protocol, the same pages and pack code in both modes, and a lab that
runs the real Apache configuration against a real IdP.

**Non-Goals:** stronger login for risky permissions, single sign-on across clusters, Bearer tokens
(later changes); SAML; editing users.

## Decisions

### Apache does the protocol, packs trust Apache only

`mod_auth_openidc` (authorization code flow with PKCE, confidential client) protects `/webui/`.
It sets `REMOTE_USER` from the user name claim and the claims as request environment; Apache then
sets three headers for the packs, after removing any copy from the client (`RequestHeader unset`
for every request, `set` inside the protected location):

| Header | Value |
|---|---|
| `X-BlueBanquise-Auth` | `oidc` on the normal address, `local` on the emergency listener |
| `X-BlueBanquise-User` | `expr=%{REMOTE_USER}` |
| `X-BlueBanquise-Groups` | `expr=%{reqenv:OIDC_CLAIM_<groups claim>}`, values joined by `,` |

Alternative: packs verifying the ID token themselves needs a JWT library in `bluebanquise-venv`,
which this repository does not build; the headers are safe because only Apache can reach the packs
(next decision).

### Unix sockets in both modes

Every daemon serves on `/run/bluebanquise-webui/<pack>.sock` (waitress `unix_socket`, mode 0660).
The folder is created by `systemd-tmpfiles` (`d ... 3770 root bluebanquise-webui-proxy`): the
setgid bit gives every socket the `bluebanquise-webui-proxy` group, the sticky bit keeps one daemon
from replacing another's socket. The pack daemon users and the Apache user are members of that
group; nobody else can connect. Services get `ReadWritePaths=/run/bluebanquise-webui`. Apache:
`ProxyPass "/webui/<pack>/" "unix:/run/bluebanquise-webui/<pack>.sock|http://localhost/webui/<pack>/"`.
The `bluebanquise_<pack>_api_port` and `_api_bind` variables are removed. Through a socket, the
client address for throttling is the last `X-Forwarded-For` entry, as from `127.0.0.1` today.

Alternatives: keep TCP on loopback and sign the headers with a shared secret (more code in both
Apache and the packs); sockets only in `oidc` mode (two deployments to test).

### The packs in each mode

The mode comes from the pack settings (`auth: local | oidc`, from `bluebanquise_webui_auth`).

- `local`: as today; identity headers are ignored.
- `oidc` with `X-BlueBanquise-Auth: oidc`: the user is the header's name, with the header's groups
  and no built-in role; an empty name gets 401 (no `WWW-Authenticate`). No password is read.
- `oidc` with `X-BlueBanquise-Auth: local` (emergency listener): today's Basic check, throttling
  and logout; a successful login is logged as a warning, once per user and pack every 10 minutes.
- `oidc` without the header: 401.

Pages receive the mode of the request (`oidc` or `local`) in `data-auth`.

### Shared Apache file

A new duplicated template `webui_access.conf.j2`, rendered by every role to
`bluebanquise-webui-access.conf` (loaded before the pack files), holds what is common to all packs:
`RequestHeader unset` of the three headers; in `oidc` mode the `OIDC*` settings, `<Location
"/webui/">` with `AuthType openid-connect` and the headers, `OIDCUnAuthAction 401` for
`/webui/<pack>/api/` (a fetch can not follow a login page), the exception for `/webui/logged-out`,
and the emergency listener when its port is set. Settings:

| Variable | Default | `mod_auth_openidc` |
|---|---|---|
| `bluebanquise_webui_auth` | `local` | |
| `bluebanquise_webui_oidc_issuer` | none | `OIDCProviderMetadataURL` (`/.well-known/openid-configuration` added) |
| `bluebanquise_webui_oidc_client_id`, `_client_secret` | none | `OIDCClientID`, `OIDCClientSecret` |
| `bluebanquise_webui_oidc_crypto_passphrase` | none | `OIDCCryptoPassphrase` |
| `bluebanquise_webui_oidc_scopes` | `openid profile email groups` | `OIDCScope` |
| `bluebanquise_webui_oidc_user_claim` | `preferred_username` | `OIDCRemoteUserClaim` |
| `bluebanquise_webui_oidc_groups_claim` | `groups` | header source |
| `bluebanquise_webui_oidc_redirect_uri` | `/webui/oidc-callback` | `OIDCRedirectURI` (absolute behind a TLS proxy) |
| `bluebanquise_webui_oidc_session_idle` | `3600` | `OIDCSessionInactivityTimeout` |
| `bluebanquise_webui_oidc_session_max` | `28800` | `OIDCSessionMaxDuration` |
| `bluebanquise_webui_oidc_allow_http` | `false` | test labs only |
| `bluebanquise_webui_emergency_port` | none | second `Listen 127.0.0.1:<port>` |

The emergency listener is a `<VirtualHost 127.0.0.1:<port>>`: the pack `ProxyPass` lines of the
main server apply to it; its `<Location "/webui/">` sets `AuthType None`, `Require all granted`
(the packs check the Basic login) and `X-BlueBanquise-Auth: local`.

### Logout, session end, other clusters

- Log out (`oidc`): `<redirect_uri>?logout=<absolute /webui/logged-out>`: `mod_auth_openidc` ends
  the session and sends the browser to the IdP's end-session endpoint, which returns to the
  logged-out page. Switch user does the same, returning to the overview (a new login). Back-channel
  logout: the IdP calls `<redirect_uri>?logout=backchannel` (documented; Dex does not offer it).
- An API call without session gets 401 from Apache: the shared `apiRequest` shows "Your session
  ended" with a Log in link (reloads the page); `packRequest` callers show their usual error.
- Cluster list in `oidc` mode: links only, with a note; no cross-origin read is attempted.

### Packages, groups, checks

Every role, in `oidc` mode: installs `mod_auth_openidc` (`mod_auth_openidc` on RedHat,
`libapache2-mod-auth-openidc` on Debian, `apache2-mod_auth_openidc` on Suse), enables
`auth_openidc` and `headers` where modules are enabled by hand (Debian, Suse), checks the settings
(spec), and requires HTTPS only unless `bluebanquise_webui_oidc_allow_http`. In both modes: the
`bluebanquise-webui-proxy` group with the Apache user (`apache`, `www-data`, `wwwrun`) and the pack
daemon user in it, the tmpfiles entry, Apache restarted when its user joins the group.

### Lab

`resources/workflow/oidc_lab/`: one podman pod with glauth (LDAP, users and groups in a file), Dex
(LDAP connector: the documented bridge) and a Debian container with Apache, `mod_auth_openidc` and
the packs. Its Apache files are rendered from the role templates by `ansible-playbook`; the packs
run from the demo launcher with their real code on Unix sockets (`webui_demo.py --sockets DIR
--auth oidc`), with demo data. Browser checks log in through Dex.

## As implemented

- **Shared WebUI path**: `bluebanquise_webui_path` (default `/webui`) places the protected
  location, the API 401 rule and the logged-out exception; the redirect URI is always
  `<path>/oidc-callback` (only its scheme and host may be given, behind a proxy ending TLS), so the
  pages build the logout address without another setting.
- **Shared tasks**: `webui_sockets.yml` (group, tmpfiles, folder) runs before the daemon users are
  created; `webui_apache.yml` (Apache user in the group, the package, the login file, mode 0600 as
  it holds the secrets) before the Apache modules. Every role's Apache handlers also listen to
  "Reload Apache for the WebUI".
- **Checked in the lab**: the main server's `ProxyPass` lines apply to the emergency virtual host;
  `mod_auth_openidc` redirects only requests accepting HTML to the IdP (others get 401, as API
  calls); glauth lists group members by DN (`groupOfUniqueNames`, `uniqueMember`), which the
  Dex example follows; Dex has no end-session endpoint and keeps no login session, so after Log
  out it asks for the password again.
- **Pages**: the cluster list says "not read" (the reason in its tooltip and accessible name) so
  the cluster's name keeps its width; About lists other clusters as not read too. The session
  ended notice is shown once per page.
- **Demo launcher**: `--sockets DIR` serves each pack on `DIR/<pack>.sock` (0660) and `--auth`
  sets the mode; the lab runs it as an unprivileged user in the proxy group.

## Risks / Trade-offs

- [Headers trusted from the socket] → Only Apache and pack daemons are in the socket group; a pack
  daemon compromised could forge identities to the others, as it can already read their data.
- [A group name containing a comma] → Split in two; documented (IdP group names rarely have one).
- [IdP down] → The emergency listener, through SSH; off by default, so documented in the setup.
- [Upgrade moves every pack from a port to a socket] → One role run per pack; Apache files and
  daemons change together per role; the federator README lists the order (all pack roles in one
  play).
- [Session cache in Apache's shared memory] → Sessions end at an Apache restart; acceptable.

## Migration Plan

Deploying with an unchanged inventory moves the packs to sockets and changes nothing else.
`oidc` mode: register a confidential client at the IdP with the redirect URI, set the variables
(secrets in a vault), the bindings with the IdP's group names, optionally the emergency port, then
run every pack role. Rollback: `bluebanquise_webui_auth: local` and run the roles.
