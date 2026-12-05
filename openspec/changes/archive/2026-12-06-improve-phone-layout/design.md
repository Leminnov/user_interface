# Design

## Context

- Count cards are Bulma `columns is-mobile is-multiline` with one `column` per card (Slurm: 5,
  supervision and operation: 4, federator: one per pack). `is-mobile` keeps them side by side on
  phones.
- Legends and the "only hosts in error" filters are a Bulma `level` (`level-left`, `level-right`).
  On mobile, Bulma stacks the level's sides, but the items inside do not wrap, so they overflow.
- The menu is `aside.webui-menu` with a Bulma `menu-list`. On narrow screens the columns stack and
  the vertical list takes about 230px of height.
- `move-session-to-top-right` (same branch) adds the sticky top bar and `--webui-topbar-height`.
  This change builds on it.

## Goals / Non-Goals

**Goals:** a 390px window shows each page without sideways scrolling, and with its title
visible at once. CSS only where possible, no JavaScript.

**Non-Goals:** a mobile-specific page design, or hiding information on phones.

## Decisions

- **Cards:** keep `columns is-mobile is-multiline`, and give each card column
  `is-half-mobile` (two per row under 769px). Card numbers use a CSS rule under 769px
  (`.webui-count .title { font-size: 1.5rem; white-space: nowrap; }`), with a `webui-count` class on
  the card box. This rule is in the duplicated CSS, so all packs share it.
- **Legends and filters:** replace each `level` with a `div.webui-toolbar`
  (`display: flex; flex-wrap: wrap; gap; justify-content: space-between`). One CSS class serves
  every page, so no page has to override Bulma's level.
- **Menu on phones:** under 769px, `.webui-menu .menu-list` becomes `display: flex;
  overflow-x: auto; white-space: nowrap`. Nested lists (a pack's own pages) are shown inline after
  their pack, and the "Packs" label and the version line are hidden. CSS only: no burger button,
  nothing hidden behind a tap.
  - Alternative rejected: a `<details>` collapsible menu. It needs JavaScript to stay open on
    desktop, and it hides navigation behind a tap.
- **Verification:** a browser script opens every page of the demo at 390px and checks that
  `document.documentElement.scrollWidth <= innerWidth`, the legend's bounding box is inside the
  window, the menu's height is under 60px, and each count number is on one line.

## Risks / Trade-offs

- [Many packs make the menu row long, and the current pack may be off screen] → The row scrolls
  sideways. On phones, one line of the shared `bluebanquise-webui.js` scrolls the current pack
  into view (`scrollIntoView({inline: 'nearest', block: 'nearest'})`).
- [Templates of four packs change] → Each template change is checked by the page-width script
  and the existing unit tests.
