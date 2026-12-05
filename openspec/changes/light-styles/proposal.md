# Proposal

## Why

The dark theme can follow well-known palettes (`dark-styles`); the light theme cannot. Users asked
for the same choice in light mode.

## What Changes

- A **Light style** choice in the Display panel: Default, Catppuccin Latte, GitHub Light, Nord
  Light (Nord's Snow Storm colors), Solarized Light. It applies whenever the page is light (System
  with a light system theme, or Light), saved in the browser, applied before drawing; dark mode is
  not changed.
- Each style sets the palette's backgrounds, text and accent hues, adjusted where needed so every
  text of the pages and of the API explorer meets WCAG AA (Solarized's own body text is about
  4.1:1 on its background: it gets darker). The host state colors do not change.

## Capabilities

### New Capabilities
- `webui-light-styles`: the light styles and their contrast guarantee.

### Modified Capabilities
<!-- None -->

## Impact

- Duplicated files (all packs): `webui_base.html` (fieldset, early script), `bluebanquise-webui.js`
  (apply, save), `bluebanquise-webui.css` (one block per style, credits).
- `tests/test_webui_layout.py` (radio buttons).
