# Proposal

## Why

In dark mode, some state colors stay light. The audit (demo, Chromium, dark scheme) found:
- the supervision host banners ("Error not acknowledged", maintenance) are light pink or light
  blue with dark text, glaring on a dark page;
- the "old data (was on)" chip of the operation host page is white with grey text, hard to read;
- the "Stop maintenance" button and the "unknown" state tags have the same problem.

The cause: these use Bulma's `is-light` modifier, which in Bulma 1.0.4 sets a fixed 90%
lightness whatever the theme. Bulma 1.0.4 also has `is-soft`, which follows the theme.

## What Changes

- Every `is-light` state color in the WebUI (notifications, tags, buttons) becomes Bulma's
  theme-aware `is-soft`, or a plain neutral element where the light variant only meant "grey".
- Text on those elements meets WCAG AA contrast (4.5:1) in both light and dark mode, checked in a
  browser.
- Light mode keeps the same look as today.

## Capabilities

### New Capabilities
- `webui-color-contrast`: state colors and their text readable in light and dark mode.

### Modified Capabilities
<!-- None -->

## Impact

- Templates: supervision `host.html` (banners, Stop maintenance), slurm `host.html` (unknown
  tags), operation `host.html` (power chip, set by JavaScript in the page).
- `bluebanquise-webui.css` (duplicated, all packs): one rule giving notifications a theme-aware
  `is-soft` variant, which Bulma 1.0.4 provides for buttons only.
