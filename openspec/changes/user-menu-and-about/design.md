# Design

## Context

- All packs are served by one Apache on the management host, under `/webui/<pack>/`, with HTTP
  Basic authentication by each daemon (`webui_auth.py`, duplicated, same realm). The federator is
  `/webui/cluster/`; `/webui/` redirects to it.
- Log out today (`logout()` in the shared JS): an XMLHttpRequest with the reserved user `logout`
  replaces the browser's cached credentials, then the page reloads: the browser asks for a login
  at once.
- Summary contract 1 (federator README): `contract`, `pack`, `version` (the role version),
  `as_of`, `refresh`, `cluster`, `hosts`. "Fields are only ever added: an incompatible change
  would be contract 2." Each pack describes it in its `openapi.yaml`; the test suite validates
  every answer against these descriptions.
- Versions: the WebUI collection is `bluebanquise.management` (`galaxy.yml`, 0.1.0); each role has
  `bluebanquise_<pack>_role_version`. The BlueBanquise core is the `bluebanquise.infrastructure`
  collection (3.4.1 in the current checkout), installed on the Ansible controller.
- Top bar: logo and wordmark (`p.webui-brand`), then the session: user, level, Display panel,
  Log out button.

## Goals / Non-Goals

**Goals:** a logo link home, a user menu with Switch user, Log out and About, versions and
compatibility visible to every user, with no new secret and no change to the login checks.

**Non-Goals:** connecting other clusters (`multi-cluster-federation`); a login form (the browser's
Basic login stays); refusing to work with packs outside the range.

## Decisions

- **Logo link:** `p.webui-brand` becomes `a.webui-brand` to `../cluster/` (the federator's fixed
  prefix, already used by the packs menu), `aria-label="BlueBanquise, cluster overview"`. Same
  look; focus outline as other links.
- **User menu:** a `<details class="webui-user-menu">` like the Display panel (native, keyboard
  friendly, closed by Escape and outside clicks by the same shared code). The summary shows the
  user name (cut with an ellipsis as today) and level; the panel holds three buttons. On a phone
  the level tag is hidden in the button and shown in the panel.
- **Switch user:** today's `logout()`, unchanged.
- **Log out:** the same credential replacement, then `window.location` to `/webui/logged-out`, a
  static HTML file installed by the federator role and served by Apache with `Alias` (no proxy to
  a daemon, so no login and no data). It has inline styles (no shared CSS: that is behind the
  login), the logo, "You are logged out", and a Log in link to `/webui/cluster/`. No change to
  `webui_auth.py`.
  - Alternative rejected: a public route in the daemons. It would add a no-login path to the
    shared authentication code for a page that needs no daemon.
- **Versions at deploy:** each pack role writes `collection_version` and `bluebanquise_version`
  into its settings file. `collection_version` comes from one shared variable file kept equal to
  `galaxy.yml` by a unit test. `bluebanquise_version` comes from a task run once on the controller:
  `ansible-galaxy collection list bluebanquise.infrastructure --format json`, the highest version
  found, `null` on any failure (never fails the play). The daemons add both to the summary as
  given.
- **Declared range:** `bluebanquise_webui_compatible_bluebanquise`, an inventory variable shared
  by all packs like `bluebanquise_webui_packs`. Default `>=3.0,<4.0` in each pack role's
  defaults, kept equal by a unit test. Each pack writes it into its settings, and gives it to every
  page as `data-compatible-bluebanquise` on `<body>`. The browser
  checks it: a small comparison of dotted numbers with `>=`, `>`, `<`, `<=`, `==` clauses joined by
  commas; anything else is shown as "range not understood" (warning).
- **About dialog:** a `<dialog>` in `webui_base.html`, filled by the shared JS when opened: for
  each pack of the menu, `GET ../<pack>/api/summary` (viewer level, already used by the overview),
  then a table: pack, version, contract, BlueBanquise, compatibility (text and icon, not color
  alone). The WebUI collection version comes from the page (`data-collection-version`). A section
  "Clusters" appears only when `multi-cluster-federation` provides other clusters.

## As implemented

- **Variable names:** ansible-lint (`var-naming[no-role-prefix]`) wants role prefixes. The
  collection version is `bluebanquise_<role>_collection_version` (role vars) and the range default
  `bluebanquise_<role>_compatible_bluebanquise` (role defaults); administrators still set one
  shared inventory variable, `bluebanquise_webui_compatible_bluebanquise`, read with
  `| default(...)` like `bluebanquise_webui_packs`. The core version fact,
  `bluebanquise_webui_bluebanquise_version`, is shared on purpose (read once, reused by every role,
  settable in the inventory): its two tasks in the duplicated `tasks/versions.yml` carry a `noqa`
  with that reason.
- **Core version reading**, run on the controller in three cases: one collection path (3.4.1),
  two paths (3.4.1 and 3.10.2: 3.10.2 wins, compared as versions), none (`null`). A broken Python
  interpreter on the controller also gave `null` without failing the play.
- **Federator versions:** the federator has no summary, so it answers `GET /api/about` (viewer
  level, described in its OpenAPI file, validated by the tests), with a `CONTRACT` constant.
- **Overview and other contracts:** the proposal assumed the overview already ignored a pack of
  another contract; it did not (only the Packs page checked it). `understoodSummary()` (shared JS)
  now turns such a summary into an error naming the contract, on the overview, the map and the
  host page, as About says.
- **Range check:** `versionInRange()` and `packCompatibility()` are pure functions in the shared
  JS, tested in Node by `tests/test_version_compatibility.py` (19 cases), skipped without Node
  (GitHub runners have it).
- **Menus:** the Display panel and the user menu share one popover behavior (one open at a time,
  outside click and Escape close, focus back on the button).
- **Checks in Chromium:** About 15/15 (all packs up in light and dark, a pack not answering,
  BlueBanquise 2.9.0, contract 2 on the overview, map, host page and About); session 15/15 (logo
  link from every pack, keyboard, Switch user sends the reserved user and gets the 401 that opens
  the login window, Log out shows the logged-out page without login and Log in asks for one, user
  menu, About and logged-out page at WCAG AA in light, dark and the four dark styles). Playwright
  cannot type in the browser's login window: that the new login's level applies is covered by the
  server tests.

## Risks / Trade-offs

- [`ansible-galaxy` reads the controller, not the management host] → The core collection runs on
  the controller: that is the version that deployed the cluster. Recorded at each deploy.
- [A pack deployed before this change has no version fields] → Shown as "unknown" with a warning;
  redeploying the pack fills them.
- [Log out lands on a page outside the packs] → It is static and holds nothing; the Log in link
  goes back through the normal login.
