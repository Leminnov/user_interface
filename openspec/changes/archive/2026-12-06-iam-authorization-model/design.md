# Design

## Context

- Every pack daemon calls `webui_auth.check_request(ROUTE_LEVELS)` (duplicated `webui_auth.py`):
  Basic credentials against `/etc/bluebanquise/webui/users.yml` (rendered by every pack role from
  `bluebanquise_webui_users`) and `users.d/*.yml` (created by the roles, empty today), then the
  route's minimum level. Files are re-read when they change: no restart.
- Route levels today: `viewer` for summaries, OpenAPI, the federator overview, packs and API
  explorer pages, and static files; `operator` for everything else, writes included; no route
  needs `admin`.
- `allowed(user, level, host=None)` already reserves a `host` argument for scopes.
- Packs parse nodesets with ClusterShell (`NodeSet`), inside `bluebanquise-venv`, which this repo
  does not build: no new Python dependency is possible here.
- Each pack's `hosts.yml` lists the inventory hosts with their first `fn_` group only.
- The summary (`cluster.read`) carries every host's state: it draws the overview map.

## Goals / Non-Goals

**Goals:** the model of the specs (`webui-authorization`, `webui-access-page`), identical in
every pack, working with local users now and with IdP groups later without changing the model.

**Non-Goals:** IdP login, sessions, MFA, emergency accounts (`iam-oidc-login`); Bearer tokens and
machine identities (`iam-api-tokens`); single sign-on across clusters; editing access from the
WebUI; denying rules (only grants exist).

## Decisions

The exploration settled nine points. Points 4 and 7 belong to the later changes and are recorded
here so this design does not contradict them.

1. Identities and groups live in the site's IdP (confirmed).
2. OIDC only; Dex documented as the bridge for LDAP-only sites (confirmed).
3. Bindings live in the inventory, shown read-only in the WebUI (confirmed).
4. Apache `mod_auth_openidc` handles the login protocol, packs move to Unix sockets
   (`iam-oidc-login`, accepted with this design).
5. Permissions per action; built-in roles keep their meaning; custom roles allowed (accepted).
6. Scopes by inventory group or nodeset; requests on several hosts are all or nothing (accepted).
7. Scripts get IdP Bearer tokens, not `users.d` passwords (`iam-api-tokens`, accepted).
8. The summary stays whole for `cluster.read`; host details and host and job lists follow the
   `hosts.read` scope (accepted, refined: restricting the summary would break the overview map).
9. Two authentication modes, `local` (default, today's users plus groups) and `oidc`; one
   authorization model for both (confirmed).

### Permissions of the routes

| Permission | Routes |
|---|---|
| login only | `static_file` (every pack), `get_me` (federator) |
| `cluster.read` | `get_summary`, `get_openapi` (every pack); federator `get_about`, `get_packs`, `get_hosts` (map), `index_page`, `packs_page`, `api_docs_page` |
| `hosts.read` | `get_hosts`, `get_host`, `get_host_summary`, `get_jobs`, `get_job`, `index_page`, `host_page`, `job_page` (packs); operation `get_job_log`; supervision `get_host_events`; federator `get_host`, `host_page` |
| `supervision.annotate` | `post_host_note`, `post_host_acknowledge` |
| `supervision.maintenance` | `host_maintenance` (POST, DELETE), `post_host_probe` |
| `slurm.drain` | `post_drain`, `post_resume` |
| `operation.console` | `get_host_console` |
| `operation.power` | `post_power` |
| `operation.boot` | `post_boot` |
| `access.read` | federator `get_access`, `get_access_who`, `access_page` |

Pack pages need `hosts.read`, as they needed `operator`: today's viewers still see only the
overview. Alternatives: permissions per route (dozens, unreadable in bindings) or per pack and
verb (`slurm.write` would mix drain with future, riskier actions).

### Inventory and file

```yaml
bluebanquise_webui_users:
  - {name: jdoe, password_hash: "scrypt:...", role: operator}        # as today
  - {name: gpu1, password_hash: "scrypt:...", groups: [gpu-team]}
bluebanquise_webui_roles:
  slurm-operator: [cluster.read, hosts.read, slurm.drain]
bluebanquise_webui_bindings:
  - {group: hpc-ops, role: operator}                                 # all hosts
  - {group: gpu-team, role: slurm-operator, hosts: [mg_gpu, "gpu[01-04]"]}
  - {group: hw-vendor, role: operator, hosts: [rack_r12], until: 2027-01-31}
```

Every pack role renders `/etc/bluebanquise/webui/access.yml` (new duplicated template
`webui_access.yml.j2`, mode 0640, group `bluebanquise-webui`, like `users.yml`): the roles, the
bindings, and under `inventory_groups` the hosts of each inventory group a binding names, expanded
by Ansible. A scope item that is an inventory group name is a group; anything else is a nodeset.
Groups are expanded at deploy time because the packs know only one group per host and the
inventory is not on the daemons' side; alternative: render every host's groups into `hosts.yml`
(bigger, and still needing a role run after an inventory change).

A local user's `role` is turned into a binding of that role on all hosts for that user alone, so
old entries need no change.

### Evaluation

`webui_auth.py` compiles `access.yml` and the users once per file change (same mtime check as
today) into, per group, a map from permission to `NodeSet` or "all", keeping each binding's end
date. For a request: the user's groups give the active bindings (end date not past, UTC day
inclusive), whose scopes for the route's permission are merged. A host route checks the host; a
nodeset request computes the hosts outside the scope (`NodeSet` difference) and refuses with their
nodeset when not empty; lists are filtered with the scope. `check_request(ROUTE_PERMISSIONS)`
keeps its place in every daemon. Unknown permissions, roles, invalid nodesets or dates in the file
are logged and ignored (the entry gives nothing). Hosts outside the inventory (known only to
Slurm, for example) are covered only by "all" or by a nodeset naming them.

