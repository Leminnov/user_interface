# Proposal

## Why

The session controls of the WebUI (who is logged in, their level, the dark/light mode button and
the Log out button) are in the left menu, between the packs list and the pack version. They are
easy to miss there. On narrow screens the menu is stacked above the page, so they end up in the
middle of a long menu. Most web applications put the session in the top right corner, where
operators look for "who am I" and "log out", for example on a shared console.

## What Changes

- A top bar across every WebUI page, in every pack. "BlueBanquise" on the left (moved from the top
  of the menu), and on the right the session: user name, level tag, dark/light mode button and
  Log out button.
- The left menu keeps the packs list, the pages of the current pack and the pack version, below
  the top bar.
- The notifications (top right corner today) move below the top bar, so they never cover the
  Log out button.
- The controls keep their ids (`logout`, `theme-toggle`), so the shared JavaScript does not change
  behavior: Log out and the theme switch work as before.
- The READMEs that say these buttons are in the left menu are updated.
- No change to the REST APIs, to the login, or to who can do what.

## Capabilities

### New Capabilities
- `webui-page-layout`: the common layout of every WebUI page: the top bar with the session
  controls, the left menu, and where notifications appear.

### Modified Capabilities
<!-- None: webui-login-protection requires a Log out control on every page and does not say where;
     it stays true. -->

## Impact

- Duplicated files, changed identically in all four packs: `files/webui/templates/webui_base.html`
  and `files/webui/static/bluebanquise-webui.css`. `bluebanquise-webui.js` should not need a
  change (the element ids stay).
- READMEs: `collections/management/README.md` (Log out "in the left menu") and the supervision
  README (moon/sun button "left menu").
- Tests: a new layout test, rendering a page of each pack. The browser checks use
  `resources/workflow/webui_demo.py`.
