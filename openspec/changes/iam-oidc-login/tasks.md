# Tasks

## 1. Unix sockets (both modes)

- [x] 1.1 Every daemon serves on its Unix socket from the settings (`api_socket`, mode 0660, `url_prefix` kept); `webui_auth.client_address()` treats a socket client (`localhost`) like a loopback one. Verify with unit tests: `main()` calls waitress with the socket and no port, throttling counts the last `X-Forwarded-For` entry of a socket request.
- [x] 1.2 Every role: `bluebanquise-webui-proxy` group with the Apache user (per OS) and the daemon user, tmpfiles entry for `/run/bluebanquise-webui` (3770), `ReadWritePaths` in the services, settings with the socket, Apache files proxying to the socket; `_api_port` and `_api_bind` removed from defaults, settings and READMEs. Verify with ansible-lint, the duplicated files check, and a test rendering every pack's Apache file and service from the role templates.

## 2. Identity per mode in the packs

- [x] 2.1 `webui_auth.py`: mode from the settings (`start(..., auth=...)`), identity from the Apache headers in `oidc` mode (`X-BlueBanquise-Auth: oidc`), Basic on the emergency listener (`local`) with the warning once per user and pack every 10 minutes, 401 otherwise; the request's mode given to pages (`data-auth`). Verify with unit tests for each `webui-oidc-login` identity scenario and each `webui-emergency-access` pack-side scenario, and the existing tests unchanged in `local` mode.

## 3. Apache and role settings

- [ ] 3.1 New duplicated template `webui_access.conf.j2` (header removal, OIDC settings, protected `/webui/`, 401 for API calls, logged-out exception, emergency listener), rendered by every role; the package and the modules installed and enabled in `oidc` mode; the settings checked (`webui-oidc-login`, HTTPS only unless the lab opt-out). Verify with `tests/test_webui_access_role.py` extended (rendered file for each mode, each failing check) and `apachectl configtest` of the rendered files in the lab container.

## 4. Pages

- [ ] 4.1 Shared JS and `webui_base.html`: Log out and Switch user through the IdP logout in `oidc` mode, "Your session ended" with a Log in link on a 401 from Apache, the cluster list with links only in `oidc` mode. Verify with the browser checks of 5.2, and the existing browser checks unchanged in `local` mode.

## 5. Lab and verification

- [ ] 5.1 `webui_demo.py --sockets DIR --auth oidc|local`; `resources/workflow/oidc_lab/` (glauth, Dex, Debian Apache container, rendered Apache files, start and stop script, README). Verify the lab starts, `apachectl configtest` passes, and a scripted Dex login reaches the cluster overview.
- [ ] 5.2 Browser checks in the lab (Chromium): login through Dex, groups from LDAP giving the bindings' access, forged identity headers ignored, idle session ending with the session-ended message on the next API call, Log out ending the IdP session, Switch user, cluster list links only, emergency listener with a local user from inside the pod and refusing on the normal address, local users refused on the normal address. Verify all pass.
- [ ] 5.3 Documentation: federator README (oidc mode, IdP client setup for Keycloak and Entra ID, Dex for LDAP-only sites, emergency access through SSH, migration), changelog. Then full verification: unit tests on Python 3.13 and 3.9, flake8, yamllint, ansible-lint, OpenAPI and duplicated files checks, the earlier browser checks in `local` mode. Verify all pass.
