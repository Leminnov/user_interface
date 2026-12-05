# Proposal

## Why

The supervision pack has three ways to leak or over-grant credentials:

1. SSH probes connect with `StrictHostKeyChecking=no` and `UserKnownHostsFile=/dev/null`. The
   supervision key gives passwordless root on every host, so anyone who can impersonate a host on
   the management network receives a root session and can feed the probes false data. Nothing
   lets an admin choose otherwise. The README only says to "keep supervision on a trusted
   management network".
2. `check_bmc` runs `ipmitool ... -P <password>`. Every local user can read the BMC password with
   `ps` or `/proc/<pid>/cmdline`. `bluebanquise_power` already avoids this with `ipmitool -E`.
3. The documented sudo example allows `/usr/bin/scontrol` as root with any argument. That gives
   the supervision user, and anything that can inject an action, full Slurm control. The Slurm
   pack was designed to avoid exactly that, through a validating wrapper.

## What Changes

- New variable `bluebanquise_supervision_ssh_host_key_checking`, with values `off` (default,
  current behavior), `accept-new` and `strict`. `accept-new` stores keys in the supervision
  user's own known_hosts. `strict` uses an admin-provided file
  (`bluebanquise_supervision_ssh_known_hosts_file`).
- New CLI command `bluebanquise-supervision forget-host-key <nodeset>`, used after a host is
  reinstalled in `accept-new` mode.
- `check_bmc` passes the IPMI password through `IPMI_PASSWORD` (`ipmitool -E`), never on the
  command line.
- New optional variable `bluebanquise_supervision_bmc_ca_bundle`. When it is set, Redfish
  certificates are checked against it. When it is not set, nothing changes: no verification,
  as in `bluebanquise_power`.
- `bluebanquise_supervision_sudoers_commands` entries can name a run-as user. The documented
  drain example becomes the Slurm pack's node wrapper run as the SlurmUser, instead of `scontrol`
  as root.
- README Security section updated for each item.

No breaking change: every default keeps today's behavior, except the IPMI password, which is
passed differently with the same result.

## Capabilities

### New Capabilities
- `supervision-ssh-trust`: how probes verify host identity, and how operators re-trust a
  reinstalled host.
- `supervision-bmc-access`: how BMC credentials are passed to tools and how BMC TLS is verified.
- `supervision-sudo-rules`: which privileged commands supervision actions may run, and as which
  user.

### Modified Capabilities
<!-- None: no spec exists yet in openspec/specs/. -->

## Impact

- `roles/bluebanquise_supervision`: `defaults/main.yml`, `templates/bluebanquise-supervision.yml.j2`,
  `templates/sudoers.j2`, `tasks/main.yml`, `files/bluebanquise-supervision-probe`
  (`ssh_command`), `files/bluebanquise-supervision` (new command), `files/probes/check_bmc`,
  `README.md`.
- Inventories with string entries in `bluebanquise_supervision_sudoers_commands` keep working
  (they still mean run as root).
- Unit tests go in the `tests/` suite from `add-tests-and-ci`.
