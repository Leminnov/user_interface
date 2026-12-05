# Proposal

## Why

- **No way back to the system theme.** The moon/sun button forces light or dark and saves the
  choice in the browser. From then on the WebUI never follows the system theme again (for example
  a laptop switching to dark at night), and nothing in the page undoes it short of clearing the
  browser storage.
- **The maps rely on red versus green.** About 8% of men see red and green poorly. Measured with a
  simulation of the three common colour vision deficiencies (Machado 2009, full severity), the
  standard state colors get as close as 15 (CIE ΔE) between two states, under the clear-difference
  level of about 20. The colors also stand out poorly from the cards: the ok green and the unknown
  grey are about 2:1 on a white card, under the 3:1 WCAG asks for graphics (1.4.11).
- Found while measuring: in the hosts list, error rows have white text on the red at 3.61:1, under
  the 4.5:1 of WCAG AA.

## What Changes

- The moon/sun button becomes a **Display** button in the top bar, opening a small panel with two
  settings, each saved in the browser:
  - **Theme:** System (default), Light, Dark. System follows the operating system again, live.
  - **State colors:** Standard (default), Colour-blind safe.
- The colour-blind safe palette: ok cyan-blue, error orange, maintenance violet, unknown and old
  data dark grey; error squares also carry a hatch, so an error never depends on color alone. It
  applies everywhere the state colors are used: map squares, legends, overview cards, host list
  rows. Measured goals: every pair of states at least 30 apart (CIE ΔE) in normal vision and the
  three simulations; every state color at least 3:1 against the cards in light and dark mode.
- Host list rows: the text color is chosen per state and per palette so it is at least 4.5:1;
  standard error rows get dark text.
- The API explorer keeps following the theme, including System.

## Capabilities

### New Capabilities
- `webui-display-settings`: the theme and state color settings, and what each palette guarantees.

### Modified Capabilities
<!-- None -->

## Impact

- Duplicated files (all packs): `webui_base.html` (Display button and panel, early script applying
  both settings), `bluebanquise-webui.js` (settings panel), `bluebanquise-webui.css` (panel,
  palette variables, hatch, row text colors).
- `tests/test_webui_layout.py`: the session controls are the Display button and Log out.
- No page template, API or daemon change. Existing saved themes (light, dark) keep working.
