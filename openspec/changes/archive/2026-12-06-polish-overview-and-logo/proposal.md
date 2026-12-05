# Proposal

## Why

The cluster overview is the entry point of the WebUI, and the audit found it rough:
- the pack cards take a quarter of the row each and leave empty space, and their state is a tiny
  square next to a word;
- host squares are 1.1rem, hard to aim at, with no visible focus for keyboard users;
- the WebUI has no logo and no favicon: browser tabs show a blank icon, and every page triggers a
  404 for `/favicon.ico`.

The BlueBanquise project has an official logo (an iceberg and the "BlueBanquise" wordmark, light
and dark variants, in `bluebanquise/documentation/images`). Its use in this MIT collection was
confirmed by the user.

## What Changes

- Top bar: a small iceberg icon, derived from the official logo, before the "BlueBanquise" text.
  The text is styled like the wordmark: "Blue" in blue, "Banquise" in grey. The icon follows the
  light or dark theme.
- Favicon: the same icon on every page of every pack, so browser tabs show it and the 404 is
  gone.
- Overview: pack cards fill the row (three per row on desktop, two on tablet, one on phone),
  have equal height, and show the pack state as a colored band, with the state word kept.
- Host squares on every map: larger (1.4rem), with a visible keyboard focus and an accessible
  name (the same text as their tooltip).

## Capabilities

### New Capabilities
- `webui-branding`: the logo in the top bar and the favicon.
- `cluster-overview-display`: how the overview shows pack states and host squares.

### Modified Capabilities
<!-- None -->

## Impact

- Duplicated files (all packs): `webui_base.html` (inline icon and favicon data URI),
  `bluebanquise-webui.css` (wordmark, card band, host square size and focus), and
  `bluebanquise-webui.js` if the accessible name of host squares is set there.
- Federator `index.html` (pack cards), and the map code of the supervision, slurm and operation
  `index.html` (accessible names).
- Logo source: an SVG derived from `bluebanquise/documentation/images/BlueBanquise_logo.svg`
  (wordmark removed, colors made theme-aware). Its origin is noted in the template.
