# Proposal

## Why

All WebUI packs authenticate with HTTP Basic against `users.yml`. The core is sound: constant-time
answers for unknown users, levels on every route, JSON-only writes. Three gaps remain:

- **No limit on failed logins.** A client can try passwords as fast as the daemons answer. Each
  attempt costs the server a scrypt check, about 80 ms, so a password-guessing run is also a
  CPU drain on the management host.
- **No logout.** The browser keeps Basic credentials until it closes. On a shared operator
  console, the next person inherits the previous user's level, possibly admin.
- **Credentials travel in clear over HTTP** unless the admin sets up TLS outside these roles. Then
  nothing redirects HTTP to HTTPS, and nothing warns that the WebUI is served over HTTP.

This change hardens the existing scheme. It does not replace Basic auth, `users.yml`, or the
single login shared by every pack. LDAP and OIDC are out of scope.

## What Changes

- **Login throttling** in the shared `webui_auth.py`: after too many failed logins from one client
  address within a time window, further attempts from that address get `429` with `Retry-After`,
  without a password check. The thresholds are shared inventory variables, rendered into the
  shared `users.yml`.
- **Logout**: a "Log out" button in the shared page layout replaces the browser's cached
  credentials and brings back the login prompt. It covers every pack at once, since all packs
  share one origin and realm.
- **HTTPS only (opt-in)**: a shared `bluebanquise_webui_https_only` variable. When true, each pack's
  Apache snippet redirects plain-HTTP requests for its prefix to HTTPS and sends HSTS. When false
  (default), each pack role prints a warning that WebUI credentials travel in clear.
- Documentation of the new variables, and of the fact that TLS itself is configured outside these
  roles.

## Capabilities

### New Capabilities
- `webui-login-protection`: throttling of failed logins and logout for the WebUI packs.
- `webui-transport-security`: how the packs make sure credentials travel only over HTTPS when the
  admin asks for it.

### Modified Capabilities
<!-- None: no spec exists yet in openspec/specs/. -->

## Impact

- Duplicated files, changed identically in all four packs: `files/lib/webui_auth.py`,
  `files/webui/templates/webui_base.html`, `files/webui/static/bluebanquise-webui.js`,
  `templates/webui_users.yml.j2`.
- Per pack: `templates/bluebanquise-webui-<pack>.conf.j2`, `tasks/main.yml` (`headers` module on
  Debian and Suse, warning task), README variables.
- New shared variables: `bluebanquise_webui_login_max_failures`,
  `bluebanquise_webui_login_failure_window`, `bluebanquise_webui_https_only`.
- No breaking change. Throttling is on by default, with limits no human user reaches.
  HTTPS-only is off by default.
- Tests extend `tests/test_webui_auth.py` from `add-tests-and-ci`.
