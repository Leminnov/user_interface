# Design

## Context

- `is-light` is used in: supervision `host.html` (`notification is-link is-light` for
  maintenance, `notification is-danger is-light` for an unacknowledged error, `button is-link
  is-light` for Stop maintenance), slurm `host.html` (`unknown: 'is-light'` state tag class, and
  `tag is-medium is-light`), operation `host.html` (`tag is-medium is-light`, set three times in
  the page script for unknown, error and old data).
- Bulma 1.0.4 (vendored, `bulma.min.css`): `.notification.is-danger.is-light` sets
  `--bulma-notification-background-l: 90%`, a fixed lightness. `is-soft` uses the theme's soft
  lightness (light in light mode, dark in dark mode), and `is-bold` the strong one.
- The dark theme comes from `data-theme="dark"` (the moon/sun button) or the system preference.

## Goals / Non-Goals

**Goals:** readable states in both themes, using Bulma's own theme-aware variants. No new
colors.

**Non-Goals:** redesigning the state palette; the map squares (`.state-*` in
`bluebanquise-webui.css`), which use solid colors and are readable in both themes.

## Decisions

- **`is-light` becomes `is-soft`** on notifications and buttons. As implemented, Bulma 1.0.4
  defines `is-soft` for buttons only, so a notification with it fell back to the solid color (in
  both themes, and light mode changed). One rule in the duplicated `bluebanquise-webui.css` gives
  notifications the same theme-aware soft variant as buttons: `--bulma-notification-background-l:
  var(--bulma-soft-l)` (90% light, the same as `is-light`, so light mode is unchanged; 20% dark)
  and the matching `--bulma-soft-invert-l` text. This was measured: the error banner is
  `rgb(255, 204, 214)` in light mode, as before, and `rgb(102, 0, 20)` in dark mode.
- **Neutral "unknown" or "old data" tags lose their modifier** (plain `tag`). Bulma's plain tag
  already follows the theme. The grey meaning is kept by the text ("old data", "unknown").
- **Contrast is measured, not eyeballed.** A browser script reads the computed `color` and
  `background-color` of every `.notification`, `.tag` and colored `.button` on the demo pages
  in both themes, computes the WCAG ratio, and fails under 4.5:1. The demo has every state (error,
  maintenance, old data, unknown).
- **Alternative rejected:** custom dark-mode overrides in `bluebanquise-webui.css`. That is more
  CSS to maintain, duplicates what Bulma provides, and drifts with Bulma upgrades.

## Risks / Trade-offs

- [`is-soft` looks slightly different from `is-light` in light mode] → Screenshots before and
  after in light mode are compared in review. If the difference matters, light mode can keep
  `is-light` under a light-only selector.
