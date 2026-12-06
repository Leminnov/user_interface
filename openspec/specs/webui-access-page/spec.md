# webui-access-page Specification

## Purpose

Shows who can do what in the WebUI: the bindings of the inventory for those allowed to read them,
and each user's own access, without any way to change them from the browser.

## Requirements

### Requirement: Access page
The federator SHALL serve an Access page, needing `access.read`, listing every binding (group,
role, the role's permissions, scope, end date) and every custom role. Expired bindings SHALL be
shown as expired. The page SHALL offer no way to change access.

#### Scenario: Admin opens the page
- **WHEN** an admin opens the Access page
- **THEN** it lists each binding with its group, role, permissions, scope and end date

#### Scenario: Operator opens the page
- **WHEN** a user with the built-in operator role opens the Access page
- **THEN** the federator answers 403

### Requirement: Who can do what on a host
The Access page SHALL answer, for a permission and a host, which groups have that permission on
that host, and which local users are in those groups.

#### Scenario: Who can power off c001
- **WHEN** an admin asks who has `operation.power` on `c001`
- **THEN** the page lists `hpc-ops`, the groups whose scope covers c001 with a role holding that permission, and their local users

### Requirement: My access
Every logged-in user SHALL be able to see their own groups, roles, permissions and scopes, from
the user menu, on every page of every pack.

#### Scenario: Scoped user
- **WHEN** a member of `gpu-team` only opens My access
- **THEN** it shows group `gpu-team`, role `slurm-operator`, its permissions and the scope `mg_gpu`

### Requirement: Access is readable through the API
The federator SHALL answer the content of the Access page and of My access as JSON, with the same
permission rules, described in its OpenAPI description.

#### Scenario: Script reads its own access
- **WHEN** a user calls the My access route with their credentials
- **THEN** the answer is the JSON of their groups, roles, permissions and scopes
