# Changelog of the bluebanquise.management collection

## Unreleased

### Security

- WebUI packs: scripts call the REST API with tokens of their own (`Authorization: Bearer`, API
  routes only): local API tokens in `local` mode (`bluebanquise_webui_api_tokens`, stored as
  hashes, with groups and a last day; `webui_auth.py token <name>`), and the identity provider's
  access tokens in `oidc` mode (`bluebanquise_webui_oidc_api_tokens`, checked by Apache).
  Bindings may name a `client` instead of a group. OpenAPI descriptions declare Bearer.
- WebUI packs: `bluebanquise_webui_auth: oidc` logs users in with the site's identity provider
  through Apache's `mod_auth_openidc` (installed by the roles); its groups give access through the
  bindings, sessions end after an idle time and a maximum duration, Log out ends the identity
  provider's session too. In that mode local users work only on an emergency listener bound to
  `127.0.0.1` (`bluebanquise_webui_emergency_port`, reached through SSH), each use logged. The
  roles refuse `oidc` mode without HTTPS only. An OIDC lab (Dex, LDAP) is in
  `resources/workflow/oidc_lab/`.
- WebUI packs: every WebUI daemon listens on a Unix socket in `/run/bluebanquise-webui/` that only
  Apache and the WebUI daemons can open (group `bluebanquise-webui-proxy`), no longer on a
  loopback port. **The `bluebanquise_<pack>_api_port` variables are removed.**
- WebUI packs: access by permission instead of three levels. Every route needs one permission
  (`cluster.read`, `hosts.read`, `slurm.drain`, `operation.power`...); built-in roles `viewer`,
  `operator` and `admin` keep their former meaning, custom roles in `bluebanquise_webui_roles`.
  Users may have `groups`; `bluebanquise_webui_bindings` give a role to a group on every host or
  on inventory groups and nodesets, until a date. Requests outside the scope are refused (whole,
  for several hosts), lists are filtered, pages show only the allowed actions, AUDIT lines name
  the permission. My access (user menu) and the Access page of the federator show who can do
  what. OpenAPI descriptions give `x-bluebanquise-permission` instead of `x-bluebanquise-level`.
- WebUI packs: failed logins are throttled per client address
  (`bluebanquise_webui_login_max_failures`, `bluebanquise_webui_login_failure_window`), a Log out
  button ends the session in the browser, and `bluebanquise_webui_https_only` redirects plain
  HTTP to HTTPS and sends HSTS. The user name `logout` is now reserved.
- bluebanquise_supervision: SSH host keys of probed hosts can be checked
  (`bluebanquise_supervision_ssh_host_key_checking`: `"off"` by default, `accept-new`, `strict`),
  with `bluebanquise-supervision forget-host-key <nodeset>` after a reinstall.
- bluebanquise_supervision: `check_bmc` passes the IPMI password through `IPMI_PASSWORD`
  (`ipmitool -E`), never on the command line, and checks Redfish certificates when
  `bluebanquise_supervision_bmc_ca_bundle` is set.
- bluebanquise_supervision: `bluebanquise_supervision_sudoers_commands` entries can name the user
  a command runs as (`command`, `runas`). The documented drain action uses the Slurm node wrapper
  as the SlurmUser instead of `scontrol` as root. The role warns about broad sudo commands.

### Packaging

- `community.general` dependency bounded to `>=9.0.0,<15.0.0`, `meta/runtime.yml` requires
  ansible-core 2.15 or later (2.14, shipped by RHEL 9, works with a warning), bytecode left out
  of builds, this changelog.

### Development

- CI (flake8, yamllint, ansible-lint, duplicated files check, unit tests on Python 3.9 and 3.13),
  the duplicated files check and the federator fake pack in `resources/workflow/`.

## 0.1.0

First version of the collection, with four WebUI packs sharing one login:

- `bluebanquise_federator`: cluster overview, the entry point of the WebUI.
- `bluebanquise_operation`: power and next boot device of hosts through their BMC, console logs.
- `bluebanquise_slurm`: state of the Slurm nodes, drain and resume.
- `bluebanquise_supervision`: health probes, drift check, events, maintenance and a Prometheus
  exporter.
