# Design

## Context

- `webui_auth.py` is a duplicated file (four identical copies, checked by
  `check_duplicated_files.py`). `check_request()` runs before every request. It answers 401 with
  `WWW-Authenticate: Basic realm="BlueBanquise"` for missing or wrong credentials, and runs a
  dummy hash for unknown users.
- `users.yml` is rendered from the same template by every pack role. `load_users()` re-reads it,
  and `users.d/*.yml`, whenever their mtime or size changes. Today it only reads the `users` key.
- The daemons are waitress servers on `127.0.0.1`, behind Apache `ProxyPass`. Apache's
  `mod_proxy` appends the client address to `X-Forwarded-For` by default (`ProxyAddHeaders On`).
- Each pack has its own Apache snippet `bluebanquise-webui-<pack>.conf.j2` (not duplicated), and
  enables `proxy` and `proxy_http` with `community.general.apache2_module` outside the RedHat
  family.
- `http_server` (infrastructure collection) has no TLS support. TLS is set up by the admin, either
  in Apache or in a proxy in front (the infrastructure collection has a `haproxy` role).

## Goals / Non-Goals

**Goals:** stop online password guessing, give users a logout, enforce HTTPS when the admin has
TLS. Keep each pack self-contained and keep the duplicated files identical.

**Non-Goals:**
- Sessions, cookies, CSRF tokens, LDAP, OIDC, MFA. The user scoped this to hardening only.
- Setting up TLS certificates.
- Shared throttling state across packs or across management hosts.

## Decisions

- **Throttle in `webui_auth.py`, per daemon, in memory.** Use a dict mapping each address to a
  deque of failure timestamps, guarded by a lock, pruned on access. The throttle check runs
  before the hash check, so a throttled client costs no scrypt work. The dict is capped
  (for example 10,000 addresses, oldest dropped) so it cannot grow without bound.
  - Alternative rejected: Apache `mod_evasive` or fail2ban. They are extra packages, have
    distribution differences, and fail2ban needs log parsing of a format we control anyway.
  - Accepted consequence: every daemon counts separately, so an attacker gets
    `max_failures × number of packs` attempts per window. With the defaults that is 50 per
    5 minutes for 5 daemons, which is still several orders of magnitude below an unthrottled
    run. This is documented.
- **No per-user lockout.** Locking a user name lets anyone lock out `admin`. Failures for one
  name are logged with their addresses, so an admin can act.
- **Client address:** if `request.remote_addr` is loopback and `X-Forwarded-For` is present, use
  its last entry. Otherwise use `remote_addr`. Only the last entry comes from Apache; earlier
  entries come from the client.
- **Settings in `users.yml`.** Add a `login:` mapping (`max_failures`, `failure_window`) next to
  `users:`. It is the only file that every pack role renders from shared variables, and the
  daemons already reload it on change. Missing or invalid values fall back to the defaults, with
  an error in the log, the same way bad user entries are handled today. `users.d` files cannot
  set `login:`.
- **Logout with sentinel credentials, chosen by testing in real browsers.** The "Log out" button
  calls `logout()` in `bluebanquise-webui.js`. It sends an `XMLHttpRequest` opened with the user
  name `logout` and the password `logout`, plus the header `X-BlueBanquise-Logout: 1`.
  `check_request()` recognizes the user `logout` before any other check. With the header it
  answers **200** (`{"message": "Logged out"}`, no data). Browsers keep the credentials of a
  request that succeeds, so the cached real credentials are replaced. The page then goes to
  `./`. Any request with the user `logout` and without the header gets 401 with
  `WWW-Authenticate`, which shows the login prompt. Neither is a failed login.
  - This was first designed as a `fetch()` with an explicit `Authorization` header answered by a
    401 without `WWW-Authenticate`. That does not work: a `fetch()` header never replaces the
    browser's cached credentials, and browsers only cache credentials after a success.
  - Checked with Chromium 158 (Playwright) and Firefox 161 (Selenium) against the real Slurm and
    operation pack apps on one origin. After Log out, no request carries the real user, and
    opening the other pack gets 401 with the prompt (Firefox shows its "This site is asking you to
    sign in" dialog). Safari/WebKit could not be installed behind this network's TLS proxy and
    is still to check.
  - Alternative rejected: a cookie-based session. That is a new authentication scheme, out of
    scope.
  - The button tooltip says to close the browser if the login window does not appear.
  - `logout` becomes a reserved user name: the role `assert` and `load_users()` both refuse it.
- **HTTPS redirect in Apache, per pack snippet**, rendered only when
  `bluebanquise_webui_https_only` is true:

  ```
  <If "%{HTTPS} != 'on' && %{HTTP:X-Forwarded-Proto} != 'https'">
    RedirectMatch permanent "^(<prefix>/.*)$" "https://%{HTTP_HOST}$1"
  </If>
  <If "%{HTTPS} == 'on' || %{HTTP:X-Forwarded-Proto} == 'https'">
    Header always set Strict-Transport-Security "max-age=31536000"
  </If>
  ```

  As implemented, `<Location "<prefix>">` holds an `<If>` with `Redirect permanent
  "https://%{HTTP_HOST}%{REQUEST_URI}"` (expression syntax, Apache 2.4.19 and later) and an
  `<Else>` with the HSTS header. `<Location>` sections of the main server also apply to virtual
  hosts, while `mod_rewrite` rules do not, so `mod_rewrite` is not used. Checked in containers
  with `configtest` and curl on Rocky 9 (Apache 2.4.62), AlmaLinux 10 (2.4.63), Ubuntu 24.04
  (2.4.58), Ubuntu 26.04 (2.4.66), Debian 13 and openSUSE Leap 16 (2.4.71):
  - HTTP requests get a 301 to HTTPS with path and query kept;
  - HTTPS and `X-Forwarded-Proto: https` requests are proxied, with HSTS;
  - other paths (including `<prefix>x`) are untouched;
  - with the option off, nothing changes.
  `mod_headers` is enabled through `apache2_module` outside RedHat when the option is on (RedHat
  loads it by default).
  - A client can send `X-Forwarded-Proto: https` over plain HTTP to skip the redirect. That only
    affects its own connection, so it is not a bypass of anyone else's protection.

## Risks / Trade-offs

- [A NAT or shared jump host puts many users behind one address] → One person's typos could
  throttle everyone behind it. The defaults (10 failures in 5 minutes) are generous, and both
  values are configurable.
- [Logout depends on browser behavior] → It is tested on the main browsers, and the page tells
  the user to close the browser if needed.
- [HSTS max-age pins HTTPS for a year] → HSTS is sent only when the admin opts into HTTPS only,
  and the README explains how to back out (serve HSTS with `max-age=0` first).
- [Throttle state is lost on restart] → Acceptable. A restart is rare and visible in the journal.
