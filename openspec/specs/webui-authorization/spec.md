# webui-authorization Specification

## Purpose

Decides what each WebUI user may do, and on which hosts, from permissions grouped in roles and
given to groups of users by bindings declared in the inventory.

## Requirements

### Requirement: Every route needs one permission
Every route of every pack SHALL need exactly one permission among `cluster.read`, `hosts.read`,
`supervision.annotate`, `supervision.maintenance`, `slurm.drain`, `operation.console`,
`operation.power`, `operation.boot` and `access.read`, except static files and My access, which
SHALL need only a login. A request whose user lacks the permission SHALL get 403. A route without a
valid permission SHALL be refused to every user.

#### Scenario: Styles without any permission
- **WHEN** a logged-in user with no binding loads a page's CSS file and their My access
- **THEN** both are served, and every other route answers 403

#### Scenario: Viewer drains a node
- **WHEN** a user whose only role is viewer sends `POST /api/drain`
- **THEN** the pack answers 403 and writes an AUDIT line with result `refused`

#### Scenario: Route without a permission
- **WHEN** a route exists but has no valid permission
- **THEN** even an admin gets 403

### Requirement: Built-in roles keep their meaning
The built-in roles SHALL be `viewer` (`cluster.read`), `operator` (every permission except
`access.read`) and `admin` (every permission). A user who had a level before this change SHALL be
allowed and refused exactly the same routes on every host, except that admins can also read the
Access page.

#### Scenario: Existing inventory
- **WHEN** an inventory with only `role: operator` users is deployed after this change
- **THEN** each of those users can drain, power and annotate any host, as before

### Requirement: Custom roles
The administrator SHALL be able to define roles in the inventory as a name and a list of
permissions. A custom role SHALL NOT reuse a built-in role name.

#### Scenario: Slurm-only role
- **WHEN** role `slurm-operator` has `hosts.read` and `slurm.drain`, and a user has only that role
- **THEN** the user can drain nodes and gets 403 for power and maintenance actions

### Requirement: Bindings give roles to groups on a scope
A binding SHALL give one role to one group, or to one client (an identity provider client id or a
local token name), on a scope: all hosts, or a list of inventory groups and nodesets. A user's or
client's permissions SHALL be the union of the bindings of all their groups and of their client. A
binding MAY have an end date: after that day (UTC) it SHALL give nothing, without a redeploy.

#### Scenario: Two bindings
- **WHEN** a user is in `hpc-ops` (operator on all hosts) and in `gpu-team` (slurm-operator on `mg_gpu`)
- **THEN** the user has the operator permissions on every host

#### Scenario: Temporary vendor access
- **WHEN** group `hw-vendor` has role `operator` on `rack_r12` until 2027-01-31
- **THEN** its members can power nodes of rack_r12 until the end of 2027-01-31 UTC, and get 403 from 2027-02-01

#### Scenario: Client binding
- **WHEN** client `nightly-drain` is bound to `slurm-operator` on `@mg_gpu`, and its token carries no groups
- **THEN** the script with that client's token can drain the nodes of `mg_gpu` and nothing else

#### Scenario: Client binding does not match people
- **WHEN** a person logs in with a browser and the user name `nightly-drain`
- **THEN** the client binding of `nightly-drain` gives that person nothing

### Requirement: Cluster permissions are cluster-wide
`cluster.read` and `access.read` SHALL apply to the whole cluster, whatever the scope of the binding
giving them.

#### Scenario: Scoped binding with cluster.read
- **WHEN** a user's only binding gives `cluster.read` and `hosts.read` on `mg_gpu`
- **THEN** My access shows `cluster.read` on all hosts and `hosts.read` on the hosts of `mg_gpu`

### Requirement: Local users have groups
A local user SHALL be able to list groups. A local user's built-in `role`, when given, SHALL act as
a binding of that role on all hosts. A local user with neither a valid role nor a group SHALL NOT
be able to log in.

#### Scenario: Local user in a group
- **WHEN** local user `gpu1` has groups `[gpu-team]` and no role
- **THEN** `gpu1` gets exactly the permissions and scopes of the `gpu-team` bindings

### Requirement: Host routes follow the scope
A request about one host SHALL be allowed only when the needed permission covers that host.
A host not covered SHALL get 403, the same answer as for a host the user may not act on.

#### Scenario: Host outside the scope
- **WHEN** a user with `hosts.read` on `mg_gpu` only opens the page of host `c001`, outside `mg_gpu`
- **THEN** the pack answers 403

### Requirement: Requests on several hosts are all or nothing
A request acting on several hosts SHALL be refused as a whole when any of them is outside the
scope of the needed permission. The answer SHALL name the hosts outside the scope, and nothing
SHALL be run.

#### Scenario: Drain partly outside the scope
- **WHEN** a user allowed to drain `c[001-064]` drains `c[060-070]`
- **THEN** the pack answers 403 naming `c[065-070]`, and no node is drained

### Requirement: Lists follow the scope
Host lists and job lists SHALL contain only the hosts in the scope of the user's `hosts.read`, and
only the jobs whose hosts are all in that scope. The pack summary of the federator contract SHALL
stay readable in full with `cluster.read`.

#### Scenario: Scoped host list
- **WHEN** a user with `hosts.read` on `mg_gpu` only reads `GET /api/hosts`
- **THEN** the answer lists only the hosts of `mg_gpu`, and the counts are those of these hosts

#### Scenario: Overview map unchanged
- **WHEN** the same user opens the cluster overview
- **THEN** the map shows the state of every host, as for any viewer

### Requirement: Pages offer only permitted actions
A page SHALL NOT show an action the user may not run on the shown hosts. A request sent anyway
SHALL still be refused by the pack.

#### Scenario: No power buttons
- **WHEN** a user without `operation.power` opens a host page of the operation pack
- **THEN** the page shows no power action

### Requirement: Access configuration is checked
The role SHALL fail, naming the faulty entry, when a binding names an unknown role or an inventory
group that does not exist, a role names an unknown permission, a scope holds an invalid nodeset, or
an end date is not a date. A pack reading an invalid entry SHALL ignore it and log an error, giving
no permission through it.

#### Scenario: Unknown permission
- **WHEN** a custom role lists `slurm.reboot`
- **THEN** the role fails, naming the role and `slurm.reboot`

#### Scenario: Hand-edited file
- **WHEN** an admin hand-edits the access file with a binding to an unknown role
- **THEN** every pack ignores that binding, logs an error, and keeps applying the others

### Requirement: Access changes apply without restart
Every running pack SHALL apply a changed access configuration from its next request, without a
restart.

#### Scenario: Binding removed
- **WHEN** a binding is removed from the inventory and one pack role is run
- **THEN** the members of that group lose its permissions in every pack at their next request

### Requirement: Decisions are audited
Every AUDIT line SHALL name the user and the permission used. An AUDIT line of a request refused
for scope SHALL name the hosts outside the scope.

#### Scenario: Refused for scope
- **WHEN** a drain is refused because `c[065-070]` is outside the user's scope
- **THEN** the AUDIT line has the user, `slurm.drain`, result `refused` and `c[065-070]`
