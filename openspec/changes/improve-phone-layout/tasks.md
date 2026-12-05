# Tasks

## 1. Shared CSS

- [x] 1.1 In `bluebanquise-webui.css` (federator copy, then the three others), add `.webui-toolbar` (wrapping flex row), the phone rules for `.webui-count` numbers, and the phone menu (one row that scrolls sideways; "Packs" label and version hidden). In `bluebanquise-webui.js`, scroll the current pack into view on phones. Verify the duplicated files check passes.

## 2. Templates

- [x] 2.1 Count cards: add `is-half-mobile` to the card columns and `webui-count` to the card boxes in the supervision, slurm and operation `index.html` and the federator `index.html`. Verify the unit tests pass.
- [x] 2.2 Replace each legend/filter `level` with `div.webui-toolbar` (federator `index.html` and `host.html`; supervision, slurm and operation `index.html`). Verify the unit tests pass, and that the JavaScript still finds its elements (no id changes).

## 3. Verification

- [ ] 3.1 Browser check with the demo, Chromium at 390×844 and 1280×800, on every page of the four packs: no page wider than the window; legends inside the window; menu under 60px high on phones and unchanged on desktop; count numbers on one line. Save screenshots for review. Verify all pass.
