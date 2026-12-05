# BlueBanquise federator

## Description

This role installs the **cluster overview** of the BlueBanquise WebUI packs, at
`http://<management host>/webui/cluster/`, and makes `http://<management host>/webui/` open it.

Each WebUI pack of the `bluebanquise.management` collection (Supervision, and the next ones) shows
one view of the cluster. The federator puts them side by side:

* **Overview**: one tile per pack, with the state of the cluster seen by that pack and the age of
  its data, then the **cluster map**: one small square per host of the inventory, grouped by
  function group, colored by the states given by every pack. Hover a square to read what each
  pack says about the host, click it to open the host page.
* **Host page**: one tile per pack, with the state of the host in that pack. Click a tile to open
  the page of the host in that pack. Below, the inventory facts of the host: groups and network
  interfaces.
* **Packs page**: for each pack, reachable or not, its version, its contract version, the age of
  its data and its refresh period. Look here first when a page shows "unavailable" or old data,
  and copy this table in a bug report.

The federator holds no data and no secret, and never calls the other packs itself: its pages are
filled by the browser, which calls the API of each pack with the user's own login. A pack that is
stopped or slow shows "unavailable" in its tile (after 10 seconds at most), and the rest of the
page works.

It runs one daemon, `bluebanquise-federator`, as the dedicated unprivileged
`bluebanquise-federator` user, served by the Apache of the `http_server` role.

## Instructions

### 1. Apply http_server first

The WebUI is served by the Apache of the `bluebanquise.infrastructure.http_server` role: apply it
on the host before this role (the role checks it). The daemon itself listens on `127.0.0.1` only.

### 2. List the packs

The packs of the left menu, the tiles of the overview and the rows of the packs page all come from
one inventory variable, shared by all WebUI packs. Set it once, for example in
`group_vars/all`. The federator is the entry named `cluster`, written first by convention. The
order of the list is the order of the menu, the cards, About and the API explorer; the recommended
one is supervision, operation, then slurm:

```yaml
bluebanquise_webui_packs:
  - name: cluster              # URL is /webui/<name>/
    label: Cluster overview
  - name: supervision
    label: Supervision
  - name: operation
    label: Operation
  - name: slurm
    label: Slurm
```

When not set, the menu shows only the federator, and the overview has no tile.

### 3. Users

