# Proposal

## Why

The four WebUI packs expose about 30 REST operations, documented only in the "REST API" sections
of their READMEs. Nothing machine-readable describes them. So operators cannot browse or try
the API, tools cannot generate a client (the future Automation pack, announced by the
`X-BlueBanquise-Job` header, will need one), and nothing notices when a route, an access level or
a response body changes. The packs also share a federator contract (`GET /api/summary`,
`GET /api/hosts/<host>/summary`) whose copies must stay identical, and no check enforces that.

## What Changes

- Each pack ships an OpenAPI 3.1 description of its REST API, `roles/<pack>/files/openapi.yaml`,
  installed with the pack. It covers every `/api/` route, the request and response schemas, the
  shared error body, the 202 job pattern, Basic authentication, and the access level of each
  operation (`x-bluebanquise-level`).
- Each pack serves its own description at `GET /api/openapi.yaml`, viewer level. A relative
  `servers` URL makes it valid under any URL prefix or host name.
- The federator hosts one API explorer page (vendored Swagger UI, no Internet access needed),
  listing the description of every pack of `bluebanquise_webui_packs`, with "Try it out" using
  the browser's WebUI login.
- The descriptions stay true, checked two ways:
  - a static CI check compares each description with its daemon source (routes, methods,
    `ROUTE_LEVELS`) and checks that the federator contract schemas are identical in every pack;
  - the unit tests validate the real responses of the daemons against the descriptions.
- CI validates every description as OpenAPI 3.1, and generates a Python client from each one as
  a smoke test. No client is shipped.
- The BlueBanquise documentation (separate `bluebanquise/documentation` repository) gets an API
  reference page rendering the same files.
- Out of scope: the PXE stack daemon of `bluebanquise/bluebanquise` (a separate change there),
  generating descriptions from code, validating requests against the description at run time.

## Capabilities

### New Capabilities
- `pack-openapi-contracts`: the OpenAPI description of each pack, how it is served, and the
  checks that keep it identical to the daemon's behavior.
- `webui-api-explorer`: browsing and trying the pack APIs, in the federator and in the
  BlueBanquise documentation.

### Modified Capabilities
<!-- None: no spec exists yet in openspec/specs/. -->

## Impact

- All four pack roles: a new `files/openapi.yaml` installed next to the daemon, one new route
  (`get_openapi` in `ROUTE_LEVELS`), README "REST API" sections pointing to the description.
- `bluebanquise_federator`: a new page and route, and the vendored Swagger UI files
  (`swagger-ui-bundle.js`, `swagger-ui.css` and their license, about 1.6 MB).
- `resources/workflow/`: a new `check_openapi.py`. `tests/`: response validation. CI: new steps.
  Test and CI tools only (`openapi-spec-validator`, `openapi-core`, `openapi-python-client`):
  nothing new in `bluebanquise-venv` or in the daemons.
- `bluebanquise/documentation`: a new page and Sphinx extension (cross-repository).
- No API behavior changes, apart from the new routes.
