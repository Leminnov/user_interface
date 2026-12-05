# Tasks

## 1. Logo and favicon

- [ ] 1.1 Derive the icon from `bluebanquise/documentation/images/BlueBanquise_logo.svg` (read only; nothing changes in that repository): remove the wordmark and the metadata, use `currentColor` for outlines and the two logo blues for fills, round the coordinates. Verify it renders like the official iceberg in light and dark (side-by-side screenshot) and is under 4 KB.
- [ ] 1.2 In `webui_base.html` (federator copy, then the three others): the inline icon before a "Blue"/"Banquise" wordmark in the top bar, the favicon data URI with a `prefers-color-scheme` rule, and a Jinja comment giving the logo's origin. Add the wordmark styles to `bluebanquise-webui.css`. Verify the duplicated files check and the layout unit tests pass, and that the brand still shrinks first at 390px.

## 2. Overview and maps

- [ ] 2.1 Federator `index.html`: pack cards as `is-one-third-desktop is-half-tablet is-full-mobile`, equal height, with a colored top band by state instead of the square, and the state word kept. Verify on the demo (error, old data).
- [ ] 2.2 `.tile-host` at 1.4rem with a `focus-visible` outline in `bluebanquise-webui.css`, and `aria-label` set with `title` on map squares in the federator, supervision, slurm and operation `index.html`. Verify the unit tests pass.

## 3. Verification

- [ ] 3.1 Browser check with the demo (Chromium, light and dark, 1280 and 390): icon and wordmark visible with a contrast of at least 3:1 for the icon and 4.5:1 for the text; no 404 for a favicon in the network log; cards three per row at 1280 and one at 390 with equal heights; host squares at least 1.4rem; tabbing to a host square shows an outline; `aria-label` equals `title`. Save screenshots for review. Verify all pass.
