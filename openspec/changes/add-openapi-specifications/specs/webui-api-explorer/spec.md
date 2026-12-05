# Spec Delta

## Purpose

Lets operators browse and try the REST API of every WebUI pack from the cluster itself, even
without Internet access, and lets anyone read the same reference in the BlueBanquise
documentation.

## ADDED Requirements

### Requirement: The federator hosts an API explorer
The federator SHALL serve an API explorer page listing the OpenAPI description of each pack of
`bluebanquise_webui_packs` that serves one, read from that pack's `GET /api/openapi.yaml`. The page
SHALL be reachable from the WebUI menu and SHALL need viewer level.

#### Scenario: Browsing the slurm API
- **WHEN** a viewer opens the API explorer and selects the slurm pack
- **THEN** the page shows every slurm operation with its schemas, levels and examples

#### Scenario: A pack is stopped
- **WHEN** the operation pack daemon is stopped
- **THEN** the explorer shows an error for that pack only, and the other packs stay browsable

### Requirement: The explorer works offline
The explorer SHALL load all of its files from the federator. It SHALL make no request outside
the cluster's WebUI address.

#### Scenario: Air-gapped management host
- **WHEN** the browser has no Internet access
- **THEN** the explorer loads and shows every pack description

### Requirement: Trying an operation uses the WebUI login and levels
Requests sent from the explorer SHALL go to the pack on the same origin with the browser's WebUI
login, and SHALL get the same answers as any client: levels, JSON-only writes and throttling apply.

#### Scenario: Viewer tries a drain
- **WHEN** a viewer uses "Try it out" on `POST /api/drain`
- **THEN** the pack answers 403, and writes an AUDIT line with result `refused`

#### Scenario: Operator tries a host read
- **WHEN** an operator uses "Try it out" on `GET /api/hosts/c001`
- **THEN** the explorer shows the pack's real answer

### Requirement: The documentation renders the same descriptions
The BlueBanquise documentation SHALL have an API reference built from the `openapi.yaml` files of
the packs, at the version of the collection it documents, not from a hand-written copy.

#### Scenario: Description changed
- **WHEN** a pack description changes and the documentation is rebuilt against the new collection
- **THEN** the API reference shows the change, with no manual edit of the documentation
