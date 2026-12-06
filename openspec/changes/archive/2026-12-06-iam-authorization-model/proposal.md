# Proposal

## Why

WebUI access is decided by one of three global levels (viewer, operator, admin). `admin` protects
no route, and every write needs `operator`: adding a note to a host needs the same right as
powering off or reinstalling nodes. No user can be limited to some hosts, and access cannot be
given to groups. This change builds the authorization model that the later IdP login
(`iam-oidc-login`) and API tokens (`iam-api-tokens`) rely on. It is useful on its own with the
current local users.

## What Changes

- **Permissions per action**, named after what they allow: `cluster.read`, `hosts.read`,
  `supervision.annotate`, `supervision.maintenance`, `slurm.drain`, `operation.console`,
  `operation.power`, `operation.boot`, `access.read`. Every route of every pack needs exactly one
  permission, in place of a minimum level.
- **Roles**, named sets of permissions. Built-in `viewer`, `operator` and `admin` keep today's
  meaning (`admin` gains `access.read`). Sites can define their own roles in the inventory.
- **Bindings in the inventory**: a group gets a role on a scope: all hosts, inventory groups,
  nodesets, optionally until a date. A user's rights are the union of the bindings of their groups.
  Rendered for every pack, read without restart, and checked by the role, which fails on unknown
  roles, permissions, groups or invalid nodesets.
- **Local users gain groups**: `bluebanquise_webui_users` entries may list `groups`; `role` still
  works as before (a binding of that built-in role on all hosts).
- **Scoped requests**: host routes and host lists follow the scope. A request on several hosts is
  refused as a whole, naming the hosts outside the scope, when any is outside it.
- **Pages offer only what the user may do**: action buttons the user lacks the permission or
  scope for are not shown.
- **Access page** (federator, `access.read`): the bindings, and who can do what on a host. **My
  access** in the user menu: anyone's own groups, roles, permissions and scopes.
- **Audit lines** name the permission used and, for refusals, the hosts outside the scope.
- **BREAKING (API descriptions)**: OpenAPI operations carry `x-bluebanquise-permission` instead of
  `x-bluebanquise-level`.

## Capabilities

### New Capabilities
- `webui-authorization`: permissions, roles, scoped bindings, local users' groups, decisions on
  every request, pages offering only permitted actions, audit of decisions.
- `webui-access-page`: the Access page and the My access view.

### Modified Capabilities
- `pack-input-validation`: user entries accept groups; the minimum-level rule is replaced by
  `webui-authorization`.
- `pack-openapi-contracts`: operations describe their permission instead of their level.
- `webui-user-menu`: the menu shows the user's roles and a My access entry.

## Impact

- Duplicated files (all packs): `webui_auth.py` (permissions, roles, scopes, expiry, audit),
  `webui_users.yml.j2` (groups), a new duplicated `webui_access.yml.j2` rendered to
  `/etc/bluebanquise/webui/access.yml`, `webui_base.html` and `bluebanquise-webui.js` (user menu,
  My access, hidden actions).
- Each pack daemon: `ROUTE_LEVELS` becomes `ROUTE_PERMISSIONS`, host lists filtered, multi-host
  requests checked as a whole; each `openapi.yaml`.
- Federator: Access page and its routes; role tasks validating the new variables in every pack.
- `resources/workflow/check_openapi.py`, `webui_demo.py` (scoped demo users), tests, READMEs.
- Inventory: new variables `bluebanquise_webui_roles` and `bluebanquise_webui_bindings`; existing
  inventories keep working unchanged.
