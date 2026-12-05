# Proposal

## Why

The WebUI asks for a password sent with every request, kept by the browser, with no MFA, no
session expiry and a logout that only works by tricking the browser. Sites already manage people,
groups, MFA and leavers in their identity provider (IdP). Letting that IdP log users in gives
single sign-on, MFA and automatic removal of leavers, without the packs ever handling passwords.
Depends on `iam-authorization-model`: IdP groups feed its bindings.

## What Changes

- **New authentication mode** `bluebanquise_webui_auth: oidc` (default stays `local`): Apache's
  `mod_auth_openidc` logs users in with the site's OIDC IdP (authorization code flow with PKCE),
  keeps one session for every pack of the host, refreshes it and ends it.
- **Identity passed to the packs** as the user name and the groups claim (claim name
  configurable: `groups`, or `roles` for Entra ID app roles), with client copies of these headers
  removed by Apache.
- **Packs listen on Unix sockets** reachable only by Apache, so no local account can reach them
  directly or forge the identity headers.
- **Real logout**: ends the WebUI session and the IdP session (RP-initiated logout), and accepts
  the IdP's back-channel logout.
- **Stronger login for risky permissions**: `operation.power`, `operation.boot` and
  `operation.console` can require a recent login and MFA (`acr` claim), asked again by the IdP when
  missing.
- **Emergency accounts**: in `oidc` mode, local users only work on a separate emergency path,
  disabled unless enabled, limited to listed addresses, and audited with a warning on every use.
- **Session settings**: lifetime and idle timeout from inventory variables.
- **Dex** documented and used by the demo as the bridge for sites with only LDAP.
- Packages: `mod_auth_openidc` from the OS (RHEL AppStream, Debian, Ubuntu); SLES support to be
  confirmed by a spike.

## Capabilities

### New Capabilities
- `webui-oidc-login`: the `oidc` mode, sessions, logout, stronger login for risky permissions.
- `webui-emergency-access`: emergency local accounts in `oidc` mode.

### Modified Capabilities
- `webui-login-protection`: logout and throttling in each mode (throttling applies to the emergency
  path; the IdP protects its own login).
- `pack-input-validation`: the identity comes from Apache in `oidc` mode instead of Basic
  credentials.
- `webui-user-menu`: Switch user and Log out in `oidc` mode.

## Impact

- Apache configuration of every pack (duplicated block for the shared OIDC settings), the
  daemons' listening (Unix sockets), `webui_auth.py` (identity source per mode).
- Inventory: `bluebanquise_webui_auth`, OIDC issuer, client id and secret (vaulted), claim names,
  session settings, emergency access settings.
- Multi-cluster reads (`webui-multi-cluster`) rely on Basic credentials today; in `oidc` mode they
  need a decision of their own (later change on single sign-on across clusters).
- Demo: a Dex instance with static users and groups.
