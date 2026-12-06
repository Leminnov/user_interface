# BlueBanquise supervision

## Description

This role installs **bluebanquise-supervision** (nicknamed *Inquisitor*), a tool that keeps an eye
on every host of the cluster, all the time:

* **Probes**: health checks (disks SMART, kernel errors, ECC memory, GPU, InfiniBand, services, file
  systems, BMC...), run regularly and on demand. Remote probes are scripts stored on the management
  host, sent to the host through SSH: nothing is installed on supervised hosts.
* **Drift check**: compares what is really on a host (CPU, GPU, PCIe links, OS, kernel, firewall,
  SELinux, network interfaces) with what the inventory expects.
* **Events**: each host keeps a log of its errors, acknowledgements, maintenance periods and admin
  notes. An error stays visible until an admin acknowledges it, even if it disappeared meanwhile.
* **Maintenance mode**: a host in maintenance is not probed anymore.
* **Actions**: a command can be run on the first error of a host, for example to drain it in Slurm.
* A **command line tool**, a **WebUI** with a map of the cluster, a **REST API**, and a
  **Prometheus exporter**.

The tool is made of small parts, each simple to read and debug:

| Part | Kind | Role |
|------|------|------|
| `bluebanquise-supervision-probe` | daemon | Probes hosts, writes results and events, runs actions |
| `bluebanquise-supervision-api` | daemon | REST API and WebUI |
| `bluebanquise-supervision-exporter` | daemon | Prometheus metrics |
| `bluebanquise-supervision` | command | Command line tool |

All of them run as the dedicated unprivileged `bluebanquise-supervision` user, and share data
through plain YAML files. The WebUI and the REST API are served by Apache, at
`http://<management host>/webui/supervision/`.

[SCHEMA: bluebanquise-supervision-workflow]
*Inventory -> role -> hosts.yml; probe daemon -> SSH -> hosts; probe daemon -> files (probes.yml,
events.yml...); CLI, API/WebUI and exporter reading the files; CLI/API writing a probe job and its
request, read by the probe daemon, which ends the job; on_fail action triggered on a first error.*

## Instructions

### 1. Give the tool SSH access to hosts

On its first run, the role generates an SSH key for the `bluebanquise-supervision` user, and
displays its public key. Remote probes connect with it, as the `bluebanquise` user by default
(`bluebanquise_supervision_ssh_username`, or `ssh.username` per group, see below).

Add this public key to `os_admin_ssh_keys`, so that it is deployed on hosts:

```yaml
os_admin_ssh_keys:
  - ssh-ed25519 AAAAC3Nza... bluebanquise-supervision@mgt1
```

The remote user needs passwordless sudo: probes read the kernel log, SMART data, etc.

#### SSH host keys

`bluebanquise_supervision_ssh_host_key_checking` sets how probes check the SSH host key of each
host. This key holds root access to every supervised host, so checking host keys stops a machine
on the management network from impersonating a host and receiving the probes' root sessions.

| Mode | Behavior | After a host is reinstalled |
|------|----------|-----------------------------|
| `"off"` (default) | Keys are neither checked nor stored, as in previous versions | Nothing to do |
| `accept-new` | The key is stored at first contact, in `/var/lib/bluebanquise-supervision/.ssh/known_hosts`; a different key is refused | The `ssh` probe fails with `Host key verification failed. (host key changed: ...)`; run `bluebanquise-supervision forget-host-key <nodeset>` |
| `strict` | Only keys listed in `bluebanquise_supervision_ssh_known_hosts_file` are accepted | Update that file |

Quote `"off"`: unquoted, YAML reads it as `false` (the role accepts it anyway). Keys are stored
and looked up under the inventory host name (`HostKeyAlias`), even when ssh_config rewrites it
(`Hostname %h-<network>` of the `ssh_client` role). In `strict` mode, list keys in the file
under these names:

```yaml
bluebanquise_supervision_ssh_host_key_checking: accept-new
```

```
# After reinstalling c001 to c004, in accept-new mode
sudo bluebanquise-supervision forget-host-key c[001-004]
```

