# Tasks

## 1. Packs

- [ ] 1.1 `webui_auth.py`: local API tokens (format, `sha256` hashes, constant-time compare, end dates, `/api/` only, `local` mode only, 401 with `WWW-Authenticate: Bearer`, failures throttled), IdP token identity (`X-BlueBanquise-Auth: token`, user or `client:<id>`, groups, client header), client bindings in `access.yml`, `token <name>` helper. Verify with unit tests for every `webui-api-tokens` and client binding scenario, and the existing tests unchanged.

## 2. Roles and Apache

- [ ] 2.1 Users template renders `tokens`, access template renders client bindings, `webui_access_checks.yml` checks tokens (name, hash format, groups, date, unique names) and bindings (group or client); the shared Apache file accepts IdP tokens on the API when enabled (settings checked: JWKS URI, audience, client claim). Verify with `tests/test_webui_access_role.py` extended (rendered files, each failing check, both Apache variants).
- [ ] 2.2 Each `openapi.yaml` declares Bearer next to Basic; `check_openapi.py` checks it. Verify with `tests/test_check_openapi.py` and the contract check.
- [ ] 2.3 Access page and My access show clients and tokens (`client:`/`token:` names, client bindings, "who can" with clients). Verify with unit tests of the access routes and a browser check of the Access page.

## 3. Demo, lab and verification

- [ ] 3.1 Demo local token `demo-reader`; lab: Dex script client with cross-client audience, short token lifetime, a client binding; lab checks with `curl`: a client credentials token drains in its scope and nowhere else, a token for another audience and an expired token get 401, a token on a page gets no page, browser sessions unchanged. Verify all pass.
- [ ] 3.2 Documentation (federator README: API tokens in both modes, Keycloak, Entra ID and Dex client setup, `curl` examples; changelog), then full verification: unit tests on Python 3.13 and 3.9, flake8, yamllint, ansible-lint, OpenAPI and duplicated files checks, the browser checks in `local` mode and the lab checks. Verify all pass.
