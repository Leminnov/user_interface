# Tasks

## 1. Inventory and access file

- [x] 1.1 New duplicated template `webui_access.yml.j2` (federator copy, then operation, slurm, supervision; listed in the duplicated files check) rendering roles, bindings and the hosts of the inventory groups they name; `webui_users.yml.j2` renders `groups`. Every pack role renders `/etc/bluebanquise/webui/access.yml` (0640, group `bluebanquise-webui`). Verify the duplicated files check passes and a test renders both templates from a sample inventory to the expected YAML.
- [x] 1.2 Role validation in every pack role: unknown permission, unknown role, unknown inventory group, invalid nodeset characters, invalid date, custom role named like a built-in role fail with a message naming the entry; a custom role without `cluster.read` prints a warning. Verify with tests on each failing case and ansible-lint.
- [x] 1.3 Document the variables, permissions table, built-in roles and scopes in the federator README (and point to it from the other pack READMEs). Verify the documented example inventory passes the role validation of 1.2.

## 2. Authorization in the packs

- [x] 2.1 `webui_auth.py`: load and compile `access.yml` and users' groups on file change, a local user's role as a binding on all hosts, end dates (UTC, inclusive), invalid entries ignored with an error, permission checks per route with login-only routes. Verify with unit tests for every `webui-authorization` scenario on permissions, roles, bindings, local users, expiry, hot reload and invalid entries.
- [x] 2.2 Scope helpers in `webui_auth.py`: one host allowed or not, the nodeset outside a scope, filtering a host list; AUDIT lines with `permission` and `outside`. Verify with unit tests, including the AUDIT line quoting.
- [x] 2.3 Every daemon: `ROUTE_LEVELS` becomes `ROUTE_PERMISSIONS` (table of the design); host routes check the host; drain, resume, power, boot, maintenance and probe check their whole nodeset before running anything; host and job lists filtered. Verify with tests per pack: an out-of-scope host gets 403, a partly out-of-scope nodeset gets 403 naming the outside hosts and runs nothing, scoped lists, and today's levels giving the same answers as before for viewer, operator and admin.
- [x] 2.4 `pack-input-validation` rules: entries with groups and no role accepted, entries with neither ignored. Verify with the existing users tests extended.

## 3. API descriptions

- [x] 3.1 Each `openapi.yaml` carries `x-bluebanquise-permission` instead of `x-bluebanquise-level`; `check_openapi.py` compares it with `ROUTE_PERMISSIONS`; federator description gains `/api/me`, `/api/access`, `/api/access/who`. Verify with `tests/test_check_openapi.py` updated (mismatch and missing cases) and the contract check passing on every pack.

## 4. WebUI

- [x] 4.1 Pack pages receive the user's permissions and scopes; the shared JS hides actions not permitted on the shown hosts. Verify with a browser check: a slurm-only user sees drain but no power, maintenance or note actions, and a request forced from the console still gets 403.
- [x] 4.2 User menu: user name and roles, My access dialog (federator `/api/me`); federator Access page with bindings, custom roles, expired bindings marked, and the "who can" form. Verify with a browser check (operator gets 403 on the Access page, admin sees every binding, "who has operation.power on c001" lists the right groups and local users), keyboard use, phone width, and every text at WCAG AA in light, dark, the dark and light styles and both palettes.
- [x] 4.3 Demo (`webui_demo.py`): users in several groups, one scoped to a GPU group, one custom role, one expired binding. Verify the demo starts and each demo user gets the expected answers on a host inside and outside their scope.

## 5. Integration

- [x] 5.1 Full verification: tests on Python 3.13 and 3.9, flake8, ansible-lint, duplicated files check, OpenAPI contract check, earlier browser checks (cards, facts, switch, phone, settings, session, about, contrast). Verify every one passes and the demo with the previous inventory behaves as before for viewer, operator and admin.
