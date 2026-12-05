# supervision-ssh-trust Specification

## Purpose

Lets admins choose how supervision probes verify the identity of the hosts they reach over SSH
with a root-capable key, and gives operators a safe way to re-trust a reinstalled host.

## Requirements

### Requirement: Host key checking mode is configurable
The role SHALL accept `bluebanquise_supervision_ssh_host_key_checking` with the values `off`,
`accept-new` or `strict`, defaulting to `off`. Any other value SHALL fail the play before
anything is changed.

#### Scenario: Default inventory
- **WHEN** the variable is not set
- **THEN** probes connect with host key checking disabled, as before

#### Scenario: Invalid value
- **WHEN** the variable is `yes`
- **THEN** the role fails with a message listing the valid values

### Requirement: accept-new mode pins keys on first contact
In `accept-new` mode, probes SHALL store a host's key on first connection in a known_hosts file
owned by the supervision user. Later connections SHALL refuse a different key.

#### Scenario: First probe of a host
- **WHEN** a host is probed for the first time in `accept-new` mode
- **THEN** the connection succeeds and the host key is stored

#### Scenario: Host key changed
- **WHEN** the stored key of `c001` differs from the key it presents
- **THEN** the SSH gate fails, the `ssh` probe is reported failed with a message naming `forget-host-key`, and no remote probe runs

### Requirement: strict mode uses an admin-provided known_hosts file
In `strict` mode, probes SHALL accept only keys listed in
`bluebanquise_supervision_ssh_known_hosts_file`. The role SHALL fail when that variable is unset
in `strict` mode.

#### Scenario: Host missing from the file
- **WHEN** `c001` is not in the provided known_hosts file
- **THEN** the `ssh` probe fails for `c001` and local probes such as `check_bmc` still run

### Requirement: Operators can forget a host key
`bluebanquise-supervision forget-host-key <nodeset>`, run as root, SHALL remove the stored keys of
these hosts from the supervision known_hosts file. It SHALL write a `Note` event for each host
naming the admin.

#### Scenario: After a reinstall
- **WHEN** an admin runs `sudo bluebanquise-supervision forget-host-key c[001-002]` in `accept-new` mode
- **THEN** the next probe stores the new keys, and each host's events log records who forgot the key

#### Scenario: Not accept-new mode
- **WHEN** the command runs while the mode is `off` or `strict`
- **THEN** it exits 1, explains that it only applies to `accept-new`, and changes nothing
