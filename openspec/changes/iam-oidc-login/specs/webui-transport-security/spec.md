# Spec Delta

## ADDED Requirements

### Requirement: Pack daemons reachable only through Apache
Each pack daemon SHALL listen on a Unix socket that only Apache and the pack daemons can open, in
both authentication modes. No pack daemon SHALL listen on a network port.

#### Scenario: Local account on the management host
- **WHEN** an unprivileged account of the management host tries to connect to a pack daemon
- **THEN** the connection is refused by the socket's permissions