Users are shared by all WebUI packs: see the `bluebanquise_webui_users` variable in the
[bluebanquise_supervision README](../bluebanquise_supervision/README.md#3-create-webui-users).
Levels in the federator:

| Page | Level |
|------|-------|
| Overview (`/webui/cluster/`), packs page | `viewer` |
| Host pages | `operator` |

A viewer sees the overview and the cluster map, without links to host pages.

### 4. Apply the role

```yaml
- name: Management host
  hosts: management1
  roles:
    - role: bluebanquise.infrastructure.http_server
    - role: bluebanquise.management.bluebanquise_federator
    - role: bluebanquise.management.bluebanquise_supervision
```

## Several clusters

The WebUI can show other BlueBanquise clusters, each with its own management host, WebUI packs,
users and BlueBanquise version: the cluster list of the top bar links to each one, and shows its
state when opened; About lists their versions and compatibility. Actions stay on each cluster's
own pages.

The browser reads the other clusters directly, with the login it holds for each one: this
federator holds no password and calls nothing. Two settings, one on each side:

* on this cluster, the clusters to show (the WebUI base address of each):

```yaml
bluebanquise_webui_clusters:
  - name: hpc2
    label: HPC 2
    url: https://mgmt2.example.com/webui/
```

* on each cluster shown, the WebUI addresses allowed to read its summaries (here, this cluster's),
  exact `scheme://host[:port]`, no wildcard. Shared by all its packs:

```yaml
bluebanquise_webui_allowed_origins:
  - https://mgmt1.example.com
```

A listed address may only read the summaries (`GET /webui/<pack>/api/summary`) and the pack list
(`GET /webui/cluster/api/packs`), with the user's own login and level on that cluster. Writes are
never allowed from another address. Nothing is allowed when the list is empty (the default).

**Cluster list.** Every page of every pack then shows a cluster button in the top bar, next to
Display: this cluster's name (`bluebanquise_webui_cluster_label`) and a list linking to every
cluster's overview. As every page shows it, set `bluebanquise_webui_clusters` and
`bluebanquise_webui_cluster_label` for all the packs (in the inventory, like `bluebanquise_webui_packs`).

**Connect.** A cluster starts "not connected" in the list: browsers send a login to another
address only when it asks for one, and the WebUI never makes a login window appear unasked. Connect
in the list asks for it: the browser reuses the login of that cluster's WebUI if it is open in
another tab, or shows its login window once. Its state then shows until the browser is closed. Firefox keeps logins
separate per site: for clusters on different domains, it asks the login once on the overview even
if the other WebUI is open.

**HTTPS.** If this WebUI is HTTPS, the other clusters must be too: a browser blocks HTTP reads from
an HTTPS page (the role refuses such a cluster when `bluebanquise_webui_https_only` is set).

**Compatibility.** A pack of another cluster speaking another contract is not used for its state. A
BlueBanquise version outside `bluebanquise_webui_compatible_bluebanquise` (default `>=3.0,<4.0`) is
shown with a warning, and used. About lists every cluster and its packs with their versions.

## How the map is colored

Each pack gives a state for the hosts it knows: `ok`, `error`, `maintenance` or `unknown`. The
square of a host takes the most important state given by the packs:

1. `maintenance` (blue): someone works on the host, an error is then expected;
2. `error` (red): something needs an action;
3. `unknown` (grey): a pack does not know the state, or its data is old;
4. `ok` (green): every pack says ok.

A pack that has nothing to say about a host (a storage server in a Slurm pack) does not count.
A host that no pack knows is grey. A pack that does not answer is not used: it is listed above the
map ("Not on the map: ..."), and its tile says "unavailable".

**Old data turns grey**, never stays green: data older than 3 times the refresh period of its
pack (for Supervision, its probe loop interval) is shown as "old data". Ages are computed with
the clock of the browser: keep the clocks of the admins' computers right.

## Summary contract

Every pack answers two routes for the federator (contract version 1), read by the browser:

* `GET /webui/<pack>/api/summary` (viewer level): the state of the cluster and of every host:

```
{"contract": 1, "pack": "supervision", "version": "1.1.0", "as_of": 1794746670, "refresh": 1800,
 "cluster": {"state": "error", "text": "510 ok, 2 error",
             "facts": [{"value": 510, "label": "ok", "state": "ok"}, {"value": 2, "label": "error", "state": "error"},
                       {"value": 0, "label": "maintenance", "state": "maintenance"}, {"value": 0, "label": "unknown", "state": "unknown"}]},
 "hosts": {"c001": {"state": "ok", "text": "ok", "url": "hosts/c001", "as_of": 1794746670}}}
```

* `GET /webui/<pack>/api/hosts/<host>/summary` (operator level): the same entry for one host, plus
  `contract` and `refresh`. `404` (as JSON) when the pack has nothing to say about the host.

`as_of` is the time of the data, in seconds since 1970, `refresh` the seconds between two
refreshes of the data, `facts` the numbers of `text` as data for the pack cards (`value`, `label`,
`state`, or `null` for a neutral fact, and `total` for a share), `url` the page of the host in the
pack (relative to the pack). Fields are only ever added: an incompatible change would be
`"contract": 2`, reported on the packs page.

## REST API

The API is described in OpenAPI 3.1 by [files/openapi.yaml](files/openapi.yaml), installed with the
pack and served at `GET /webui/cluster/api/openapi.yaml` (viewer level). Browse and try it in the
API explorer of the federator, `/webui/cluster/api-docs`. Each operation gives its level in
`x-bluebanquise-level`. A client can be generated from it, for example with
`openapi-python-client generate --path openapi.yaml --config config.yaml`, where `config.yaml`
holds `content_type_overrides: {application/yaml: text/plain}` (the generator does not know YAML
answers).

Routes below are relative to `http://<management host>/webui/cluster/`. All of them need HTTP
basic authentication.

| Method | Route | Level | Description |
|--------|-------|-------|-------------|
| GET | `/api/hosts` | viewer | Hosts of the inventory, with their function group |
| GET | `/api/hosts/<host>` | operator | Groups and network interfaces of a host |

## API explorer

`/webui/cluster/api-docs` (viewer level, **API explorer** in the menu) shows the REST API of every
pack of `bluebanquise_webui_packs`, from the OpenAPI description each pack serves
(`GET /webui/<pack>/api/openapi.yaml`). Choose the pack in the list (`?pack=<name>` in the address
selects one). **Try it out** sends real requests to the pack, with the login of the browser: the
level of the user, JSON-only writes and the failed logins throttling apply, and write operations
really act on the cluster (with their AUDIT line). A stopped pack only shows its own load error.

The page uses Swagger UI, vendored in `files/webui/static/swagger-ui/` so that it works without
Internet access. It never contacts another address (`validatorUrl` is off).

Checked with Chromium 158 and Firefox 161 against the four real pack daemons on one address:
- every pack renders its operations;
- as operator, Try it out of `GET /api/hosts` gives 200, and of `POST /api/drain` gives 202 with
  an AUDIT `ok` line;
- as viewer, `POST /api/drain` gives 403 with an AUDIT `refused` line;
- a stopped pack shows "Fetch error" for itself only;
- no request leaves the WebUI address (Chromium network log).

Not checked with Safari.

To update Swagger UI (for example after a security release):

1. Download `swagger-ui-dist` from the npm registry:
   `curl -O https://registry.npmjs.org/swagger-ui-dist/-/swagger-ui-dist-<version>.tgz`. Check
   that `openssl dgst -sha512 -binary <tgz> | base64` matches the `integrity` value given by
   `https://registry.npmjs.org/swagger-ui-dist/<version>` (`dist.integrity`).
2. From `package/` of the tarball, copy `swagger-ui-bundle.js`, `swagger-ui-bundle.js.LICENSE.txt`,
   `swagger-ui.css`, `LICENSE` and `NOTICE` into `files/webui/static/swagger-ui/`, unchanged.
3. Update `VERSION`: version, tarball URL, integrity, and the `sha256sum` lines of the five files
   (the unit tests check them).
4. Check the explorer in a browser: every pack renders, Try it out works.

## Files

| Path | Content |
|------|---------|
| `/etc/bluebanquise/bluebanquise-federator/bluebanquise-federator.yml` | Settings (port, prefix, packs of the menu) |
| `/etc/bluebanquise/bluebanquise-federator/hosts.yml` | Hosts of the inventory, with their groups and network interfaces |
| `/etc/bluebanquise/webui/users.yml` | WebUI users, levels and password hashes, shared by all WebUI packs |
| `/usr/lib/bluebanquise/bluebanquise-federator/` | Shared Python code (`lib/`), WebUI files (`webui/templates/` pages, `webui/static/` CSS and JavaScript) |
| `/usr/sbin/bluebanquise-federator` | The daemon |
| `<Apache configuration folder>/bluebanquise-webui-federator.conf` | Apache proxy to the daemon, under `/webui/cluster/`, and the `/webui/` redirection |

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `bluebanquise_federator_api_port` | `8090` | WebUI daemon port, on `127.0.0.1` |
| `bluebanquise_webui_packs` | the federator only | Packs of the menu and of the tiles: `name`, `label`. Shared by all packs |
| `bluebanquise_webui_users` | `[]` | WebUI users: `name`, `password_hash`, `role`. Shared by all packs |
| `bluebanquise_webui_login_max_failures` | `10` | Failed logins of one client address within `bluebanquise_webui_login_failure_window` before it gets 429. Shared by all packs, see [WebUI security](../../README.md#webui-security) |
| `bluebanquise_webui_login_failure_window` | `300` | Seconds over which failed logins are counted. Shared by all packs |
| `bluebanquise_webui_https_only` | `false` | Redirect plain HTTP to HTTPS and send HSTS. Needs TLS set up first. Shared by all packs |
| `bluebanquise_webui_clusters` | `[]` | Other clusters: `name`, `label`, `url` (WebUI base address), for the cluster list of the top bar and About. Shared by all packs. See [Several clusters](#several-clusters) |
| `bluebanquise_webui_cluster_label` | `This cluster` | Name of this cluster in the cluster list of the top bar. Shared by all packs |
| `bluebanquise_webui_allowed_origins` | `[]` | WebUI addresses (`scheme://host[:port]`) of other clusters allowed to read the summaries. Shared by all packs |
| `bluebanquise_webui_compatible_bluebanquise` | `>=3.0,<4.0` | BlueBanquise core versions this WebUI supports, shown in About. Shared by all packs |
| `bluebanquise_federator_log_level` | `INFO` | Daemon log level |
| `bluebanquise_federator_enable_services` | `bb_enable_services`, else `true` | Enable the service at boot |
| `bluebanquise_federator_start_services` | `bb_start_services`, else `true` | Start (and restart on change) the service |

## Debugging

* A tile says "unavailable": its error tells why. `HTTP error 503`: the daemon of the pack is
  stopped (`systemctl status bluebanquise-<pack>-api`). `HTTP error 404`: the pack is in
  `bluebanquise_webui_packs` but not installed on this host. `not reachable (signal timed out)`:
  the pack did not answer within 10 seconds.
* The daemon logs to the journal: `journalctl -u bluebanquise-federator`. To start it by hand,
  stop the service, then run it as its user:
  `sudo -u bluebanquise-federator /usr/sbin/bluebanquise-federator --log-level DEBUG`.
* Each page is one file of `/usr/lib/bluebanquise/bluebanquise-federator/webui/templates/`, with its
  HTML and its JavaScript. Fields of a page have an `id`, filled one by one by a `load` function.
  Every call of a page can be replayed with `curl`, for example
  `curl -u jdoe http://127.0.0.1/webui/supervision/api/summary`.
