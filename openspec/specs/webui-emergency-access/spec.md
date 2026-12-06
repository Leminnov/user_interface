# webui-emergency-access Specification

## Purpose

Keeps the WebUI usable when the identity provider is down, through local accounts reachable only
by administrators who can already open an SSH session on the management host.

## Requirements

### Requirement: Emergency listener
In `oidc` mode, an emergency listener SHALL be available only when its port is set in the
inventory. It SHALL listen on `127.0.0.1` only, serve the same pages and API as the normal address,
and ask for local users with their passwords.

#### Scenario: Identity provider down
- **WHEN** the identity provider is down and an admin opens `ssh -L 8443:127.0.0.1:8443` to the management host
- **THEN** the admin can log in at `http://localhost:8443/webui/` with a local user and use the WebUI

#### Scenario: Not set
- **WHEN** the emergency port is not set
- **THEN** no listener is added, and local users can not log in anywhere

### Requirement: Local users only on the emergency listener
In `oidc` mode, local users SHALL be refused on the normal address, and the identity provider's
users SHALL NOT be used on the emergency listener. Their permissions SHALL come from the same
bindings.

#### Scenario: Local password on the normal address
- **WHEN** a client sends a local user's password to the normal address in `oidc` mode
- **THEN** it is sent to the identity provider's login instead, and the password is not checked

### Requirement: Emergency use is visible
Every successful login on the emergency listener SHALL be logged as a warning naming the user,
and failed logins SHALL be throttled as in `local` mode.

#### Scenario: Emergency login
- **WHEN** an admin logs in on the emergency listener
- **THEN** each pack used logs a warning naming the admin and the emergency listener