### 2. Define what to check

Checks are defined per Ansible group (any group: `fn_`, `hw_`, `os_`, or custom), in
`bluebanquise_supervision_checks`:

```yaml
bluebanquise_supervision_checks:
  fn_compute:
    drift_check: true
    probes:
      ssh_check_fs_usage: "/ 90"
      ssh_check_dmesg_errors: crit
      ssh_check_services: "sshd,slurmd"
    actions:
      on_fail: 'sudo -n -u slurm /usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node drain "$SUPERVISION_HOST" "supervision: $SUPERVISION_PROBES"'
  hw_supermicro_X11:
    probes:
      check_bmc:
      ssh_check_disk_smart:
      ssh_check_ram_ecc_errors:
  os_rhcos:
    ssh:
      username: core
```

* `probes`: probe name and its arguments (empty for no argument). See
  [Probes](#probes) for the list.
* `drift_check`: `true` to compare the host with the inventory. See [Drift check](#drift-check).
* `actions.on_fail`: command run on the first error of a host. See [Actions](#actions).
* `ssh.username`: remote user for this group of hosts.

A host member of several of these groups accumulates them, in the order groups are written:
probes and actions are merged (the later group wins for the same name), `ssh.username` and
`drift_check` are taken from the last group defining them. In the example above, a compute node
of hardware `hw_supermicro_X11` gets the 3 probes of `fn_compute`, plus the 3 probes of its
hardware group.

Only hosts with at least one probe, or the drift check, are supervised.

### 3. Create WebUI users

The WebUI and the REST API need HTTP basic authentication. Users are shared by all the WebUI packs
of the `bluebanquise.management` collection: one login (the browser asks once), one list of users
in the inventory. Generate a password hash on a host where the role is already installed:

```
bluebanquise-supervision hash-password
```

And add users to the inventory, once for all packs, for example in `group_vars/all` (preferably in
an Ansible vault):

```yaml
bluebanquise_webui_users:
  - name: jdoe
    password_hash: "scrypt:32768:8:1$..."
    role: operator
  - name: gpu1
    password_hash: "scrypt:32768:8:1$..."
    groups: [gpu-team]
```

Each user has a built-in role (`role`: `viewer`, `operator` or `admin`, on every host), or groups
whose bindings give their access, or both: see [Access](../bluebanquise_federator/README.md#access)
in the federator README for permissions, custom roles, and bindings limited to some hosts. In
Supervision, `viewer` sees only the summary on the cluster overview; host pages and reads need
`hosts.read`, notes and acknowledgements `supervision.annotate`, maintenance and probes
`supervision.maintenance`.

The role writes the users to `/etc/bluebanquise/webui/users.yml` and the access to
`/etc/bluebanquise/webui/access.yml`, read at every request: a new user, password or binding works
at once, without restarting anything.

### 4. Serve the WebUI with Apache

The API daemon listens on `127.0.0.1` only (port `bluebanquise_supervision_api_port`, `8091` by
default). Apache, installed by the `bluebanquise.infrastructure.http_server` role, serves it at
`http://<management host>/webui/supervision/`. **Apply the `http_server` role on the host before
this role**, for example in the same playbook:

```yaml
- name: supervision
  hosts: fn_management
  roles:
    - role: bluebanquise.infrastructure.http_server
    - role: bluebanquise.management.bluebanquise_supervision
```

The role drops its own Apache file (`bluebanquise-webui-supervision.conf`) in the Apache
configuration folder, enables the Apache proxy modules (Debian, Ubuntu and Suse; RedHat loads them
by default), checks the Apache configuration, then reloads Apache.

The left menu of the WebUI lists the packs (WebUIs) of the `bluebanquise.management` collection
installed on the host. Set the list once, for every pack, in the inventory (for example in
`group_vars/all`). When not set, the menu shows only this pack:

```yaml
bluebanquise_webui_packs:
  - name: supervision         # URL is /webui/<name>/
    label: Supervision
```

The WebUI has no TLS: use a reverse proxy (for example the `haproxy` role) to serve it over HTTPS
outside of the management network.

The Prometheus exporter listens on `127.0.0.1` by default. To let a Prometheus of another host
scrape it, set the management network IP of the host (or `0.0.0.0`):

```yaml
bluebanquise_supervision_exporter_bind: 10.10.0.1
bluebanquise_supervision_exporter_port: 9810
```

Then run the role. Configuration is read by daemons at startup only: the role restarts them when
anything changes.

## Probes

| Probe | Runs | Arguments | Checks |
|-------|------|-----------|--------|
| `ssh_check_disk_smart` | on host | `[device]`, all disks if omitted | SMART health of disks (ATA, NVMe, SAS) |
| `ssh_check_dmesg_errors` | on host | `[level]`, default `err` | No kernel log entry at this level (`err+` works on recent systems) |
| `ssh_check_fs_mount` | on host | `<mount_point> <expected_source>` | File system mounted, from the expected source |
| `ssh_check_fs_usage` | on host | `<path> <threshold_percent>` | File system usage below the threshold |
| `ssh_check_gpu_nvidia` | on host | `[max_temp_celsius]`, default `85` | nvidia-smi works, GPUs detected, no Xid errors, no uncorrected ECC error, temperature |
| `ssh_check_ib_errors` | on host | none | InfiniBand error counters are zero (`perfquery`) |
| `ssh_check_mce_errors` | on host | none | No Machine Check Exception in the kernel log |
| `ssh_check_pcie_aer_errors` | on host | none | No PCIe AER event in the kernel log |
| `ssh_check_ram_ecc_errors` | on host | none | No ECC memory error (kernel log, EDAC counters, mcelog) |
| `ssh_check_services` | on host | `<comma,separated,services>` | All services active |
| `check_bmc` | on management host | `[lookback_hours]`, default `24` | BMC sensors and logs, through IPMI or Redfish |

`check_bmc` uses the `bmc` entry of the host (its `ip4`, else its `name`) and its
`hw_board_authentication` credentials, the same way as the `bluebanquise_power` role. For IPMI, it
checks sensors (`ipmitool sdr elist`) and recent critical SEL entries. For Redfish, it checks the
health of every System and Chassis found, and recent Critical/Warning log entries. Redfish needs
the Python `requests` module, shipped in `bluebanquise-venv` 1.2.2 and later.

The IPMI password is given to `ipmitool` through the `IPMI_PASSWORD` environment variable
(`ipmitool -E`), never on its command line, which every local user can read with `ps`. Redfish
certificates are not checked by default (BMCs nearly always use self-signed certificates, same as
`bluebanquise_power`). To check them, give the CA that signed them:

```yaml
bluebanquise_supervision_bmc_ca_bundle: /etc/pki/bmc-ca.pem
```

A BMC whose certificate this CA did not sign then makes `check_bmc` fail at once with
`CRITICAL: certificate verification of BMC ... failed`, before any credentials are sent.

### How a probe pass works

1. **SSH gate**: a cheap `ssh host true`, if the host has `ssh_` probes or the drift check. If it
   fails, these are skipped and reported as failed (`ssh` is reported as failed too), while local
   probes like `check_bmc` still run: it is exactly when the OS is down that the BMC matters.
2. **Probes**, in name order. A probe whose name starts with `ssh_` is a bash script, sent to the
   host with `ssh host bash -s -- <args>`: nothing is written on the host. Any other probe runs on
   the management host, with the hostname as first argument.
3. **Drift check**, if enabled.
4. Results are written, then, if anything failed: see [Events](#events-acknowledgement-and-maintenance).

### Adding a probe

Add a script to the role `files/probes/` folder (all files of this folder are installed):

* Name it `ssh_<something>` to run it on hosts, anything else to run it on the management host.
* Print what was checked on stdout (displayed as is by the tool), exit `0` when healthy, anything
  else (`2` by convention) on error.
* A remote probe gets its arguments as `$1`, `$2`... It runs as the remote user: use `sudo -n`
  for privileged commands, and never take a failing command as "no error found".
* When searching logs, match real error reports only: boot messages like `AER: enabled with IRQ`
  or `mce: CPU supports 22 MCE banks` are printed on every healthy host.
* A local probe gets the hostname as `$1`, then its arguments.

## Drift check

The `ssh_gather` script collects host data in a single SSH session (written to `gathered.yml`),
which is compared with the values of the inventory. Only values set in the inventory are compared.

| Compared | Inventory | Found on host |
|----------|-----------|---------------|
| CPU architecture, sockets, cores per socket, threads per core | `hw_specs.cpu` (architecture can also come from `hw_architecture`) | `lscpu` |
| GPUs | `hw_specs.gpu` (`none` for no GPU) | `nvidia-smi` GPU names |
| PCIe link width and speed | `hw_specs.pcie` (list of `name` (slot), `width`, `speed`) | sysfs |
| Distribution and version | `os_operating_system.distribution`, `.distribution_version` | `/etc/os-release` (`9` matches `9.4`) |
| Kernel | `os_kernel_version` | `uname -r` |
| Firewall | `os_firewall` | firewalld active |
| SELinux | `os_access_control` (`enforcing`, `permissive`, `disabled`) | `getenforce` |
| Interfaces, their IPv4 and InfiniBand rate | `network_interfaces` (`interface`, `ip4`, `ib_rate` or network `ib_rate`) | `ip addr`, sysfs |

To declare PCIe links, run a first drift check, then copy the slot name and exact speed string of
the devices that matter from `gathered.yml` into `hw_specs.pcie`:

```yaml
hw_specs:
  pcie:
    - name: "0000:3b:00.0"
      width: 16
      speed: "16.0 GT/s PCIe"
```

## Events, acknowledgement and maintenance

When a probe pass fails (anything failed: SSH, a probe, the drift check), an **Error** event is
written in the host events log, unless the host already has an error not acknowledged yet: one
problem gives one event, not one per pass. The host is now *latched*: it is displayed in error until
an admin **acknowledges** it, even if the problem disappeared meanwhile, so that nothing goes
unnoticed. If the problem is still there after the acknowledgement, the next pass writes a new
Error event.

A host in **maintenance** is not probed by the regular loop anymore, and never gets events nor
actions. It can still be probed on demand, to check it before leaving maintenance.

Admins can add free text **notes** to the events log ("replaced DIMM B2").

Event kinds: `Error`, `Action`, `Acknowledge`, `MaintenanceStart`, `MaintenanceEnd`, `Note`.

## Actions

`actions.on_fail` runs on the management host, as the `bluebanquise-supervision` user, with
`/bin/sh`, each time a new Error event is written (first error, or first error after an
acknowledgement). Its result is written as an `Action` event.

The host and the failed probes are given as environment variables, never inserted in the command
text:

* `SUPERVISION_HOST`: the host name
* `SUPERVISION_PROBES`: failed probes, comma separated (`ssh` and `drift` included)

To use sudo in an action, allow the exact command (full path) in the inventory, and the user it
runs as (`runas`, root when not given: a plain string entry also runs as root):

```yaml
bluebanquise_supervision_sudoers_commands:
  - command: /usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node
    runas: slurm
```

To drain a failed node in Slurm, use the node wrapper of the `bluebanquise_slurm` role, run as the
SlurmUser (`slurm` by default), as in the example above: it can only drain or resume one node
listed by `sinfo`, with a one-line reason. The `bluebanquise_slurm` role must be applied on the
same host. Do not allow `/usr/bin/scontrol`: as root, or as the SlurmUser, it can set a whole
partition down or cancel every job. The role warns about `scontrol`, shells, and root commands
outside `/usr/lib/bluebanquise/`.

```yaml
actions:
  on_fail: 'sudo -n -u slurm /usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node drain "$SUPERVISION_HOST" "supervision: $SUPERVISION_PROBES"'
```

The node gets the reason `supervision: <failed probes>` (for example `supervision: ssh,check_bmc`).

## Command line tool

Run as root, or with sudo (the admin name written in events comes from `SUDO_USER`):

```
bluebanquise-supervision status                              # state of all hosts
bluebanquise-supervision show c001                           # last probe results
bluebanquise-supervision events c001                         # events log
bluebanquise-supervision probe c001                          # probe now, wait and show results (exit code 1 if a probe failed)
bluebanquise-supervision probe c001 --no-wait
bluebanquise-supervision ack c001 replaced the faulty disk
bluebanquise-supervision maintenance start c001 DIMM swap
bluebanquise-supervision maintenance stop c001 DIMM replaced
bluebanquise-supervision note c001 fan is noisy, to watch
bluebanquise-supervision forget-host-key c[001-004]           # after a reinstall, accept-new mode only
bluebanquise-supervision hash-password
```

Only `probe` needs the probe daemon to be running: other commands work on files directly.
`probe` exits with code 0 when every probe passed and 1 otherwise, so a script can wait for a host
to be healthy again, for example before stopping its maintenance.

## WebUI

All pages are under `http://<management host>/webui/supervision/`, with the packs menu on the left.

* `/webui/supervision/`: global report (hosts ok, in error, in maintenance, never probed), and the hosts, displayed
  as a **map** of the cluster (one tile per host, grouped by function group, hover a tile for its
  status) or as a **list** (one row per host with its status). Colors: green ok, red error, blue
  maintenance, grey never probed. Filters show only hosts in error and/or in maintenance. Click a
  host to open its page.
* The moon/sun button (top right corner, next to the user name and Log out) switches between dark
  and light mode. By default, the WebUI follows the system theme. The chosen mode and view are
  remembered by the browser.
* `/webui/supervision/hosts/<host>`: host page, with its state, last probe results, drift findings, events log, and
  buttons to probe now, acknowledge, start or stop maintenance, and add a note.

## REST API

The API is described in OpenAPI 3.1 by [files/openapi.yaml](files/openapi.yaml), installed with the
pack and served at `GET /webui/supervision/api/openapi.yaml` (`cluster.read`). Browse and try it in the
API explorer of the federator, `/webui/cluster/api-docs`. Each operation gives its permission in
`x-bluebanquise-permission`. A client can be generated from it, for example with
`openapi-python-client generate --path openapi.yaml --config config.yaml`, where `config.yaml`
holds `content_type_overrides: {application/yaml: text/plain}` (the generator does not know YAML
answers).

Routes below are relative to `http://<management host>/webui/supervision/` (Apache), or to
`http://127.0.0.1:8091/webui/supervision/` (the daemon itself, from the management host only).
All routes need HTTP basic authentication, and a permission (see
[Access](../bluebanquise_federator/README.md#access)): `GET /api/summary` needs `cluster.read` (the
cluster overview of the federator), reads `hosts.read`, notes and acknowledgements
`supervision.annotate`, maintenance and probes `supervision.maintenance`, each on the host of the
route. POST and DELETE requests must
be sent as JSON (`Content-Type: application/json`): browsers can not send such requests from
another web site, which protects the API from cross-site requests using the cached credentials of
an admin. Texts (reasons, notes) must be one line of at most 1000 characters (no control
character: new line, tab...).

Each write request writes one `AUDIT` line in the journal of the API daemon:

```
AUDIT user="jdoe" pack="supervision" permission="supervision.maintenance" action="maintenance.start" hosts="c001" result="ok" outside="" job="" message="c001 is now in maintenance (DIMM swap)"
```

`result` is `ok` (done), `failed` (refused by Supervision, for example stopping a maintenance that
is not running), or `refused` (permission missing, host outside its scope, named in `outside`, or
not sent as JSON: `action` is then the method and path of the request). A request refused for a wrong password, a missing reason or an unknown host
did nothing and has no `AUDIT` line (the first one is logged as a warning).

To read them: `journalctl -u bluebanquise-supervision-api -o cat | grep '^AUDIT'`. Apache's access
log has, for every request, the address of the browser, the user and the answer code.

| Method | Route | Body | Description |
|--------|-------|------|-------------|
| GET | `/api/summary` | | State of the cluster and of every host, for the federator (`cluster.read`) |
| GET | `/api/hosts` | | State of all hosts, and counts per state |
| GET | `/api/hosts/<host>` | | State, maintenance and last probe results |
| GET | `/api/hosts/<host>/summary` | | State of the host, for the federator |
| GET | `/api/hosts/<host>/events` | | Events log |
| POST | `/api/hosts/<host>/probe` | `{}` | Probe now: answers `202` and a job to follow |
| GET | `/api/jobs/<job>` | | State of a job: `running`, `success` or `failed` |
| POST | `/api/hosts/<host>/acknowledge` | `{"reason": "..."}` | Acknowledge the error |
| POST | `/api/hosts/<host>/maintenance` | `{"reason": "..."}` | Start maintenance |
| DELETE | `/api/hosts/<host>/maintenance` | `{"reason": "..."}` | Stop maintenance |
| POST | `/api/hosts/<host>/notes` | `{"text": "..."}` | Add a note |

Example:

```
curl -u admin -H 'Content-Type: application/json' -X POST -d '{"reason": "DIMM swap"}' http://127.0.0.1/webui/supervision/api/hosts/c001/maintenance
```

### Summary, for the federator

`GET /api/summary` gives the whole cluster in one call, in the format shared by every WebUI pack
(contract version 1):

```
{"contract": 1, "pack": "supervision", "version": "1.1.0", "as_of": 1794746670, "refresh": 1800,
 "cluster": {"state": "error", "text": "510 ok, 2 error"},
 "hosts": {"c001": {"state": "ok", "text": "ok", "url": "hosts/c001", "as_of": 1794746670}, ...}}
```

`state` is `ok`, `error`, `maintenance` or `unknown` (never probed). The cluster state is the worst
state of its hosts: `error`, then `unknown`, then `ok`, then `maintenance` (only when all hosts are
in maintenance). `as_of` is the time of the data, in seconds since 1970: the last probe of the host
(the time of the answer for a host in maintenance or never probed, whose state is read at each
request), and the oldest of all hosts for the cluster. `refresh` is the probe loop interval: data
much older than it means the probe daemon is not probing any more.

`GET /api/hosts/<host>/summary` gives the same entry for one host, plus `contract`, `refresh`,
`latched`, `failed` and `last_probe`.

### Probe jobs

`POST /api/hosts/<host>/probe` answers `202 {"job": "<id>", "url": "api/jobs/<id>", "message": ...}`.
Then `GET /api/jobs/<id>` answers:

```
{"job": "<id>", "action": "probe", "host": "c001", "by": "jdoe", "state": "failed",
 "message": "c001: failed: check_bmc", "started": 1794746697, "ended": 1794746763}
```

`state` is `running` until the probe daemon ends the job: `success` when every probe passed,
`failed` otherwise (the message lists the failed probes). A job waits while the host is already
being probed, and while the probe daemon is stopped (its message is then
`Waiting for the probe daemon`). A job being probed when the probe daemon stopped ends `failed`
when it starts again. Job files are kept 7 days.

## Prometheus metrics

`http://<exporter_bind>:<exporter_port>/metrics`:

| Metric | Labels | Value |
|--------|--------|-------|
| `bluebanquise_supervision_host_state` | `host`, `group`, `state` | 1 for the current state (`ok`, `error`, `maintenance`, `unknown`), 0 for others |
| `bluebanquise_supervision_host_latched` | `host`, `group` | 1 if an error is not acknowledged yet |
| `bluebanquise_supervision_host_maintenance` | `host`, `group` | 1 if in maintenance |
| `bluebanquise_supervision_host_last_probe_timestamp_seconds` | `host`, `group` | End of the last probe pass |
| `bluebanquise_supervision_probe_ok` | `host`, `group`, `probe` | 1 if the probe passed at the last pass (`ssh` and `drift` included) |

For example, to alert on hosts in error: `bluebanquise_supervision_host_state{state="error"} == 1`.

## Files

| Path | Content |
|------|---------|
| `/etc/bluebanquise/bluebanquise-supervision/bluebanquise-supervision.yml` | Settings (paths, intervals, timeouts, ports) |
| `/etc/bluebanquise/bluebanquise-supervision/hosts.yml` | Supervised hosts: probes, actions, BMC credentials, expected values |
| `/etc/bluebanquise/webui/users.yml` | WebUI users, their roles, groups and password hashes, shared by all WebUI packs |
| `/etc/bluebanquise/webui/access.yml` | Custom roles and bindings, shared by all WebUI packs |
| `/etc/bluebanquise/webui/users.d/*.yml` | Service accounts (same format), dropped by the roles owning them |
| `/usr/lib/bluebanquise/bluebanquise-supervision/` | Shared Python code (`lib/`), probes, WebUI files (`webui/templates/` pages, `webui/static/` CSS and JavaScript) |
| `<Apache configuration folder>/bluebanquise-webui-supervision.conf` | Apache proxy to the API daemon, under `/webui/supervision/` |
| `/var/lib/bluebanquise-supervision/cluster/hosts/<host>/probes.yml` | Last probe pass results |
| `/var/lib/bluebanquise-supervision/cluster/hosts/<host>/gathered.yml` | Data gathered for the drift check |
| `/var/lib/bluebanquise-supervision/cluster/hosts/<host>/maintenance.yml` | Maintenance state |
| `/var/lib/bluebanquise-supervision/cluster/hosts/<host>/events.yml` | Events log |
| `/var/lib/bluebanquise-supervision/jobs/<job>.yml` | On-demand probe jobs, kept 7 days |
| `/var/lib/bluebanquise-supervision/requests/<job>` | On-demand probe requests (the host name), read and removed by the probe daemon |

Files are written atomically (temporary file, then rename), and changes to events and maintenance
are done under a per-host lock, so the daemons and the command line tool can work at the same time.

## Security

* The API daemon listens on `127.0.0.1` only: from the network, only Apache is reachable. The
  daemon still checks the user of every request, so that a local account can not use it without a
  password.
* Daemons run as the unprivileged `bluebanquise-supervision` user, never as root. The API and
  exporter services can only write in the data folder (systemd hardening). The probe daemon is not
  hardened the same way, so that actions can use sudo.
* The remote user (`bluebanquise` by default) has passwordless sudo on hosts: the private key of
  `bluebanquise-supervision` gives root access to supervised hosts. Keep the management host safe.
* SSH host keys are not checked nor stored by default (hosts are reinstalled often, and a changed
  key must not stop the supervision): anyone able to answer for a host on the management network
  gets the probes and their root session. Keep supervision on a trusted management network, or set
  `bluebanquise_supervision_ssh_host_key_checking` to `accept-new` or `strict` (see
  [SSH host keys](#ssh-host-keys)).
* `hosts.yml` holds BMC credentials: readable by root and the `bluebanquise-supervision` group only.
  `check_bmc` passes the IPMI password in the environment of `ipmitool`, readable by the same user
  and root only, never on a command line. Redfish certificates are checked only when
  `bluebanquise_supervision_bmc_ca_bundle` is set.
* `/etc/bluebanquise/webui/users.yml` holds the password hashes of WebUI users: readable by root
  and the `bluebanquise-webui` group only, whose members are the daemon users of the WebUI packs.
* Each log call of the daemons is one line in the journal: new lines and other control characters
  are escaped (`\n`, `\x00`...) and lines are cut at 8000 characters, so text coming from a host
  or from a user can not forge a line, such as an `AUDIT` line.
* An unknown user name gets its answer as slowly as a wrong password: the response time does not
  tell which user names exist.
* Failed logins are throttled per client address, the Log out button ends the session in the
  browser, and `bluebanquise_webui_https_only` keeps WebUI passwords off plain HTTP: see
  [WebUI security](../../README.md#webui-security).

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `bluebanquise_supervision_checks` | `{}` | What to check, per group, see above |
| `bluebanquise_supervision_ssh_username` | `bluebanquise` | Default remote user |
| `bluebanquise_supervision_ssh_host_key_checking` | `"off"` | SSH host keys of hosts: `"off"`, `accept-new` or `strict`, see [SSH host keys](#ssh-host-keys) |
| `bluebanquise_supervision_ssh_known_hosts_file` | not set | known_hosts file (absolute path) of the `strict` mode, keys listed under inventory host names |
| `bluebanquise_supervision_bmc_ca_bundle` | not set | CA bundle (absolute path) checking the certificates of Redfish BMCs; not set: not checked |
| `bluebanquise_supervision_loop_interval` | `1800` | Seconds between two regular probe passes of all hosts |
| `bluebanquise_supervision_thread_pool_size` | `100` | Hosts probed in parallel |
| `bluebanquise_supervision_ssh_gate_timeout` | `10` | SSH connection timeout (seconds) |
| `bluebanquise_supervision_ssh_probe_timeout` | `60` | Timeout of a remote probe, and of the drift data gathering |
| `bluebanquise_supervision_local_probe_timeout` | `60` | Timeout of a local probe |
| `bluebanquise_supervision_action_timeout` | `60` | Timeout of an action |
| `bluebanquise_supervision_api_port` | `8091` | REST API and WebUI port, on `127.0.0.1` |
| `bluebanquise_webui_packs` | this pack only | Packs of the WebUI left menu: `name`, `label`. Shared by all packs |
| `bluebanquise_supervision_exporter_bind` / `_exporter_port` | `127.0.0.1` / `9810` | Prometheus exporter address |
| `bluebanquise_webui_users` | `[]` | WebUI users: `name`, `password_hash`, `role` (`viewer`, `operator`, `admin`) and/or `groups`. Shared by all packs |
| `bluebanquise_webui_roles`, `bluebanquise_webui_bindings` | `{}`, `[]` | Custom roles and bindings, see [Access](../bluebanquise_federator/README.md#access). Shared by all packs |
| `bluebanquise_webui_login_max_failures` | `10` | Failed logins of one client address within `bluebanquise_webui_login_failure_window` before it gets 429. Shared by all packs, see [WebUI security](../../README.md#webui-security) |
| `bluebanquise_webui_login_failure_window` | `300` | Seconds over which failed logins are counted. Shared by all packs |
| `bluebanquise_webui_https_only` | `false` | Redirect plain HTTP to HTTPS and send HSTS. Needs TLS set up first. Shared by all packs |
| `bluebanquise_supervision_sudoers_commands` | `[]` | Commands the daemons user may run with sudo: full paths (as root), or `command` and `runas`, see [Actions](#actions) |
| `bluebanquise_supervision_log_level` | `INFO` | Daemons log level |
| `bluebanquise_supervision_enable_services` | `bb_enable_services`, else `true` | Enable services at boot |
| `bluebanquise_supervision_start_services` | `bb_start_services`, else `true` | Start (and restart on change) services |

## Debugging

Each daemon logs to the journal (`journalctl -u bluebanquise-supervision-probe`). A probe job that
stays `running`: look for its request file in `/var/lib/bluebanquise-supervision/requests/` (still
there: the probe daemon did not read it, is it running?) and for the job id in the journal of the
probe daemon. To see every SSH
command run, start a daemon by hand with `--log-level DEBUG`, as root (it switches to the
`bluebanquise-supervision` user itself), after stopping its service.

WebUI: each page is one file of `/usr/lib/bluebanquise/bluebanquise-supervision/webui/templates/`,
with its HTML and its JavaScript. Fields of a page have an `id`, filled one by one by a `load`
function from the REST API. Errors of the REST API are shown in the top right corner of the page,
and in the browser console (F12). Any REST API call can be replayed with `curl` (see
[REST API](#rest-api)).
