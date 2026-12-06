# Proposal

## Why

The WebUI asks for a password sent with every request, kept by the browser, with no MFA, no
session expiry and a logout that only works by tricking the browser. Sites already manage people,
groups, MFA and leavers in their identity provider (IdP). Letting that IdP log users in gives
single sign-on, MFA and automatic removal of leavers, without the packs ever handling passwords.
Builds on `webui-authorization`: IdP groups feed its bindings.

## What Changes

- **New authentication mode** `bluebanquise_webui_auth: oidc` (default stays `local`): Apache's
  `mod_auth_openidc` logs users in with the site's OIDC IdP (authorization code flow with PKCE),
  keeps one session for every pack of the host, with an idle timeout and a maximum duration.
- **Identity passed to the packs** by Apache only: the user name claim and the groups claim (claim
  names configurable, for example `groups`, or `roles` for Entra ID app roles), any copy sent by a
  client removed. The groups feed the bindings of `webui-authorization`.
- **Packs listen on Unix sockets** reachable only by Apache, in both modes, so no local account can
  reach them directly or forge the identity headers.
- **Real logout**: ends the WebUI session and the IdP session (RP-initiated logout); the IdP's
  back-channel logout is accepted. API calls after the session ended get 401, and pages say so.
- **Emergency accounts**: in `oidc` mode, local users work only on an emergency listener bound to
  `127.0.0.1` (off by default), reached through an SSH tunnel, with the same pages; every login
  there is logged as a warning.
- **Other clusters**: in `oidc` mode the cluster list shows links only (no state, no Connect)
  until single sign-on across clusters gets its own change.
- **Role checks**: `oidc` mode needs the issuer, client id and secret, a crypto passphrase and
  HTTPS only (an explicit opt-out exists for test labs).
- **Test lab**: Dex in front of an LDAP server, the bridge for sites with only LDAP, with Apache and
  the four packs in containers, rendered from the role templates; documented.
- Packages: `mod_auth_openidc` 2.4.15 or later from the OS (checked: RHEL and Rocky 9 AppStream
  2.4.16, Debian 13 2.4.17, Ubuntu 24.04 2.4.15, SLES 15 SP6 2.4.17).
- Out of scope, later changes: stronger login (recent login, MFA) for risky permissions; single
  sign-on across clusters; Bearer tokens for scripts (`iam-api-tokens`).

## Capabilities

### New Capabilities
- `webui-oidc-login`: the `oidc` mode, identity from the IdP, sessions, logout, other clusters in
  that mode, role checks.
- `webui-emergency-access`: emergency local accounts in `oidc` mode.

### Modified Capabilities
- `webui-transport-security`: pack daemons reachable only through Apache.
- `pack-input-validation`: requests are authenticated by Apache in `oidc` mode.
- `webui-login-protection`: logging out in each mode.
- `webui-user-menu`: Switch user and Log out in `oidc` mode.
- `webui-multi-cluster`: the cluster list in `oidc` mode.

## Impact

- Every pack role: Apache configuration (shared OIDC and emergency file, a duplicated template),
  Unix socket of the daemon (systemd, group shared with Apache), settings (mode), package and
  module installation, checks.
- `webui_auth.py` (identity per mode), every daemon's `main()` (socket), shared JS (logout, cluster
  list, session end), `webui_base.html` (mode).
- Inventory: `bluebanquise_webui_auth`, `bluebanquise_webui_oidc_*`, emergency port.
- `resources/workflow/oidc_lab/`, READMEs, tests.
