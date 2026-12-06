# Management

Management collection of roles for BlueBanquise collection set.

The `bluebanquise.infrastructure` collection deploys the cluster: provisioning, networks, base
services. This collection holds the tools used to run it once deployed: each role is a **pack**, a
few daemons with a JSON REST API and a small WebUI focused on one need.

All the WebUI packs are served by the Apache of the `bluebanquise.infrastructure.http_server`
role, under `/webui/<pack>/`, with one login for all of them. Apply `http_server` on the host
before any pack role.

## List of roles:

* [roles/bluebanquise_federator](roles/bluebanquise_federator): cluster overview, the entry point
  of the WebUI (`/webui/`): one tile per pack, the cluster map colored by every pack, host pages
  and the packs page.
* [roles/bluebanquise_operation](roles/bluebanquise_operation): power on, off, reset and next boot
  device of hosts through their BMC (with `bluebanquise-power`), and their console logs (written
  by conman), with a WebUI (`/webui/operation/`) and a REST API.
* [roles/bluebanquise_slurm](roles/bluebanquise_slurm): state of the Slurm nodes, drain (with a
  reason) and resume, with a WebUI (`/webui/slurm/`) and a REST API. Its WebUI never gets Slurm
  administrator rights: one root-owned wrapper, run by a separate daemon user through one sudo
  rule.
* [roles/bluebanquise_supervision](roles/bluebanquise_supervision): health probes, drift check,
  events and maintenance of every host, with a WebUI (`/webui/supervision/`), a REST API, a command
  line tool and a Prometheus exporter.

## WebUI security

