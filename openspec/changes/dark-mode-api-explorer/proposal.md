# Proposal

## Why

The API explorer (Swagger UI in the federator) does not follow the WebUI theme. In dark mode the
page is dark but Swagger UI keeps its light-mode colors: the API title, descriptions, parameter
names and table headers are dark grey on a dark background, the "Servers" block stays white, and
the section bars are light grey. Measured in Chromium on the demo, with every operation expanded,
"Try it out" open, schemas and the Authorize dialog shown: 4478 of 8606 texts are under the WCAG
AA ratio in dark mode (29 kinds of element).

Light mode has fewer problems, all from Swagger UI's own palette: 330 texts fail (7 kinds), such
as the white "GET" on light blue (2.31:1), the green "Authorize" (2.03:1), "Execute" (3.3:1) and
the red "Cancel" (2.92:1). The version badges next to the title had the same kind of problem and
were fixed just before this change (commit `1097470`).

Swagger UI 5.36, the vendored version, has its own dark theme (316 rules under
`html.dark-mode`). The WebUI never turns it on.

## What Changes

- The explorer turns Swagger UI's dark theme on when the WebUI is dark, and off when it is light:
  the system theme, the moon/sun button, and a switch while the page is open (no reload).
- The page keeps the WebUI's own background in dark mode (Swagger's theme would paint the whole
  page a slightly different dark).
- The few texts still under WCAG AA in either theme get darker (light mode) or lighter (dark
  mode) shades of Swagger UI's own colors: method labels, Execute, Authorize, Cancel, links,
  parameter hints, response header names.
- Result: every text of the explorer meets WCAG AA (4.5:1, or 3:1 for large text) in both themes.

## Capabilities

### New Capabilities
<!-- None -->

### Modified Capabilities
- `webui-api-explorer`: adds a requirement that the explorer follows the WebUI theme and stays
  readable in both themes.

## Impact

- `bluebanquise-api-docs.js` (federator only, not a duplicated file): sets the `dark-mode` class.
- `bluebanquise-webui.css` (duplicated, all packs): a short "API explorer" section, scoped to
  `#swagger-ui` and `html.dark-mode`, so no other page changes.
- No change to the vendored Swagger UI files, the APIs, or the pages of the other packs.
