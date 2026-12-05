# Tasks

## 1. Contract check tooling

- [ ] 1.1 Add `tests/requirements-openapi.txt` (`openapi-spec-validator>=0.9,<1`, `openapi-core>=0.23,<0.24`, `openapi-python-client>=0.30,<0.31`). Verify it installs in a Python 3.13 venv.
- [ ] 1.2 Write `resources/workflow/check_openapi.py` as in design.md: ast reading of routes and `ROUTE_LEVELS`, OpenAPI 3.1 validation, no external `$ref`, route, method, level and `operationId` comparison, federator schema identity, and hard errors on unreadable code. Verify `flake8` passes, and running it now fails with "no openapi.yaml" for each pack.
- [ ] 1.3 Add `tests/test_check_openapi.py`: one small fixture daemon and description per failure kind (missing route, extra route, wrong level, bad operationId, differing federator schema, external `$ref`, unreadable `ROUTE_LEVELS`), plus a passing one. Verify each case gives its own message and exit code.

## 2. Pack descriptions

- [ ] 2.1 Write `bluebanquise_federator/files/openapi.yaml` (2 operations, plus `get_openapi`): `servers: [{url: ".."}]`, `basicAuth`, shared error responses, `x-bluebanquise-level`. Verify that `check_openapi.py` reports no problem for the federator.
- [ ] 2.2 Write `bluebanquise_slurm/files/openapi.yaml` (8 operations plus `get_openapi`), including the federator contract schemas and the `drained` extension (`allOf`), and the 202, 409 and 415 answers of drain and resume. Verify that the check reports no problem for slurm.
- [ ] 2.3 Write `bluebanquise_operation/files/openapi.yaml` (10 operations plus `get_openapi`), with the same federator schemas (the `power` extension), the console offsets and the job log. Verify that the check reports no problem for operation, and that the federator schemas are identical to slurm's.
- [ ] 2.4 Write `bluebanquise_supervision/files/openapi.yaml` (11 operations plus `get_openapi`), with the same federator schemas, events, probe jobs, acknowledge, maintenance POST and DELETE, and notes. Verify that `check_openapi.py` passes for all four packs.

## 3. Serving the descriptions

- [ ] 3.1 Add the `get_openapi` route (`GET /api/openapi.yaml`, level `viewer`, `application/yaml`, file read at each request) to the four daemons. Each role installs `files/openapi.yaml` to `<lib_path>/openapi.yaml`, mode 0644, and gives its path in the settings. Verify with unit tests: 200 and YAML for a viewer, 401 without login, and the served file parses with relative `servers`.
- [ ] 3.2 Point each pack README "REST API" section to `GET /api/openapi.yaml` and the explorer, and add a variable row if one is added. Verify the README links resolve.

## 4. Response validation

- [ ] 4.1 Add the validating client fixture to `tests/conftest.py` (openapi-core, Python 3.10 and later; plain client on 3.9), used by every pack test, with a session-end check that every described operation got at least one validated response. Verify on Python 3.13 that a renamed response field in a scratch copy fails a test, and that removing all tests of one operation fails the coverage check.
- [ ] 4.2 Run the full suite on Python 3.13. Fix descriptions (or bugs found in daemons, with a test) until it passes. Add tests for operations not yet exercised (federator `GET /api/hosts/{hostname}`, supervision events, notes, maintenance DELETE...) so the coverage check passes. Verify the full suite passes on 3.9 and 3.13.

## 5. API explorer in the federator

- [ ] 5.1 Vendor Swagger UI 5.36.0 from the npm tarball (`swagger-ui-bundle.js`, `swagger-ui.css`, `LICENSE`, `VERSION` with the tarball sha512) into `bluebanquise_federator/files/webui/static/swagger-ui/`, and document the update procedure in the federator README. Verify the recorded checksum matches the tarball.
- [ ] 5.2 Add the `api_docs_page` route (`GET /api-docs`, level `viewer`), the `api_docs.html` template, `bluebanquise-api-docs.js` (urls from the packs menu plus the federator, `validatorUrl: null`), and a menu entry. Verify with unit tests: 200 for a viewer, the page lists every configured pack, and no URL outside the origin appears in the page or the init script.
- [ ] 5.3 Check in Chromium and Firefox against the real pack apps on one origin (as for the logout check). All four descriptions render. "Try it out" on `GET /api/hosts` works as operator, and `POST /api/drain` as viewer gets 403. Stopping one pack only marks that pack in error. No request leaves the origin (browser network log). Record the results in the federator README.

## 6. CI

- [ ] 6.1 Add to the CI lint job: install `tests/requirements-openapi.txt`, run `python3 resources/workflow/check_openapi.py`, and run `openapi-python-client generate --fail-on-warning` for each pack into a temporary folder. Install it in the 3.13 unit tests job too. Verify with `actionlint` and `zizmor`, and by running each step locally.
- [ ] 6.2 Prove the gates fail locally: an undescribed route, a wrong level, a differing federator schema, and a renamed response field each fail their own step. Then (after the user approves the push) verify a green run on the fork.

## 7. Documentation repository

- [ ] 7.1 In a clone of `bluebanquise/documentation`, on a new branch: add `sphinxcontrib-redoc`, a fetch script that downloads the four `openapi.yaml` files from a pinned git ref (variable), and a "WebUI REST API" page with one Redoc view per pack. Verify `make html` builds and the pages render the descriptions. Pushing or opening a pull request waits for the user's approval.

## Workflow follow-up

- Propose the PXE stack daemon description as a separate change in `bluebanquise/bluebanquise`, with the same layout and checks.
- Archive this change once implemented and verified.
