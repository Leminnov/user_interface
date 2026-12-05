# pack-input-validation Specification

## Purpose

Records the input rules the WebUI packs enforce before anything reaches Slurm, a BMC or the file
system, so they can be tested and cannot regress silently.

## Requirements

### Requirement: Every request is authenticated against the WebUI users
Every pack request SHALL need HTTP Basic credentials of a user from `users.yml` or `users.d/*.yml`.
A missing user, an unknown user or a wrong password SHALL get 401 with realm `BlueBanquise`.

#### Scenario: Wrong password
- **WHEN** a known user sends a wrong password
- **THEN** the pack answers 401 with `WWW-Authenticate: Basic realm="BlueBanquise"`

#### Scenario: Even from localhost
- **WHEN** a request without credentials comes from 127.0.0.1
- **THEN** the pack answers 401

### Requirement: users.d cannot replace users.yml users
A user defined in `users.yml` SHALL NOT be replaced by a `users.d` file. A user entry without a
`password_hash` or with a role other than viewer, operator or admin SHALL be ignored.

#### Scenario: Service account shadows an admin
- **WHEN** `users.d/x.yml` defines a user already in `users.yml`
- **THEN** the `users.yml` entry is kept and the duplicate is ignored

#### Scenario: Unknown role
- **WHEN** a user has role `root`
- **THEN** that user cannot log in

### Requirement: Routes enforce their minimum level
A route SHALL be refused with 403 when the user's level is below the level the pack's
`ROUTE_LEVELS` gives it. A route missing from `ROUTE_LEVELS` SHALL be refused to every user.

#### Scenario: Viewer drains a node
- **WHEN** a viewer sends `POST /api/drain`
- **THEN** the pack answers 403 and writes an AUDIT line with result `refused`

#### Scenario: Route without a level
- **WHEN** a route exists but has no `ROUTE_LEVELS` entry
- **THEN** even an admin gets 403

### Requirement: Write requests must be JSON
POST, PUT, PATCH and DELETE requests without a JSON content type SHALL be refused with 415 after
authentication.

#### Scenario: Form post from another site
- **WHEN** an authenticated `POST` arrives as `application/x-www-form-urlencoded`
- **THEN** the pack answers 415 and performs no action

### Requirement: Nodesets are bounded and known
A `hosts` nodeset SHALL contain only letters, digits, `_ . - [ ] ,`, be at most 1000 characters,
and expand to no more hosts than the pack knows. Every host in it SHALL be known to the pack.
Otherwise the request SHALL get 400 before any expansion.

#### Scenario: Huge range
- **WHEN** a request sends `hosts: "c[1-100000000]"`
- **THEN** the pack answers 400 without expanding the range

#### Scenario: Group or wildcard syntax
- **WHEN** a request sends `hosts: "@compute"` or `"c*"`
- **THEN** the pack answers 400

#### Scenario: Unknown node
- **WHEN** the nodeset contains a host the pack does not know
- **THEN** the pack answers 400 naming the unknown hosts

### Requirement: Slurm reasons are one safe line
A drain reason SHALL be 1 to 200 characters in total, including the `[<user>] ` prefix the pack
adds. It SHALL NOT start with `-` and SHALL contain no control character or line or paragraph
separator. The API and the root-owned node wrapper SHALL both enforce this.

#### Scenario: Option injection
- **WHEN** the reason is `--help`
- **THEN** the API answers 400, and the wrapper exits 1 if called directly

#### Scenario: New line in the reason
- **WHEN** the reason contains `\n`
- **THEN** it is refused

### Requirement: The node wrapper acts only on Slurm nodes
The Slurm node wrapper SHALL accept only `status`, `drain <node> <reason>` and `resume <node>`.
`<node>` SHALL be a node listed by `sinfo`. It SHALL call Slurm with an argument list, never
through a shell.

#### Scenario: Unknown subcommand
- **WHEN** the wrapper is called with `delete c001`
- **THEN** it exits 2 and runs no Slurm command

#### Scenario: Node not in sinfo
- **WHEN** `drain` names a node missing from `sinfo`
- **THEN** it exits 1 and runs no `scontrol`

### Requirement: Job ids are UUIDs before any file access
A job id from a URL SHALL be a canonical UUID before it is used to build a path. Any other value
SHALL get 404.

#### Scenario: Path traversal
- **WHEN** a client requests `GET /api/jobs/..%2F..%2Fetc%2Fpasswd`
- **THEN** the pack answers 404 and reads no file

### Requirement: Audit lines cannot be forged
Each AUDIT line SHALL be one line, with every value JSON-quoted, and SHALL be cut at 8000
characters.

#### Scenario: New line in a user-supplied value
- **WHEN** an audited message contains `\nAUDIT user="admin"`
- **THEN** the output is a single line with the new line escaped
