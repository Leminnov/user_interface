# Design

## Context

- The explorer page (`api_docs.html`, federator) loads `swagger-ui.css` inside the page body, so
  after `bluebanquise-webui.css`: at equal specificity Swagger UI's rules win.
- Swagger UI 5.36 ships a dark theme in `swagger-ui.css`: 316 rules under `html.dark-mode`,
  including `html.dark-mode { background: #1c2022 }` and the same on `.swagger-ui`. Swagger UI's
  own top bar toggles that class; the WebUI does not use that top bar.
- The WebUI theme: Bulma follows `prefers-color-scheme`, and the moon/sun button sets
  `data-theme` on `<html>` (`currentTheme()` in the duplicated `bluebanquise-webui.js`).
- A prototype (class added by hand, demo, Chromium) brought the dark failures from 4478 texts (29
  kinds of element) to 434 (3 kinds): Cancel (4.27:1), the required-field star (3.74:1) and the
  response header names (`td.header-col`, still `#3b4151`, 1.52:1). Light mode is not affected
  by the class: 330 texts (7 kinds) fail there, all from Swagger UI's palette.

## Goals / Non-Goals

**Goals:** a readable explorer in both themes, following the WebUI theme live; WCAG AA for every
text, measured.

**Non-Goals:** restyling Swagger UI to look like Bulma; editing the vendored files; the Swagger
UI top bar (not used).

## Decisions

- **Use Swagger UI's own dark theme** rather than writing one: it covers the 316 cases upstream
  already thought of, and follows Swagger UI updates. `bluebanquise-api-docs.js` sets
  `document.documentElement.classList.toggle('dark-mode', currentTheme() === 'dark')` at start,
  then again when `data-theme` changes (a `MutationObserver` on `<html>`, attribute `data-theme`:
  the moon/sun button) and when the system theme changes (`matchMedia(...).addEventListener
  ('change')`). `currentTheme()` comes from the shared JavaScript, loaded before.
  - Alternative rejected: a CSS `filter: invert()` on the explorer. Short, but it changes every
    color unpredictably, and it makes the filtered element the containing block of
    `position: fixed` children, which breaks the Authorize dialog.
- **Background:** `:root.dark-mode` (higher specificity than Swagger's `html.dark-mode`) takes
  the WebUI's `--bulma-scheme-main` background, and `html.dark-mode #swagger-ui .swagger-ui` is
  transparent, so the page does not change color at the explorer.
- **Remaining contrast failures:** rules in the duplicated CSS, every selector starting with
  `#swagger-ui` (so they beat Swagger UI's rules and touch no other page). Colors are darker shades
  (light mode) or lighter shades (dark mode) of Swagger UI's own colors, each picked by measuring
  it, like the version badges (`#5f6672`, `#4a7300`). The exact list comes from the measurement
  script; the known kinds are method labels (GET, POST...), Execute, Authorize, Cancel, the
  server URL link, the parameter location hint, the required star and response header names.
- **Verification:** the measurement script (each pack's description, operations expanded, "Try it
  out", schemas, Authorize dialog; every visible text against its composed background) must
  report zero failures in both themes, and a switch with the moon/sun button must change the
  explorer without a reload.

## As implemented

- Grouping failures by element and colors (not by element alone) showed two more kinds than the
  first count: the red required marks (`*`, 3.5:1 on the tinted operation backgrounds) and the
  numbers of the JSON examples, `rgb(211, 99, 99)` from an inline style of the syntax highlighter,
  3.45:1 on `#333` (light) and 3.74:1 on `#2a2e30` (dark). The numbers are matched with
  `span[style*="211, 99, 99"]` and `!important`, the only way over an inline style.
- Shades (each the nearest HSL lightness of Swagger UI's color reaching 4.6:1 on its worst
  measured background): light mode GET `#0172e3`, POST `#258559`, DELETE `#eb0707`, PUT
  `#ad6103`, PATCH `#15836a`, Execute and links `#2274d4`, Authorize `#258559`, Cancel `#da0000`,
  parameter hints `#6c6c6c`, required marks `#d90000` (also the "required" text after the name,
  which the script cannot read: measured directly, 4.7:1); dark mode Cancel `#ff6c6c`, response
  header names `#e4e6e6` (Swagger's dark text); JSON numbers `#dd8585` in both themes.
- Result: 8606 texts per theme (4 packs, operations expanded, Try it out, schemas, Authorize
  dialog), 0 under WCAG AA in both themes (before: 330 light, 4478 dark). The moon/sun button
  switches the explorer without a reload, expanded operations stay open, the Authorize dialog is
  centered, and the page background is the WebUI's in both themes (10/10 checks).

## Risks / Trade-offs

- [A Swagger UI update renames classes] → The dark theme comes with the update; only the few
  override rules may stop applying, which shows as a light-mode or dark-mode element that is
  hard to read again, not as a broken page.
- [Light mode changes slightly] → Only the elements under WCAG AA, with darker shades of the same
  hue: the method colors stay recognizable.
