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
on the host before this role (the role checks it). The daemon itself listens on a Unix socket, `/run/bluebanquise-webui/cluster.sock`, that only Apache and the WebUI daemons can open (group `bluebanquise-webui-proxy`): no network port.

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

### 3. Users and access

Users are shared by all WebUI packs: see the `bluebanquise_webui_users` variable in the
[bluebanquise_supervision README](../bluebanquise_supervision/README.md#3-create-webui-users).
Who can do what is described in [Access](#access) below. In the federator, the overview, the packs
page and the API explorer need `cluster.read`, host pages `hosts.read` on the host, and the Access
page `access.read`. The map links only the hosts whose page the user may open.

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
(`GET /webui/cluster/api/packs`), with the user's own login and permissions on that cluster. Writes are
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

## Access

Every route of every pack needs one **permission**. Permissions are grouped in **roles**, and
**bindings** give a role to a **group** of users on some hosts. Everything is set in the inventory,
once for all packs, and read by the packs without restart. Nothing can be changed from the WebUI.

### Permissions

| Permission | Allows | Pack |
|------------|--------|------|
| `cluster.read` | Cluster overview and map, packs page, API explorer, summaries and API descriptions | all |
| `hosts.read` | Pack pages, host pages, hosts, jobs, events | all |
| `supervision.annotate` | Notes, acknowledging an error | supervision |
| `supervision.maintenance` | Starting and stopping a maintenance, probing now | supervision |
| `slurm.drain` | Drain and resume | slurm |
| `operation.console` | Console logs | operation |
| `operation.power` | Power on, off, reset | operation |
| `operation.boot` | Next boot device | operation |
| `access.read` | The Access page (who can do what) | federator |

Static files and My access only need a login.

### Roles

| Role | Permissions |
|------|-------------|
| `viewer` | `cluster.read` |
| `operator` | every permission but `access.read` |
| `admin` | every permission |

These built-in roles keep the meaning of the former levels: an inventory with only `role:` users
works as before, admins can also read the Access page. Custom roles are lists of permissions, in
`bluebanquise_webui_roles`. A role without `cluster.read` gets a warning from the role: its members
can not open the cluster overview.

### Bindings and scopes

A binding gives a role to a group (`group`), or to a script's identity (`client`: an identity
provider client id or a local API token name, see [API tokens](#api-tokens); it matches only
requests made with a token, never a person), on `hosts`: absent (or `all`) for every host, or a list
of inventory groups (`@name`) and nodesets (`c[001-064]`, names, ranges and lists). `until` ends the
binding after that day (UTC), without redeploying. A user has every permission of the bindings of
their groups, each on the union of their scopes; a user's own `role` is a binding of that role on
every host. `cluster.read` and `access.read` are about the whole cluster: a binding giving them
gives them whatever its hosts. Local users list their groups in `bluebanquise_webui_users`.

<!-- access-example: checked by tests/test_webui_access_role.py -->
```yaml
bluebanquise_webui_users:
  - name: jdoe
    password_hash: "scrypt:32768:8:1$..."
    role: operator                      # operator on every host, as before
  - name: gpu1
    password_hash: "scrypt:32768:8:1$..."
    groups: [gpu-team]

bluebanquise_webui_roles:
  slurm-operator: [cluster.read, hosts.read, slurm.drain]

bluebanquise_webui_bindings:
  - group: hpc-ops
    role: operator                      # every host
  - group: gpu-team
    role: slurm-operator
    hosts: ["@mg_gpu", "gpu[01-04]"]
  - group: hw-vendor
    role: operator
    hosts: ["@rack_r12"]
    until: "2027-01-31"
```

How the scope applies:

* A request about one host (its page, its notes, its console) is refused (`403`) when the
  permission does not cover the host.
* A request on several hosts (drain, resume, power, boot) is refused whole when any host is outside
  the scope, naming those hosts: nothing is done.
* Host lists and job lists show only the hosts of the `hosts.read` scope, and the jobs whose hosts
  are all in it. The summaries stay whole: anyone with `cluster.read` sees the state of every host
  on the map.
* Pages show only the actions the user may run on the hosts shown.

Inventory groups are expanded to their hosts when a pack role runs (in
`/etc/bluebanquise/webui/access.yml`): after changing the inventory groups, run a pack role.
Nodesets need no run. A binding with an unknown role, an unknown inventory group, an invalid
nodeset or date fails the role; a hand-edited `access.yml` with such an entry is ignored by the
packs for that entry only (logged as an error).

### Seeing access

* **My access**, in the user menu of every page: your groups, roles, permissions and the hosts they
  cover (`GET /webui/cluster/api/me`).
* **Access** (`/webui/cluster/access`, `access.read`, in the menu): every binding, expired ones
  marked, every role, and "who can do this on a host" (`GET /webui/cluster/api/access`,
  `GET /webui/cluster/api/access/who?permission=operation.power&host=c001`). Group members are
  listed for local users only.

Every `AUDIT` line names the permission used, and for a request refused for its scope, the hosts
outside it (`outside`).

## Login with an identity provider

By default (`bluebanquise_webui_auth: local`) the WebUI asks for the users and passwords of
`bluebanquise_webui_users`. With `bluebanquise_webui_auth: oidc`, the site's identity provider
(IdP: Keycloak, Microsoft Entra ID, Okta, Authentik, Dex...) logs users in, with its own
passwords, MFA and policies, and its groups give access through the
[bindings](#bindings-and-scopes). The packs never see a password.

```
browser --> Apache + mod_auth_openidc --(user, groups)--> packs (Unix sockets, Apache only)
              |  login, session, logout
              v
         identity provider (OpenID Connect)
```

* Apache's `mod_auth_openidc` (installed by the roles: `mod_auth_openidc` on RHEL and Rocky 9,
  `libapache2-mod-auth-openidc` on Debian and Ubuntu, `apache2-mod_auth_openidc` on SLES 15)
  sends a browser without session to the IdP, and back once logged in (authorization code flow
  with PKCE). One session covers every pack of the host.
* Apache gives the packs the user name and groups from the IdP's claims, in headers it removes
  from every client request first. The packs listen on Unix sockets only Apache can open, so
  nobody else can send these headers.
* The session ends after `bluebanquise_webui_oidc_session_idle` seconds without request and
  `bluebanquise_webui_oidc_session_max` seconds in all. A page whose session ended says so, with a
  Log in again button.
* Log out ends the WebUI session and calls the IdP's logout (when it offers one), then shows the
  logged-out page. Switch user does the same, then asks for a new login. IdPs with back-channel
  logout can end WebUI sessions themselves: register
  `https://<WebUI host>/webui/oidc-callback?logout=backchannel` at the IdP.
* Other clusters: the cluster list and About show them as links, without their state, until
  single sign-on across clusters (a later change).
* Not yet: asking for a fresh MFA login before power, boot or console actions (a later change);
  meanwhile the IdP can require MFA for every login.

### Setting up

1. Register a **confidential OpenID Connect client** at the IdP, with the redirect URI
   `https://<WebUI host>/webui/oidc-callback`, the authorization code flow, and the groups of the
   users in the ID token or user info:
   * **Keycloak**: client authentication on, standard flow; a client scope `groups` with a "Group
     Membership" mapper (claim `groups`, "Full group path" off), added to the client.
   * **Microsoft Entra ID**: an app registration, a client secret, and either the groups claim
     (`groups`, group object ids, at most 200 groups per user) or app roles assigned to groups
     (`bluebanquise_webui_oidc_groups_claim: roles`, recommended); the user claim
     `preferred_username` (the UPN) or `oid`.
   * **Sites with only LDAP, FreeIPA or Active Directory**: run [Dex](https://dexidp.io) with its
     LDAP connector as the IdP. `resources/workflow/oidc_lab/dex.yaml` is a working example.
2. Set up TLS for the WebUI and `bluebanquise_webui_https_only: true`: in `oidc` mode the roles
   refuse plain HTTP (session cookies).
3. Set the variables, the secrets in an Ansible vault, and the bindings with the IdP's group names:

   ```yaml
   bluebanquise_webui_auth: oidc
   bluebanquise_webui_oidc_issuer: https://sso.example.com/realms/hpc
   bluebanquise_webui_oidc_client_id: bluebanquise-webui
   bluebanquise_webui_oidc_client_secret: "{{ vault_webui_oidc_client_secret }}"
   bluebanquise_webui_oidc_crypto_passphrase: "{{ vault_webui_oidc_crypto_passphrase }}"
   bluebanquise_webui_emergency_port: 8443
   bluebanquise_webui_bindings:
     - group: hpc-ops
       role: operator
   ```

4. Run every pack role (the Apache login file is shared, and must be the same everywhere).

Group names are matched exactly, a comma inside a group name splits it in two. Rollback:
`bluebanquise_webui_auth: local` and run the roles.

### Emergency access

When the IdP is down, local users of `bluebanquise_webui_users` can still log in, on an emergency
listener: set `bluebanquise_webui_emergency_port` (off by default). It listens on `127.0.0.1`
only, so it is reached through SSH, from an admin's machine:

```
ssh -L 8443:127.0.0.1:8443 <management host>
# then open http://localhost:8443/webui/
```

The pages and permissions are the same; the packs ask for a local user's password (HTTP Basic,
with the failed logins throttling) and log every use as a warning (`Emergency login: local user
...`, at most every 10 minutes per user and pack). In `oidc` mode local users can not log in
anywhere else: keep only emergency accounts in `bluebanquise_webui_users`.

To try all this locally: [OIDC lab](../../../../resources/workflow/oidc_lab/README.md).

## API tokens

Scripts and tools call the REST API (`/webui/<pack>/api/...`, never the pages) with a token of
their own, `Authorization: Bearer <token>`, instead of a person's password. A token gets the
permissions of the bindings of its groups, or of a binding naming its client; AUDIT lines and My
access name it `token:<name>` or `client:<client id>`.

### Local mode: local API tokens

Make a token and its hash on any host with the collection (the token is shown once):

```
/usr/lib/bluebanquise/venv/bin/python3 /usr/lib/bluebanquise/bluebanquise-federator/lib/webui_auth.py token backup
```

Give the token to the script (its secret store), and only the hash to the inventory:

```yaml
bluebanquise_webui_api_tokens:
  - name: backup
    token_hash: "sha256:83e5..."
    groups: [readers]               # optional: or a binding with client: backup
    until: "2027-06-30"             # optional: last day (UTC)
```

```
curl -H "Authorization: Bearer $TOKEN" https://<management host>/webui/slurm/api/hosts
```

Only the hash is stored (`users.yml`). A token works from the next request after a pack role run,
and stops at once when removed. A wrong token gets 401 and counts as a failed login of the
address. In `oidc` mode local tokens are refused: use the identity provider's.

### oidc mode: identity provider tokens

Scripts get access tokens from the identity provider (client credentials flow), and Apache checks
them: signature with the identity provider's keys, expiry, issuer and audience (the WebUI client
id, or `bluebanquise_webui_oidc_api_audience`). Browser sessions keep working on the same
addresses.

```yaml
bluebanquise_webui_oidc_api_tokens: true
bluebanquise_webui_oidc_jwks_uri: https://sso.example.com/realms/hpc/protocol/openid-connect/certs
bluebanquise_webui_bindings:
  - client: nightly-drain           # the script's client id (claim azp)
    role: slurm-operator
    hosts: ["@mg_gpu"]
```

* **Keycloak**: a confidential client per script with "Service accounts roles" on; an audience
  mapper adding `bluebanquise-webui` to its access tokens; give access by putting its service
  account user in a group (groups mapper) or by a `client` binding. Keys:
  `<issuer>/protocol/openid-connect/certs`.
* **Microsoft Entra ID**: an app registration per script with a secret or certificate, granted an
  app role of the WebUI's app registration; the WebUI app's `accessTokenAcceptedVersion` set to 2
  (so the issuer matches); scripts ask for `<WebUI client id>/.default`; the roles claim gives the
  groups (`bluebanquise_webui_oidc_groups_claim: roles`). Keys:
  `https://login.microsoftonline.com/<tenant>/discovery/v2.0/keys`.
* **Dex** (2.46 or later for client credentials): a static client per script, listed in the WebUI
  client's `trustedPeers`; scripts ask for the scope
  `openid audience:server:client_id:<WebUI client id>`; machine tokens carry no groups, so use
  `client` bindings. Keys: `<issuer>/keys`.

```
TOKEN=$(curl -s -u nightly-drain:$SECRET -d grant_type=client_credentials \
  -d "scope=openid audience:server:client_id:bluebanquise-webui" https://sso.example.com/dex/token | jq -r .access_token)
curl -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"hosts": "gpu[01-04]", "reason": "nightly"}' https://<management host>/webui/slurm/api/drain
```

An identity provider token can not be revoked before its expiry: keep script token lifetimes short
at the identity provider; removing the client's binding or group takes effect at once. Apache's
`mod_auth_openidc` marks this token checking as deprecated in favour of `mod_oauth2` (not packaged
on every supported OS yet): only the shared Apache file would change.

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

* `GET /webui/<pack>/api/summary` (`cluster.read`): the state of the cluster and of every host:

```
{"contract": 1, "pack": "supervision", "version": "1.1.0", "as_of": 1794746670, "refresh": 1800,
 "cluster": {"state": "error", "text": "510 ok, 2 error",
             "facts": [{"value": 510, "label": "ok", "state": "ok"}, {"value": 2, "label": "error", "state": "error"},
                       {"value": 0, "label": "maintenance", "state": "maintenance"}, {"value": 0, "label": "unknown", "state": "unknown"}]},
 "hosts": {"c001": {"state": "ok", "text": "ok", "url": "hosts/c001", "as_of": 1794746670}}}
```

* `GET /webui/<pack>/api/hosts/<host>/summary` (`hosts.read` on the host): the same entry for one host, plus
  `contract` and `refresh`. `404` (as JSON) when the pack has nothing to say about the host.

`as_of` is the time of the data, in seconds since 1970, `refresh` the seconds between two
refreshes of the data, `facts` the numbers of `text` as data for the pack cards (`value`, `label`,
`state`, or `null` for a neutral fact, and `total` for a share), `url` the page of the host in the
pack (relative to the pack). Fields are only ever added: an incompatible change would be
`"contract": 2`, reported on the packs page.

## REST API

The API is described in OpenAPI 3.1 by [files/openapi.yaml](files/openapi.yaml), installed with the
pack and served at `GET /webui/cluster/api/openapi.yaml` (`cluster.read`). Browse and try it in the
API explorer of the federator, `/webui/cluster/api-docs`. Each operation gives its permission in
`x-bluebanquise-permission`. A client can be generated from it, for example with
`openapi-python-client generate --path openapi.yaml --config config.yaml`, where `config.yaml`
holds `content_type_overrides: {application/yaml: text/plain}` (the generator does not know YAML
answers).

Routes below are relative to `http://<management host>/webui/cluster/`. All of them need HTTP
basic authentication.

| Method | Route | Permission | Description |
|--------|-------|------------|-------------|
| GET | `/api/hosts` | `cluster.read` | Hosts of the inventory, with their function group, and `readable`: the user may open the host page |
| GET | `/api/hosts/<host>` | `hosts.read` | Groups and network interfaces of a host |
| GET | `/api/me` | login | The user's groups, roles, permissions and their scopes |
| GET | `/api/access` | `access.read` | Every role and binding, expired bindings marked |
| GET | `/api/access/who` | `access.read` | `?permission=...&host=...`: the groups and local users having it there |

## API explorer

`/webui/cluster/api-docs` (`cluster.read`, **API explorer** in the menu) shows the REST API of every
pack of `bluebanquise_webui_packs`, from the OpenAPI description each pack serves
(`GET /webui/<pack>/api/openapi.yaml`). Choose the pack in the list (`?pack=<name>` in the address
selects one). **Try it out** sends real requests to the pack, with the login of the browser: the
permissions of the user, JSON-only writes and the failed logins throttling apply, and write operations
really act on the cluster (with their AUDIT line). A stopped pack only shows its own load error.

The page uses Swagger UI, vendored in `files/webui/static/swagger-ui/` so that it works without
Internet access. It never contacts another address (`validatorUrl` is off).

Checked with Chromium 158 and Firefox 161 against the four real pack daemons on one address:
- every pack renders its operations;
- as operator, Try it out of `GET /api/hosts` gives 200, and of `POST /api/drain` gives 202 with
  an AUDIT `ok` line;
- as viewer, `POST /api/drain` gives 403 with an AUDIT `refused` line (checked with levels, before
  permissions);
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
| `/etc/bluebanquise/webui/users.yml` | WebUI users, their roles, groups and password hashes, shared by all WebUI packs |
| `/etc/bluebanquise/webui/access.yml` | Custom roles, bindings and the hosts of the inventory groups they name, shared by all WebUI packs |
| `<Apache configuration folder>/bluebanquise-webui-access.conf` | Login of every pack (mode 0600: the OIDC secrets), the emergency listener, shared by all WebUI packs |
| `/run/bluebanquise-webui/cluster.sock` | Socket of the daemon (group `bluebanquise-webui-proxy`: Apache and the WebUI daemons), declared in `/etc/tmpfiles.d/bluebanquise-webui.conf` |
| `/usr/lib/bluebanquise/bluebanquise-federator/` | Shared Python code (`lib/`), WebUI files (`webui/templates/` pages, `webui/static/` CSS and JavaScript) |
| `/usr/sbin/bluebanquise-federator` | The daemon |
| `<Apache configuration folder>/bluebanquise-webui-federator.conf` | Apache proxy to the daemon, under `/webui/cluster/`, and the `/webui/` redirection |

## Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `bluebanquise_webui_packs` | the federator only | Packs of the menu and of the tiles: `name`, `label`. Shared by all packs |
| `bluebanquise_webui_users` | `[]` | WebUI users: `name`, `password_hash`, `role` and/or `groups`. Shared by all packs |
| `bluebanquise_webui_roles` | `{}` | Custom roles: name, list of permissions. Shared by all packs, see [Access](#access) |
| `bluebanquise_webui_bindings` | `[]` | Bindings: `group`, `role`, `hosts` (absent: every host), `until`. Shared by all packs, see [Access](#access) |
| `bluebanquise_webui_auth` | `local` | `local` (users and passwords of the inventory) or `oidc` (the site's identity provider). Shared by all packs, see [Login with an identity provider](#login-with-an-identity-provider) |
| `bluebanquise_webui_oidc_issuer` | none | `oidc`: the IdP's issuer URL (its `/.well-known/openid-configuration` is read) |
| `bluebanquise_webui_oidc_client_id`, `bluebanquise_webui_oidc_client_secret` | none | `oidc`: the client registered at the IdP (secret in a vault) |
| `bluebanquise_webui_oidc_crypto_passphrase` | none | `oidc`: 16 characters or more, encrypts the session cookies (in a vault) |
| `bluebanquise_webui_oidc_scopes` | `openid profile email groups` | `oidc`: scopes asked |
| `bluebanquise_webui_oidc_user_claim`, `bluebanquise_webui_oidc_groups_claim` | `preferred_username`, `groups` | `oidc`: claims giving the user name and the groups |
| `bluebanquise_webui_oidc_session_idle`, `bluebanquise_webui_oidc_session_max` | `3600`, `28800` | `oidc`: seconds without request, and in all, before a new login |
| `bluebanquise_webui_oidc_redirect_uri` | `<bluebanquise_webui_path>/oidc-callback` | `oidc`: only behind a proxy ending TLS, `https://<WebUI host>/webui/oidc-callback` |
| `bluebanquise_webui_oidc_allow_http` | `false` | `oidc` over plain HTTP: test labs only |
| `bluebanquise_webui_emergency_port` | none | `oidc`: port of the emergency listener on `127.0.0.1` (local users, through SSH) |
| `bluebanquise_webui_path` | `/webui` | Folder of every pack's address, for the shared login file |
| `bluebanquise_webui_api_tokens` | `[]` | `local`: API tokens of scripts: `name`, `token_hash`, `groups`, `until`. Shared by all packs, see [API tokens](#api-tokens) |
| `bluebanquise_webui_oidc_api_tokens` | `false` | `oidc`: accept the identity provider's access tokens on the API |
| `bluebanquise_webui_oidc_jwks_uri` | none | `oidc` with tokens: the keys the identity provider signs its tokens with |
| `bluebanquise_webui_oidc_api_audience` | the client id | `oidc` with tokens: the audience scripts' tokens must have |
| `bluebanquise_webui_oidc_client_claim` | `azp` | `oidc` with tokens: the claim giving a script's client id |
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
