# Proposal

## Why

- The BlueBanquise logo in the top bar is plain text: there is no one-click way back to the cluster
  overview from a pack page, as users expect from a logo.
- "Log out" is the only session action, and it behaves like "switch user": it forgets the
  credentials and the browser asks for a login at once. There is no way to just log out and leave
  the WebUI, and no place for more session actions.
- Nothing in the WebUI tells which versions run: the WebUI collection, each pack, and the
  BlueBanquise core it was deployed with. Packs are deployed at different times, and later
  several clusters with different BlueBanquise versions will be connected
  (`multi-cluster-federation`): the user and support need to see the versions, and whether they
  are compatible.

## What Changes

- **Logo link:** the logo and the "BlueBanquise" wordmark become one link to the cluster overview
  (the federator), on every page of every pack.
- **User menu:** the "Log out" button becomes a menu button showing the user name and level, with:
  - **Switch user:** forgets the credentials and asks for a login at once (today's Log out);
  - **Log out:** forgets the credentials and opens a "You are logged out" page, which holds a
    **Log in** button and no cluster data;
  - **About:** opens the About dialog.
- **About dialog**, on every page: the WebUI collection version, and for each pack of the menu its
  version, the federator contract it speaks, the BlueBanquise core version it was deployed with,
  and its compatibility with this WebUI:
  - compatible: same contract (1) and a BlueBanquise core version inside the range the WebUI
    collection declares (for example `>=3.0,<4.0`);
  - warning: version outside the range, or unknown (the pack still works);
  - incompatible: another contract (the overview already ignores it), or the pack does not answer.
  The dialog is ready to list other clusters when `multi-cluster-federation` adds them.
- **Versions in the summary contract:** every pack adds `collection` (the WebUI collection version)
  and `bluebanquise` (the BlueBanquise core version, or `null` when unknown) to `GET api/summary`.
  Fields are only added, so the contract stays 1.

## Capabilities

### New Capabilities
- `webui-user-menu`: logo link, user menu (switch user, log out, logged-out page), About dialog.
- `webui-version-compatibility`: versions each pack reports, the declared BlueBanquise range, and
  the compatibility rule.

### Modified Capabilities
<!-- pack-openapi-contracts: the summary answers gain two fields (described in each pack's
     OpenAPI file); the contract number does not change, so no requirement changes. -->

## Impact

- Duplicated files (all packs): `webui_base.html` (logo link, user menu, About dialog),
  `bluebanquise-webui.js` (menu, About), `bluebanquise-webui.css`.
- Each pack daemon and role: the two summary fields, written into the pack settings at deploy
  (`collection_version`, `bluebanquise_version`), and its `openapi.yaml`.
- Federator role: the logged-out page (static HTML served by Apache, no login, no data) and the
  declared range (`bluebanquise_webui_compatible_bluebanquise`).
- Tests: layout (menu, logo link), summary fields against the OpenAPI descriptions, versions in the
  demo, compatibility rule.
