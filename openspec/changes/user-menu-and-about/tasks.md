# Tasks

## 1. Logo and user menu

- [x] 1.1 `webui_base.html` (federator copy, then the three others): the logo and wordmark as a link to `../cluster/`; the user menu (user, level; Switch user, Log out, About) in place of the Log out button. `bluebanquise-webui.js`: menu behavior shared with the Display panel, Switch user (today's logout), Log out to `/webui/logged-out`. `bluebanquise-webui.css`: menu styles, phone layout. Update `tests/test_webui_layout.py`. Verify the duplicated files check and unit tests pass.
- [x] 1.2 Federator role: the logged-out page (static, inline styles, Log in link) and its Apache `Alias`, no login. Verify with the role tests and the demo (the demo serves it the same way).

## 2. Versions and compatibility

- [x] 2.1 Shared variable file for the collection version, a unit test keeping it equal to `galaxy.yml`; a run-once controller task reading the `bluebanquise.infrastructure` version (`null` on failure); each pack's settings template and daemon add `collection` and `bluebanquise` to `GET api/summary`; each `openapi.yaml` describes them. Verify the unit tests pass, including OpenAPI answer validation and coverage.
- [x] 2.2 `bluebanquise_webui_compatible_bluebanquise` (default `>=3.0,<4.0`), given to every page; the range check in the shared JS. Verify with unit tests of the range check (inside, outside, unknown, malformed).

## 3. About

- [ ] 3.1 The About dialog in `webui_base.html` and the shared JS: collection version, declared range, one row per pack (version, contract, BlueBanquise, compatibility in words). Verify in the demo with every pack up, with one pack stopped, and with a pack reporting an old core version.

## 4. Verification

- [ ] 4.1 Browser check with the demo (Chromium, light and dark, 1280 and 390): logo link from every pack; menu with mouse and keyboard; Switch user to a viewer; Log out shows the logged-out page without a login window, and Log in asks for credentials; About as above; every text at WCAG AA (measurement script). Save screenshots for review. Verify all pass.
