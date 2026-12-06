# webui-api-tokens Specification

## Purpose

Gives scripts and tools their own identity on the REST API, with tokens that expire and only the
permissions their bindings give, instead of a person's password.

## Requirements

### Requirement: Bearer tokens on the REST API only
The packs SHALL accept `Authorization: Bearer <token>` on their `/api/` routes only. A token SHALL
give no access to any other route (pages, static files).

#### Scenario: Token on a page
- **WHEN** a script sends a valid token to `/webui/slurm/`
- **THEN** it is not served the page: 401 in `local` mode, the identity provider's login in `oidc` mode

### Requirement: Identity provider tokens
In `oidc` mode, when API tokens are enabled, an access token issued by the identity provider SHALL
be accepted only when its signature checks with the identity provider's published keys, and its
issuer, audience and expiry are right. A browser session SHALL keep working on the same routes.

#### Scenario: Token for another service
- **WHEN** a script sends a token of the identity provider whose audience is not the WebUI's
- **THEN** it gets 401

#### Scenario: Expired token
- **WHEN** a script sends a token past its expiry
- **THEN** it gets 401

### Requirement: Local API tokens
In `local` mode, the administrator SHALL be able to declare API tokens in the inventory, each with
a name, groups and an optional end date, stored only as hashes. A token SHALL work until the end of
its last day (UTC) and SHALL stop working as soon as it is removed, without a restart. A helper
SHALL print a new token and its hash.

#### Scenario: Backup script
- **WHEN** token `backup` has groups `[readers]`, bound to `viewer`, and a script sends it to `GET /api/summary`
- **THEN** the script gets the summary, and its drain requests get 403

#### Scenario: Removed token
- **WHEN** token `backup` is removed from the inventory and one pack role is run
- **THEN** the next request with it gets 401 in every pack

### Requirement: Wrong tokens fail closed
An unknown, malformed or expired local token SHALL get 401 and count as a failed login of the
client address. A token SHALL never be compared in a way whose time depends on how much of it is
right.

#### Scenario: Guessing tokens
- **WHEN** an address sends 10 wrong tokens within 5 minutes
- **THEN** its next request gets 429

### Requirement: Machine identity in audit and My access
A request authenticated by a token SHALL be named `client:<id>` (identity provider client) or
`token:<name>` (local token), unless the identity provider gives a user name, in AUDIT lines and in
My access.

#### Scenario: Drain by a script
- **WHEN** local token `drainer` drains `c001`
- **THEN** the AUDIT line names user `token:drainer`
