# Tasks

## 1. Follow the theme

- [x] 1.1 In `bluebanquise-api-docs.js`: toggle the `dark-mode` class on `<html>` from `currentTheme()` at start, on `data-theme` changes (MutationObserver) and on system theme changes. In `bluebanquise-webui.css` (federator copy, then the three others): keep the WebUI background in dark mode (`:root.dark-mode`, transparent `.swagger-ui`). Verify the duplicated files check and the unit tests pass, and that `swagger-ui/` is unchanged (sha256 in `VERSION`).

## 2. Remaining contrast

- [x] 2.1 Run the measurement script in both themes; for each kind of element still under WCAG AA, add a `#swagger-ui` rule with a measured darker (light) or lighter (dark) shade of Swagger UI's color. Verify the script reports zero failures in both themes.

## 3. Verification

- [x] 3.1 Browser check with the demo (Chromium, light and dark, the four packs): zero contrast failures; with operations expanded, the moon/sun button switches the explorer at once and the operations stay expanded; the Authorize dialog is centered on the screen and readable; the page background in dark mode is the WebUI's. Save screenshots for review. Verify all pass.
