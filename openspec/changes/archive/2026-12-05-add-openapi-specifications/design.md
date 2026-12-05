# Design

## Context

- Four pack daemons (Flask, served by waitress behind Apache under `/webui/<pack>/`). Their routes
  are declared as `@app.route('/api/...', methods=[...])`, and each route's level is in a dict of
  literal strings, `ROUTE_LEVELS`. Federator: 2 operations, operation: 10, slurm: 8, supervision:
  11 (one route has POST and DELETE).
- `GET /api/summary` and `GET /api/hosts/<host>/summary` follow the federator contract,
  version 1. The operation and slurm host summaries add fields (`power`, `drained`).
- Common behavior comes from `webui_auth.py`: 401 (with `WWW-Authenticate`), 403, 415 for
  non-JSON writes, 429 with `Retry-After`, and the `{"error": ...}` body. Write operations of
  operation and slurm answer 202 with `{job, url, message}`, or 409.
- `tests/` already sends requests to every daemon through Flask's test client (197 tests). CI
  runs lint on Python 3.13 and the tests on 3.9 and 3.13.
- Current tool versions: `openapi-spec-validator` 0.9.0 and `openapi-core` 0.23.1 need Python
  3.10 or later, `openapi-python-client` 0.30.0 needs 3.11 or later. `swagger-ui-dist` 5.36.0 is
  Apache-2.0.
- Only this repository changes: the PXE stack daemon (`bluebanquise/bluebanquise`) and the
  BlueBanquise documentation site are not touched.

## Goals / Non-Goals

**Goals:** accurate descriptions people can read and try and tools can generate clients from,
with drift caught in CI in both directions (code to description, description to responses).
Nothing new at run time apart from one route per pack and the explorer page.

**Non-Goals:**
- Any other repository: the PXE stack daemon and the BlueBanquise documentation site. The
  documentation option (rendering the descriptions in the docs) was dropped.
- Generating descriptions from code (apispec, flask-smorest) or validating requests at run time
  (connexion). Both would add dependencies to `bluebanquise-venv` and rewrite the route layer.
- Shipping generated clients.
- Describing the WebUI pages (`/`, `/hosts/...`, `/static/...`): only `/api/` is an API.

## Decisions

### Hand-written, one self-contained file per pack
`roles/<pack>/files/openapi.yaml`, OpenAPI 3.1, YAML, no external `$ref`. The role installs it
next to the daemon (`<lib_path>/openapi.yaml`, mode 0644). A pack stays self-contained, as the
README requires. Alternative rejected: one shared components file referenced by every pack. That
breaks self-containment and needs bundling.

- `info.version` is the role version (`bluebanquise_<pack>_role_version`). `info` also carries
  `x-bluebanquise-contract: 1` for packs serving the federator contract.
- `servers: [{url: ".."}]`. OpenAPI resolves a relative server URL against the document's own
  URL, so `/webui/slurm/api/openapi.yaml` gives `/webui/slurm/`, under any prefix or host name.
  Paths are written as the daemon sees them (`/api/...`).
- Security: one `basicAuth` scheme (`type: http, scheme: basic`), applied globally.
- `x-bluebanquise-level` on every operation. `operationId` is the Flask endpoint name
  (`get_hosts`, `post_drain`), so the checker can map one to the other, and generated client
  methods read naturally. When one function serves several methods, as supervision's
  `host_maintenance` (POST and DELETE), the `operationId` is `<endpoint>_<method>`
  (`host_maintenance_post`, `host_maintenance_delete`), so it stays unique. This was found while
  writing the descriptions.
- Shared components, written the same way in every pack: `Error`, the responses `Unauthorized`,
  `Forbidden`, `UnsupportedMediaType` (writes), `TooManyRequests` (with the `Retry-After`
  header), `NotFound`, and for job packs `JobStarted` and `Conflict`.
- **Federator contract schemas:** `FederatorSummary`, `FederatorHost` and `FederatorHostSummary`
  are byte-identical in every serving pack once normalized (parsed and dumped as sorted JSON).
  Pack additions use `allOf: [{$ref: FederatorHostSummary}, {properties: {drained: ...}}]`, so
  the shared part stays comparable. This is the "identical copies" policy applied to schema
  blocks rather than files, checked by the same CI job.

### Static contract check: `resources/workflow/check_openapi.py`
It reads each daemon with Python's `ast` module (nothing imported or run), collects
`@app.route('/api/...', methods=[...])` and `ROUTE_LEVELS`, and converts `<name>` to `{name}`.
It fails, printing `<pack>: <METHOD> <path>: <problem>`, on:
- an invalid OpenAPI 3.1 document (`openapi-spec-validator`) or an external `$ref`;
- a route or method not described, or described but not served;
- a missing, unknown or wrong `x-bluebanquise-level`;
- a missing, duplicated or non-snake_case `operationId`, or one that is not the endpoint name;
- federator schemas that differ between packs, or are missing in a pack serving the contract;
- a route or `ROUTE_LEVELS` written in a way it cannot read. That is always an error, never
  skipped, so the check cannot silently pass.

