# webui-api-explorer Specification

## Purpose

Lets operators browse and try the REST API of every WebUI pack from the cluster itself, even
without Internet access.

## Requirements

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

### Requirement: The explorer follows the WebUI theme
The API explorer SHALL use Swagger UI's dark theme when the WebUI is in dark mode (system theme
or moon/sun button) and its light theme otherwise, including when the theme is switched while the
page is open. Every text of the explorer, with its operations expanded, "Try it out" open, the
schemas and the Authorize dialog shown, SHALL meet WCAG AA contrast (4.5:1, or 3:1 for large
text) in both themes. The vendored Swagger UI files SHALL NOT be edited.

#### Scenario: Dark system theme
- **WHEN** an operator with a dark system theme opens the explorer
- **THEN** the API title, descriptions, parameters, responses, schemas and the Authorize dialog are light text on dark backgrounds, readable at WCAG AA

#### Scenario: Switching the theme on the page
- **WHEN** the operator presses the moon/sun button on the explorer
- **THEN** the explorer switches theme at once, without reloading the page or losing the expanded operations

#### Scenario: Light theme
- **WHEN** the explorer is shown in light mode
- **THEN** it keeps Swagger UI's light look, and the method labels and buttons that were under WCAG AA use darker shades of the same colors
