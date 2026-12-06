# pack-openapi-contracts Specification

## Purpose

Gives each WebUI pack a machine-readable OpenAPI description of its REST API that people, tools
and client generators can rely on, and keeps it identical to what the daemon really does.

## Requirements

### Requirement: Each pack ships an OpenAPI 3.1 description
Each pack SHALL ship one OpenAPI 3.1 document describing its REST API, installed with the pack.
It SHALL be one self-contained file: every `$ref` points inside it.

#### Scenario: Valid document
- **WHEN** CI validates the description of each pack
- **THEN** each one is a valid OpenAPI 3.1 document with no external `$ref`

### Requirement: Every API route is described, and only those
The description SHALL describe each route and method the daemon serves under `/api/`, and no
other. Each operation SHALL have a unique snake_case `operationId`.

#### Scenario: Route added without its description
- **WHEN** a pack daemon gains `GET /api/hosts/<host>/history` and its description does not
- **THEN** the CI contract check fails, naming the pack, route and method

#### Scenario: Description of a removed route
- **WHEN** the description lists an operation the daemon does not serve
- **THEN** the CI contract check fails

### Requirement: Common behavior is described
Every operation SHALL declare Basic and Bearer authentication and the answers the packs give to
any request: 401, 403, 429 with `Retry-After`, and for write operations 415. Errors SHALL use the
shared `{"error": "<message>"}` body. Operations that start a job SHALL describe their 202 answer
with the job id and URL, and their 409 answer.

#### Scenario: Client handles throttling
- **WHEN** a client generated from the description gets a 429
- **THEN** the description told it the body and the `Retry-After` header

#### Scenario: Client with a token
- **WHEN** a client is generated from the description
- **THEN** it can authenticate with a Bearer token as well as with Basic credentials

### Requirement: Responses match the description
For every response the unit tests get from a pack daemon, its status code, headers declared in
the description, and JSON body SHALL validate against the description.

#### Scenario: Field renamed in a response
- **WHEN** `GET /api/hosts` renames `slurm_state` to `slurmState` and the description is not updated
- **THEN** the unit tests fail with a schema validation error naming the field

#### Scenario: Undocumented status code
- **WHEN** an operation answers a status code its description does not list
- **THEN** the unit tests fail

### Requirement: The federator contract is identical in every pack
The packs serving `GET /api/summary` and `GET /api/hosts/<host>/summary` SHALL describe them with
identical schemas. The contract version SHALL be given by `x-bluebanquise-contract` in `info`.

#### Scenario: One pack extends its summary alone
- **WHEN** the summary schema of the slurm pack differs from the one of the supervision pack
- **THEN** the CI contract check fails, naming both packs

### Requirement: Each pack serves its description
`GET /api/openapi.yaml` SHALL return the installed description as YAML to any authenticated user
(viewer level). Its `servers` URL SHALL be relative (`..`), so it resolves to the pack prefix
under any URL prefix and host name.

#### Scenario: Description downloaded
- **WHEN** a viewer requests `GET /webui/slurm/api/openapi.yaml`
- **THEN** the pack answers 200 with the YAML document, and its operations resolve to `/webui/slurm/api/...`

#### Scenario: Without login
- **WHEN** the request has no credentials
- **THEN** the pack answers 401, as for any route

### Requirement: Descriptions can generate clients
CI SHALL generate a Python client from each description and fail if generation fails or reports
warnings about unsupported constructs.

#### Scenario: Construct a generator cannot handle
- **WHEN** a description uses a schema construct the client generator rejects
- **THEN** the CI step fails, naming the pack

### Requirement: Access permissions are described
Each operation SHALL carry `x-bluebanquise-permission`, equal to the permission the daemon gives
its route.

#### Scenario: Permission changed in the daemon only
- **WHEN** `post_drain` needs `operation.power` in the daemon and stays `slurm.drain` in the description
- **THEN** the CI contract check fails

#### Scenario: Missing permission
- **WHEN** an operation of the description has no `x-bluebanquise-permission`
- **THEN** the CI contract check fails
