# Spec Delta

## MODIFIED Requirements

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
