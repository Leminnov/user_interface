# Design

## Context

- `bluebanquise-supervision-probe` builds every SSH call in `ssh_command()`: the SSH gate, the
  `ssh_*` probes and the drift gathering. The host-key options are hardcoded there. Settings
  reach the daemon through `/etc/bluebanquise/bluebanquise-supervision/bluebanquise-supervision.yml`,
  rendered from role variables.
- The supervision user's home is `/var/lib/bluebanquise-supervision`, and its `.ssh` (mode 0700)
  already holds the probe key.
- The CLI `bluebanquise-supervision` runs as root (or with sudo) and writes events under a
  per-host lock.
- `check_bmc` reads BMC credentials from `hosts.yml` (mode 0640, group bluebanquise-supervision)
  and calls `timeout 15 ipmitool -I lanplus -H .. -U .. -P <password>`.
  `bluebanquise_power/files/plugins/IPMI.py` (infrastructure collection) already uses `-E` with
  `IPMI_PASSWORD`.
- `sudoers.j2` writes `<user> ALL=(root) NOPASSWD: <command>` for each string entry. The probe
  unit has no `NoNewPrivileges`, so actions can use sudo.
- The Slurm pack installs `/usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node`,
  owned by root. It validates the node against `sinfo` and the reason (one line, no leading `-`,
  200 characters at most).

## Goals / Non-Goals

**Goals:** opt-in host-key trust, no secret on any command line, least-privilege drain actions,
and no behavior change for inventories that set nothing new.

**Non-Goals:**
- Making `accept-new` or `strict` the default. The user chose to keep `off`.
- Collecting host keys automatically during deployment, for example from `pxe_stack` or
  `ssh_client` in the infrastructure collection. Admins provide the `strict` file.
- Changing `bluebanquise_power` (other collection).
- Moving BMC credentials out of `hosts.yml` (for example to systemd credentials).

## Decisions

- **SSH options from settings.** The role renders `ssh_host_key_checking` and
  `ssh_known_hosts_file` into the settings file. `ssh_command()` maps them as follows:
  - `off`: unchanged options;
  - `accept-new`: `StrictHostKeyChecking=accept-new`, `UserKnownHostsFile=<home>/.ssh/known_hosts`;
  - `strict`: `StrictHostKeyChecking=yes`, `UserKnownHostsFile=<admin file>`.
  The three modes keep `BatchMode=yes`, so a key prompt can never hang a probe. In `accept-new`
  and `strict`, ssh also gets `HostKeyAlias=<supervised host>`: keys are stored and looked up
  under the inventory host name, even when ssh_config rewrites it (the `ssh_client` role can set
  `Hostname %h-<network>`). Without the alias, `forget-host-key c001` would miss a key stored as
  `c001-ice1-1`; the end-to-end test found this. In `strict`, the admin's file therefore lists
  keys under inventory host names. The mode and file are validated by `common.ssh_host_key_mode()`
  in the daemon, which refuses to start on an invalid value, and by `tasks/checks.yml` in the
  role. Missing settings (a file rendered by an older role) mean `off`.
  Alternative rejected: relying on the system `ssh_config`, which the `ssh_client` role may set to
  `no` cluster-wide.
- **Clear failure on a changed key.** When the gate's stderr contains `REMOTE HOST
  IDENTIFICATION HAS CHANGED` or `Host key verification failed`, the `ssh` probe message names
  the fix (`forget-host-key`). Today the gate runs with `LogLevel=ERROR`, which still prints these
  messages.
- **forget-host-key runs `ssh-keygen -R <host> -f <known_hosts>` after the CLI has switched to
  the supervision user** (`common.drop_privileges()`, as every CLI command does), so the file
  keeps its owner and no `runuser` is needed. With `HostKeyAlias`, the single entry per host is
  its inventory name, hashed or not. Then it writes a `Note` event, using the same admin-name
  logic as `ack` and `note` (`SUDO_USER`). The probe result gains an `ssh_error` field (the last
  ssh error line, plus the fix for a refused key), shown by `bluebanquise-supervision show` and
  the WebUI host page.
- **IPMI: copy the bluebanquise_power approach.** Use `-E` and pass a copy of `os.environ` with
  `IPMI_PASSWORD`. `timeout` passes the environment to `ipmitool`. Error output includes stderr
  only, never the command.
- **Redfish CA:** the role copies nothing. The variable is a path already on the management host
  (absolute, checked by `tasks/checks.yml`). It goes into the `bmc` entry of each host in
  `hosts.yml`, the only file `check_bmc` reads, not into the settings file, which also leaves
  room for a per-host CA later. `check_bmc` passes `verify=<path>`, and keeps calling
  `disable_warnings()` only when no path is set. A TLS error happens before any request is sent,
  so credentials never leave the host. `check_bmc` then exits at once with `CRITICAL`, instead of
  listing one error per Redfish collection.
- **Sudo entries:** normalize each entry in the template (`string` → `{command, runas: root}`)
  and write `<user> ALL=(<runas>) NOPASSWD: <command>`. An `assert` task checks full paths and
  allowed `runas` characters. A `debug` task prints the warning for broad entries.

## Risks / Trade-offs

- [In `accept-new`, the first contact is trusted blindly] → This is documented. Admins who need
  more use `strict`. It is still a clear improvement over `off`.
- [Reinstalls in `accept-new` cause `ssh` errors until someone forgets the key] → This is the
  intended signal. The message names the command, and `forget-host-key` takes a nodeset for bulk
  reinstalls.
- [An inventory that sets `runas: slurm` on a host without the Slurm pack] → `visudo` accepts a
  missing command, and the action then fails at run time with "command not found". The README
  says the Slurm pack must be on the same host.
- [`IPMI_PASSWORD` is still in `/proc/<pid>/environ`] → That file is readable only by the same
  user and root, while `cmdline` is readable by everyone. This matches `bluebanquise_power`.
