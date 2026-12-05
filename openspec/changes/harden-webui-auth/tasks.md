# Tasks

Every edit to a duplicated file (`webui_auth.py`, `webui_base.html`, `bluebanquise-webui.js`,
`webui_users.yml.j2`) is made in all four packs. Verify with
`python3 resources/workflow/check_duplicated_files.py` after each group.

## 1. Shared settings

- [x] 1.1 Add `login:` (`max_failures`, `failure_window`) to `templates/webui_users.yml.j2`, from `bluebanquise_webui_login_max_failures` (default 10) and `bluebanquise_webui_login_failure_window` (default 300). In every pack role, extend the users `assert`: positive integers, and `logout` is a reserved name. Verify with `ansible-playbook --check` on a test inventory: valid values render, and a value of 0 or a user named `logout` fails.
- [x] 1.2 In `webui_auth.py`, read `login:` from `users.yml` only (ignore it in `users.d`), fall back to the defaults with a logged error, and refuse a `logout` user in `load_users()`. Verify with unit tests in `tests/test_webui_auth.py`.

## 2. Login throttling

- [x] 2.1 Add `client_address()` (last `X-Forwarded-For` entry only behind loopback) and the per-address failure store (lock, sliding window, size cap). Verify with unit tests: a spoofed first entry is ignored, a non-loopback peer ignores the header, and the cap drops the oldest entries.
- [x] 2.2 In `check_request()`, answer 429 with `Retry-After` before any hash check when an address is throttled. Record failures, and log one warning when an address becomes throttled, plus a log line for per-user failures. Verify with unit tests: the 11th failure gets 429 with no call to `check_password_hash` (spy), the window expires, other addresses are unaffected, and there is no per-user lockout.

## 3. Logout

- [x] 3.1 In `check_request()`, answer user `logout` with the `X-BlueBanquise-Logout` header with 200 and no data, and any other `logout` request with a 401 and the login prompt, without recording a failure. Verify with unit tests: no `WWW-Authenticate` header on the button request, a prompt on the next page, and 20 logouts do not throttle.
- [ ] 3.2 Add a "Log out" button in the Session block of `webui_base.html`, and `logout()` in `bluebanquise-webui.js` (an XMLHttpRequest with the `logout` sentinel credentials, answered 200, then navigate to `./`), with the "close the browser" hint. Verify by hand behind Apache on Firefox, Chromium and Safari: after logout, opening another pack prompts for credentials. Record the results in the README.

## 4. HTTPS only

- [x] 4.1 Add the redirect and HSTS block to every `bluebanquise-webui-<pack>.conf.j2` when `bluebanquise_webui_https_only` is true. Enable `headers` with `apache2_module` outside RedHat. Verify `apachectl configtest` on each supported OS, and with curl: HTTP gives 301 to HTTPS, `X-Forwarded-Proto: https` gives no redirect, and HTTPS responses carry HSTS. Switch to `mod_rewrite` if `RedirectMatch` cannot expand the host.
- [x] 4.2 Add a `debug` warning task to every pack role when the setting is false. Verify that the play output shows it and the play does not fail.

## 5. Documentation

- [x] 5.1 Document the three shared variables, throttling (counted per daemon), logout limits, the HTTPS prerequisites and the HSTS back-out procedure, in each pack README Variables and Security section and in `collections/management/README.md`. Verify that the duplicated files check and the docs commands pass.

## 6. Integration

- [ ] 6.1 Run lint, the duplicated files check and pytest. Verify all pass. Then, on a test management host, log in, fail 10 times from one client and get 429, log out, and enable HTTPS only.
