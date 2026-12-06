# Spec Delta

## MODIFIED Requirements

### Requirement: Users can log out
Every WebUI page SHALL show a "Log out" control, for every pack at once. In `local` mode and on the
emergency listener, using it SHALL make the browser drop the credentials cached for the WebUI and
show the login prompt on the next page, and the logout request SHALL NOT count as a failed login.
In `oidc` mode, it SHALL end the WebUI session and the identity provider session.

#### Scenario: Shared console
- **WHEN** an operator clicks "Log out" in the Slurm pack and then opens the supervision pack
- **THEN** the browser asks for a user and password (`local`), or the identity provider asks for a login (`oidc`)

#### Scenario: Logout is not a failure
- **WHEN** a user logs out 20 times in a row in `local` mode
- **THEN** their address is not throttled