All packs share one login: the users and passwords of `bluebanquise_webui_users` (HTTP Basic,
`bluebanquise_webui_auth: local`, the default), or the site's identity provider
(`bluebanquise_webui_auth: oidc`, see
[Login with an identity provider](roles/bluebanquise_federator/README.md#login-with-an-identity-provider)).
Every pack daemon checks every request, and listens on a Unix socket only Apache can open. What
each user may do is set by [Access](roles/bluebanquise_federator/README.md#access). These
inventory variables are shared by all packs, set them once (for example in `group_vars/all`):

| Variable | Default | Description |
|----------|---------|-------------|
| `bluebanquise_webui_login_max_failures` | `10` | Failed logins of one client address within the window, after which it gets `429 Too Many Requests` |
| `bluebanquise_webui_login_failure_window` | `300` | Seconds over which failed logins are counted |
| `bluebanquise_webui_https_only` | `false` | Redirect plain HTTP requests of the WebUI to HTTPS, and send HSTS |

The failed logins and Log out below are those of the `local` mode, and of the emergency listener
of the `oidc` mode.

**Failed logins.** A client address (as seen by Apache) with too many failed logins gets `429`
and `Retry-After`, without any password check, until its oldest failures leave the window. Every
pack daemon counts on its own, in memory: an address gets at most `max_failures` tries per daemon,
and a restart forgets the counts. A user name is never locked, so nobody can lock `admin` out.
Each failure is logged with its address. When an address gets throttled, one warning lists the
user names it tried. Many users behind one address (NAT, jump host) share its count: raise the
limits if needed.

**Log out.** The Log out button, in the top right corner, makes the browser forget the WebUI password of
every pack at once (they share the address and realm). The next page asks for a user and password
again. Tested with Chromium 158 and Firefox 161. If the login window does not show up, close the
browser. The user name `logout` is reserved for this.

**HTTPS.** The browser sends the WebUI password with every request: serve the WebUI over HTTPS.
The roles do not set up TLS. Set it up in Apache (`mod_ssl` and a certificate), or in a proxy in
front of Apache that sends `X-Forwarded-Proto: https`. Then set
`bluebanquise_webui_https_only: true`: plain HTTP requests under each pack prefix are redirected
to HTTPS (`301`), and HTTPS answers carry `Strict-Transport-Security: max-age=31536000`. Until
then, every pack role warns that WebUI passwords may travel unencrypted.

HSTS makes browsers use HTTPS for this host for one year, even if HTTPS is turned off later. To go
back to HTTP, first serve `Strict-Transport-Security: max-age=0` over HTTPS for a while, so that
browsers forget it, then set `bluebanquise_webui_https_only: false`.

## Duplicated files

Some files are the same in every pack: the login module (`webui_auth.py`), the page layout
(`webui_base.html`), `bluebanquise-webui.js`, `bluebanquise-webui.css`, the users, access and
Apache login templates (`webui_users.yml.j2`, `webui_access.yml.j2`, `webui_access.conf.j2`), the
shared tasks (`versions.yml`, `webui_access_checks.yml`, `webui_sockets.yml`, `webui_apache.yml`)
and `bulma.min.css`. They are copied on purpose, not shared through a
library: each pack works on its own.

Each copy starts with a `DUPLICATED FILE` header listing every copy, itself included. A change
must be made identically in every copy, and a new pack adds its copy to the list of every copy.
`bulma.min.css` stays the untouched vendor file, without header: all files of this name must be
identical. The CI checks both, run it before committing:

```
python3 resources/workflow/check_duplicated_files.py
```

## Local demo

To try the WebUI in a browser without a cluster, run the four real packs on your machine with
demo data, from the root of the repository:

```
pip install -r tests/requirements.txt
python3 resources/workflow/webui_demo.py
```

Then open http://127.0.0.1:8180/ and log in as `admin` / `admin-pw`, `op` / `op-pw` (operator) or
`view` / `view-pw` (viewer). The demo data covers about ten hosts in various states: a host in
maintenance, an SSH host key error, a BMC error, drained and down Slurm nodes, events and console
logs. No worker or probe daemon runs, so jobs asked from the pages stay `running`. The demo keeps
the read times of its data current, as workers do, so pages never show it as old data; states and
what you do through the pages are left alone. Options: `--port`, `--bind` (127.0.0.1 by default:
the demo passwords are public), `--data <folder>` (kept after the demo; by default a temporary
folder, removed at exit) and `--frozen` (data written once, never updated: pages then show old
data after a few minutes). Stop it with Ctrl+C.

To try several clusters, run two demos that declare each other with `--peer` (each is shown as an
other cluster of the other, and allowed to read its summaries); `--bluebanquise-version` sets the
BlueBanquise version a demo reports, to see the compatibility warning:

```
python3 resources/workflow/webui_demo.py --port 8180 --peer http://localhost:8181/webui/
python3 resources/workflow/webui_demo.py --port 8181 --peer http://127.0.0.1:8180/webui/ --bluebanquise-version 2.9.0
```

Open http://127.0.0.1:8180/, then Connect on the peer's card (log in as `op` / `op-pw`).

## OIDC lab

The `oidc` login mode against a real identity provider, Dex in front of an LDAP server, with
Apache and `mod_auth_openidc` in front of the four packs, in a podman pod: see
[resources/workflow/oidc_lab](../../resources/workflow/oidc_lab/README.md).

## Testing a federator without the other packs

`resources/workflow/webui_fake_pack.py` is a fake pack, for tests only (it accepts any user): it
answers the summary routes of the federator contract with what a JSON file says, so a test can
show a pack with old data, an unknown contract or a hung daemon (stop it with `kill -STOP`). See
its header to run it behind Apache.

## Development

CI (`.github/workflows/ci.yml`) runs these checks on every pull request and on every push to
`main`. Run them from the root of the repository before committing, in a Python virtual
environment:

```
# Static analysis (same configuration as bluebanquise/bluebanquise)
pip install -r tests/requirements-lint.txt
ansible-galaxy collection install community.general
flake8 collections/management resources/workflow tests --statistics --ignore E501,E226,W503
yamllint -c .yamllint collections/
ansible-lint collections/

# Duplicated WebUI files
python3 resources/workflow/check_duplicated_files.py

# Unit tests: no root, network, Slurm or BMC needed (CI runs them on Python 3.9 and 3.13)
pip install -r tests/requirements.txt
python3 -m pytest
```

The unit tests (`tests/`) load each pack daemon from its role, with the `lib` folder of that role,
and cover the checks that protect Slurm, the BMCs and the files: users and levels, JSON writes,
audit lines, nodesets, Slurm reasons, the Slurm node wrapper, job ids, the drift check, SSH host
keys of the supervision probes, BMC credentials and the documented drain action.
