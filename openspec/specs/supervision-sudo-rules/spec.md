# supervision-sudo-rules Specification

## Purpose

Defines which privileged commands supervision actions may run, and as which user, so a drain
action never needs full Slurm or root powers.

## Requirements

### Requirement: Sudo rules name a command and a run-as user
Each entry of `bluebanquise_supervision_sudoers_commands` SHALL be either a full-path string,
meaning run as root as before, or a mapping with `command` (full path) and `runas` (user name).
The rendered sudoers file SHALL pass `visudo -c`.

#### Scenario: Legacy string entry
- **WHEN** the list holds `/usr/local/sbin/fix-node`
- **THEN** the sudoers file allows it as root, as before

#### Scenario: Mapping entry
- **WHEN** an entry is `{command: /usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node, runas: slurm}`
- **THEN** the sudoers file allows only that command, only as `slurm`

#### Scenario: Relative path
- **WHEN** a command does not start with `/`
- **THEN** the role fails before writing the sudoers file

### Requirement: Documented drain action uses the Slurm node wrapper
The README and defaults SHALL document draining a node from an action with the Slurm pack's node
wrapper run as the SlurmUser. They SHALL NOT recommend allowing `scontrol` as root.

#### Scenario: Copying the documented example
- **WHEN** an admin copies the documented `on_fail` action and sudo entry
- **THEN** a failed host is drained with reason `supervision: <probes>`, and the supervision user can run no other Slurm command

### Requirement: Broad commands are flagged
The role SHALL print a warning, without failing, when a sudo entry allows `/usr/bin/scontrol`,
a shell, or a command run as root that is not under `/usr/lib/bluebanquise/`.

#### Scenario: Legacy scontrol entry
- **WHEN** the inventory still allows `/usr/bin/scontrol`
- **THEN** the play shows a warning recommending the node wrapper, and still applies the entry
