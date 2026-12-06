# Spec Delta

## MODIFIED Requirements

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