It runs in the CI lint job (Python 3.13), next to `check_duplicated_files.py`. The checker has its
own tests (small daemon and description fixtures, one per failure kind).

### Response validation in the unit tests
A fixture in `tests/conftest.py` wraps each pack's Flask test client. After every request under
`/api/`, it validates the response (status code, declared headers, body) against that pack's
description with `openapi-core`, and fails the test on any mismatch. It also records which
operations it validated. A session-end check fails if a described operation never got a
validated response, so a description cannot outrun the tests.

Requests that are expected to break the contract (the request schema is not validated) still get
their responses validated, which is the point: error answers are part of the contract.

As implemented, `load_pack()` sets each Flask app's `test_client_class`, so every existing test
validates its answers without being changed. The client skips, for reasons found while
implementing:
- requests matching no Flask route (Flask's own 404 and 405 answers);
- routes missing from the description (a test may add a fake one; the static check covers real
  routes);
- paths with `.` or `..` segments, which Apache resolves before proxying and `openapi-core`
  resolves differently from Flask;
- the Log out button's request, which is the same on every route.

Non-JSON answers (the YAML description, the 401 page) are described with `schema: {type:
string}`. `openapi-core` hands them over as bytes, so the tests register text decoders for
`application/yaml` and `text/html` (`extra_media_type_deserializers`). Describing them without a
schema was tried first: `openapi-python-client --fail-on-warning` refuses a media type without a
schema.
The coverage check only runs on a whole-suite run (`args_source == TESTPATHS`, no `-k` or `-m`),
so running a single file does not fail it.

`openapi-core` needs Python 3.10 or later, so on Python 3.9 the fixture uses the plain client and
the coverage check is skipped (`pytest.importorskip`). The 3.13 job enforces it. Alternative
rejected: pinning an old `openapi-core` that supports 3.9. That means old 3.1 support, and two
code paths.

### Serving the description
A new route `GET /api/openapi.yaml`, endpoint `get_openapi`, level `viewer`, in every pack.
It sends the installed file with `Content-Type: application/yaml` (RFC 9512), read at each
request (no restart needed after an upgrade). The route is described in the document itself.

### API explorer in the federator (option C)
- Swagger UI 5.36.0, vendored in `bluebanquise_federator/files/webui/static/swagger-ui/`:
  `swagger-ui-bundle.js`, `swagger-ui.css`, `LICENSE`, and a `VERSION` file naming the release
  and the npm tarball checksum. About 1.6 MB, not a duplicated file. The README explains how to
  update it.
- Page `GET /api-docs` (endpoint `api_docs_page`, level `viewer`), linked from the federator
  menu (`pack_menu`). Template `api_docs.html` extends `webui_base.html`. The init code is in an
  external static file (`bluebanquise-api-docs.js`), keeping the WebUI rule that no data goes
  inside `<script>`.
- The pack list is built from `bluebanquise_webui_packs` (already in the federator settings):
  `../<name>/api/openapi.yaml`, plus the federator's own. As implemented, it is a select in the
  page that re-creates Swagger UI with the chosen description (`?pack=<name>` in the address)
  instead of Swagger UI's `urls`. `urls` needs the "standalone preset", one more vendored file,
  and the select keeps a stopped pack's error separate. Requests are same-origin, so the
  browser adds its cached WebUI login. Swagger UI's own "Authorize" is not needed.
- The vendored files are about 2.0 MB (bundle 1.8 MB, CSS 0.2 MB, three license files), not the
  1.6 MB first estimated.
- `validatorUrl: null`. Otherwise Swagger UI sends every description to `validator.swagger.io`,
  which is an external request (it breaks offline use and leaks the API).
- Writes from "Try it out" are sent as JSON by Swagger UI, so they pass the JSON-only rule.
  Levels, throttling and AUDIT lines apply as for any client.

### Client generation smoke test
In the CI lint job: `openapi-python-client generate --path <file> --fail-on-warning` for each
pack, into a temporary folder, discarded. Its config maps `application/yaml` to `text/plain`
(`content_type_overrides`): the generator does not support YAML answers, and `GET
/api/openapi.yaml` is text for a client. It catches constructs that are valid OpenAPI but
unusable by generators. Nothing is published.

## Risks / Trade-offs

- [Hand-written descriptions take effort, about 30 operations] → Response validation plus the
  coverage check make wrong or missing parts fail fast, and the endpoint name doubles as the
  `operationId`.
- [Test-only validation misses responses the tests never produce] → The coverage check requires
  at least one validated response per operation. Status codes not exercised are only reviewed.
- [Swagger UI is a large third-party bundle served to admins] → It comes from the official npm
  tarball, checksum recorded, served same-origin only behind the WebUI login. Update it with
  each Swagger UI security release, as the README procedure says.
- [The vendored bundle makes the federator role about 1.6 MB larger] → Acceptable. It is the cost
  of working offline.

## Migration Plan

Additive. Upgrading a pack installs `openapi.yaml` and gains the route. The federator gains the
page. Rollback is the previous role version.
