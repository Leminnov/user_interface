# Spec Delta

## MODIFIED Requirements

### Requirement: users.d cannot replace users.yml users
A user defined in `users.yml` SHALL NOT be replaced by a `users.d` file. A user entry without a
`password_hash`, or with neither a built-in role (viewer, operator or admin) nor a list of groups,
SHALL be ignored. An unknown role SHALL be ignored, the entry's groups still applying.

#### Scenario: Service account shadows an admin
- **WHEN** `users.d/x.yml` defines a user already in `users.yml`
- **THEN** the `users.yml` entry is kept and the duplicate is ignored

#### Scenario: Unknown role
- **WHEN** a user has role `root` and no group
- **THEN** that user cannot log in

#### Scenario: Groups without a role
- **WHEN** a user has a `password_hash`, groups `[gpu-team]` and no role
- **THEN** that user can log in, with the permissions of the `gpu-team` bindings

## REMOVED Requirements

### Requirement: Routes enforce their minimum level
**Reason**: Routes need a permission instead of a minimum level (`webui-authorization`, "Every
route needs one permission").
**Migration**: None for inventories: the built-in roles keep the routes each level allowed.
Pack code replaces `ROUTE_LEVELS` with `ROUTE_PERMISSIONS`.
