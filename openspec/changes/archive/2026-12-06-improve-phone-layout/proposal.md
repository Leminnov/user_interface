# Proposal

## Why

At 390px (a phone), the WebUI is hard to use. An audit of the demo (`webui_demo.py`, Chromium)
found:
- the Slurm count cards are forced onto one row (`columns is-mobile`), so "240 / 472" takes three
  lines;
- the color legends (Bulma `level`) are cut at the left edge of the screen and make the page
  scroll sideways (Slurm: 394px wide in a 390px window);
- the left menu, stacked above the page, takes a third of the screen before any content.

Tables are already in `table-container`s and scroll inside their box: they are fine.

This change needs `move-session-to-top-right` (the top bar) first.

## What Changes

- Count cards: two per row on phones, with smaller numbers. Wide screens are unchanged.
- Legends and filters: a wrapping row instead of a Bulma `level`, so they never overflow.
- Left menu on phones: a single row of pack links that scrolls sideways, instead of a vertical
  list. Wide screens are unchanged.
- Every page of every pack fits a 390px window with no sideways scroll of the page itself.

## Capabilities

### New Capabilities
- `webui-phone-layout`: how WebUI pages fit narrow screens (cards, legends, menu, no overflow).

### Modified Capabilities
<!-- None -->

## Impact

- Duplicated `bluebanquise-webui.css` (all packs).
- Templates with count cards or legends: federator `index.html` and `host.html`; supervision,
  slurm and operation `index.html`.
- Tests: a page-width check for every page at 390px in a browser, and the layout unit tests.
