# federator-fake-pack Specification

## Purpose

Gives federator tests a pack whose answers they control, so they can show a pack with old data,
an unknown contract version or a hung daemon without deploying the real packs.

## Requirements

### Requirement: Answers the summary contract from a JSON file
The fake pack SHALL answer `GET <prefix>/api/summary` with the `summary` value of its answers
file. It SHALL answer `GET <prefix>/api/hosts/<host>/summary` with that host's entry under
`hosts`. The file SHALL be read again for every request.

#### Scenario: Cluster summary
- **WHEN** the answers file has a `summary` object and a client sends `GET /webui/fake/api/summary` with credentials
- **THEN** the pack answers 200 with that object as JSON

#### Scenario: Answers changed during a test
- **WHEN** a test rewrites the answers file between two requests
- **THEN** the second request gets the new content without a restart

#### Scenario: Host not in the file
- **WHEN** a client requests the summary of a host missing from `hosts`
- **THEN** the pack answers 404 with a JSON `error` field

### Requirement: Behaves like a real pack without credentials
The fake pack SHALL answer 401 with `WWW-Authenticate: Basic realm="BlueBanquise"` to any request
without an `Authorization` header. It SHALL accept any user and password.

#### Scenario: Anonymous request
- **WHEN** a request has no `Authorization` header
- **THEN** the pack answers 401 with the BlueBanquise realm

### Requirement: Keeps test data fresh
An `as_of` value of `"now"`, at any depth of the answers, SHALL be replaced by the current Unix
time.

#### Scenario: Fresh data
- **WHEN** the answers file sets `"as_of": "now"`
- **THEN** the answer carries the current time as an integer

### Requirement: Local test use only
The fake pack SHALL listen on 127.0.0.1 only, on the port and prefix given on its command line.
Its header SHALL warn that it must never be installed on a real cluster.

#### Scenario: Started for a test
- **WHEN** it runs as `python3 webui_fake_pack.py 8099 /webui/fake answers.json`
- **THEN** it listens on 127.0.0.1:8099 and serves only paths under `/webui/fake`