### Pages and access views

Each pack page receives the user's permissions and their scopes (as nodesets) in the page, for the
shared JavaScript to hide actions; the pack still checks every request. The federator adds
`GET /api/me` (login only), `GET /api/access` and `GET /api/access/who?permission=&host=`
(`access.read`), the Access page, and the My access dialog of the user menu (shared JS, calling
the federator like About). Group members are known only for local users: IdP members are not
listed (the IdP owns them).

### Audit

AUDIT lines gain `permission="..."` and, for a scope refusal, `outside="<nodeset>"`; same quoting
and length limit as today.

### Role validation

`ansible.builtin.assert` in every pack role, before rendering: role names, permission names,
groups of bindings existing in `groups`, nodesets matching the characters and brackets the packs
already accept (names, ranges, lists; no `@group`), dates matching `YYYY-MM-DD`, no custom role
named viewer, operator or admin. The daemons parse each nodeset fully when loading the file and
ignore, with an error, any the role's check let through. The demo gets users of several groups, one scoped.

## As implemented

- **Inventory groups are written `@name`** in `hosts`, ClusterShell's group syntax, not bare names:
  a misspelled group could not be told from a host name, and "unknown inventory group fails the
  role" could not be checked. Absent `hosts` (or `all`) means every host.
- **`cluster.read` and `access.read` are cluster-wide**: a binding giving them gives them whatever
  its hosts. They guard routes about the whole cluster (summaries, map, Access page); showing them
  "on gpu[01-02]" in My access was misleading.
- **Checks in a duplicated `tasks/webui_access_checks.yml`**: the WebUI user checks moved there
  from the four `main.yml` (they were identical) with the new ones, so `ansible-playbook` tests run
  the real tasks (`tests/test_webui_access_role.py`, ansible-core 2.15 and 2.22).
- **Pages hide controls with Bulma's `is-hidden`**, not by leaving them out, so the page scripts
  still find them; the operation console is neither shown nor polled without `operation.console`
  (it would otherwise raise a 403 notification every 2 seconds).
- **`/api/me` gives permissions as a list** in the order of `PERMISSIONS` (Flask sorts object
  keys). The federator's `/api/hosts` gains `readable`, so the map links only openable hosts.
- **AUDIT lines** gain `permission` (after `pack`) and `outside` (after `result`).

## Risks / Trade-offs

- [An inventory group changes but no role runs] → The scope keeps the old hosts until the next
  run: documented; nodesets do not have this delay.
- [Large scopes on big clusters] → `inventory_groups` holds only the groups bindings name; one
  `NodeSet` per binding, computed once per file change.
- [Users read the whole map with `cluster.read`] → Same as viewers today; a role without
  `cluster.read` keeps hosts out of sight but also loses the overview.
- [Custom role without `cluster.read`] → Its members can open pack pages (`hosts.read`) but not
  the overview: the role prints a warning when a custom role lacks it.
- [Answers differ between out-of-scope and unknown hosts (403 versus 404)] → Host names are
  already on the map for `cluster.read`; not a secret worth hiding.

## Migration Plan

Deploying the new collection with an unchanged inventory keeps every user's rights (built-in
roles, all hosts); admins additionally get the Access page. Rollback: deploy the previous
collection; `access.yml` is then ignored. OpenAPI readers switch from `x-bluebanquise-level` to
`x-bluebanquise-permission`.
