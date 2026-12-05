# Design

## Context

- Cards: `div.box.webui-pack-card` with `data-state` (the top band), a bold link, `#pack-X-state`
  (word), `#pack-X-text` (the summary sentence), `#pack-X-age`. Filled by `renderPackTile()` in
  `index.html` and `host.html`.
- State colors and readable text colors per palette: `--webui-state-*` and `--webui-state-*-text`.
- Other clusters: cards in `index.html` (`loadCluster()`), and the top-bar cluster list
  (`cluster-switcher`), links only.

## Goals / Non-Goals

**Goals:** cards readable at a glance in every theme, dark style and palette; one place for other
clusters (the list); no loss: states and Connect stay available.

**Non-Goals:** new facts in the summaries; charts.

## Decisions

- **Same ids**, new roles: `#pack-X-state` becomes the badge, `#pack-X-text` the chip container,
  `#pack-X-age` the footer. `showFacts(container, text)` (shared JS) splits at ", " outside
  parentheses into Bulma tags; an error message stays one plain line.
- **Badge colors** from the card's `data-state`: background `--webui-state-<state>`, text
  `--webui-state-<state>-text` (measured 4.5:1 or more in both palettes), a dot before the word.
- **Stretched link:** the title link covers the card (`::after`, card `position: relative`); the
  card shows the focus ring with `:focus-within`; hover lifts it by 2px with a larger shadow.
- **Cluster list states:** when the list opens, each other cluster is read silently (the pack list,
  then the summaries; shared `readCluster()`): a state dot and word, or "not connected" with a
  Connect button (the reads asking for the login, as on the former cards), or "does not answer".
  Read on opening only: no cross-origin reads on every page load.

## As implemented

- Facts: besides parentheses, a text starting with a label ("failed: ssh, ssh_check_fs_usage", the
  supervision host text) stays one chip, as the list belongs to the label. 10 Node test cases.
- Cluster list: each other cluster's state shows as a dot and a word on its line; with Connect, the
  button sits on the right of the entry.
- Checks (Chromium, and Firefox for the list): cards 16/16 (badge, chips, equal heights, a click on
  the card's empty corner and Enter open the pack, focus ring, labelled host text kept whole, the
  list's states and Connect, About before and after, WCAG AA with both palettes in light and dark,
  Firefox opens no login window); every page text at WCAG AA in light, dark and the four dark
  styles; cluster list 29/29, state colors 274/274, phone layout, buttons 16/16, display settings
  32/32, session 15/15, About 15/15, cross-origin writes 3/3; tests 394 (3.13) and 369 + 2
  skipped (3.9).

- **After review: no state badge.** The pack state is the band on top of the card only;
  `#pack-X-state` became a muted notice, hidden for a normal state, shown for loading, unavailable,
  old data and "not managed by this pack".

## Risks / Trade-offs

- [Other clusters' states are one click away instead of on the overview] → As asked; the list shows
  them on every page, not only the overview.
