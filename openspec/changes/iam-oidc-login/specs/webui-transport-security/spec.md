# Spec Delta

## ADDED Requirements

### Requirement: Pack daemons reachable only through Apache
The WebUI and REST API daemon of each pack SHALL listen on a Unix socket that only Apache and the
pack daemons can open, in both authentication modes, and on no network port. (The Prometheus
exporter of Supervision is not concerned.)

#### Scenario: Local account on the management host
- **WHEN** an unprivileged account of the management host tries to connect to a pack daemon
- **THEN** the connection is refused by the socket's permissions
