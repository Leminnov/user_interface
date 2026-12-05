# Spec Delta

## ADDED Requirements

### Requirement: Access permissions are described
Each operation SHALL carry `x-bluebanquise-permission`, equal to the permission the daemon gives
its route.

#### Scenario: Permission changed in the daemon only
- **WHEN** `post_drain` needs `operation.power` in the daemon and stays `slurm.drain` in the description
- **THEN** the CI contract check fails

#### Scenario: Missing permission
- **WHEN** an operation of the description has no `x-bluebanquise-permission`
- **THEN** the CI contract check fails

## REMOVED Requirements

### Requirement: Access levels are described
**Reason**: Routes need a permission instead of a level (`webui-authorization`).
**Migration**: Read `x-bluebanquise-permission`; `x-bluebanquise-level` is no longer written.
