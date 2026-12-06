# Spec Delta

## MODIFIED Requirements

### Requirement: Every request is authenticated against the WebUI users
Every pack request SHALL be authenticated. In `local` mode, and on the emergency listener, it SHALL
need HTTP Basic credentials of a user from `users.yml` or `users.d/*.yml`, or on an API route in
`local` mode a local API token: a missing user, an unknown user or a wrong password SHALL get 401
with realm `BlueBanquise`. In `oidc` mode, on the normal address, it SHALL need an identity
provider session or, on an API route when enabled, an identity provider token, checked by Apache.

#### Scenario: Wrong password
- **WHEN** a known user sends a wrong password in `local` mode
- **THEN** the pack answers 401 with `WWW-Authenticate: Basic realm="BlueBanquise"`

#### Scenario: Even from localhost
- **WHEN** a request without credentials reaches a pack in `local` mode
- **THEN** the pack answers 401

#### Scenario: No identity from Apache
- **WHEN** a request reaches a pack in `oidc` mode without the identity Apache adds
- **THEN** the pack answers 401

#### Scenario: Local token
- **WHEN** a script sends a valid local API token to an API route in `local` mode
- **THEN** the pack serves it with the permissions of the token's bindings
