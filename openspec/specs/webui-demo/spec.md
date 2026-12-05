# webui-demo Specification

## Purpose

Lets anyone evaluate the WebUI locally, with one command, on demo data that keeps showing the
intended states for as long as the demo runs.

## Requirements

### Requirement: One-command local demo
`python3 resources/workflow/webui_demo.py`, run from the repository root, SHALL serve the four
WebUI packs on one local address, with demo users (admin, operator, viewer) and demo hosts in
various states.

#### Scenario: Start
- **WHEN** the command runs
- **THEN** it prints the address and the users, and http://127.0.0.1:8180/ opens the cluster overview after login

### Requirement: Demo data stays current
While the demo runs, its data SHALL never be shown as old: the times the data was read SHALL be
updated more often than the pages' staleness limits. Host states SHALL NOT change.

#### Scenario: Demo running for ten minutes
- **WHEN** the demo has run for ten minutes
- **THEN** the overview, the Slurm map and the operation map show the demo states in color, not "old data"

### Requirement: Demo actions are kept
Refreshing the demo data SHALL NOT undo what users did through the pages: maintenance, notes,
acknowledgements and requested jobs.

#### Scenario: Maintenance started from the page
- **WHEN** an operator starts a maintenance on c001 during the demo
- **THEN** c001 stays in maintenance after the next data refresh

### Requirement: Frozen data on request
With `--frozen`, the demo SHALL write its data once and never update it.

#### Scenario: Showing old data
- **WHEN** the demo runs with --frozen for five minutes
- **THEN** the Slurm and operation data are shown as old data
