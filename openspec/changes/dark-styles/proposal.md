# Proposal

## Why

Users asked for more than one dark look. Popular editor palettes are familiar to many admins, and
some find the default Bulma dark (cold grey-blue) harsh. The Display panel
(`theme-and-palette-settings`) already holds the display settings, so a dark style fits there.

Measuring every visible text of the pages (13 pages and the API explorer, 3383 texts) before
adding styles found that the current themes already miss WCAG AA in a few places, which every new
style would inherit:
- small grey texts ("Updated…", "Data from…", the version line): 3.68 to 3.86:1 in dark mode;
- the "Packs" menu label: 4.49:1 (light) and 4.41:1 (dark);
- the count numbers above the maps (green "8", red "1"): 2.14:1 and 2.8:1 on white in light mode;
- the selected Map/List view button: 3.77:1 in dark mode.

## What Changes

- A **Dark style** choice in the Display panel: Default, Catppuccin Mocha, GitHub Dark, Nord,
  Dracula. It applies whenever the page is dark (System with a dark system theme, or Dark), and is
  saved in the browser like the other settings.
- Each style sets the backgrounds, text and accent colors (links, buttons, the active menu item,
  tags and notifications) of its palette. The host state colors (standard or colour-blind) are
  not changed by the style.
- Common fixes, in every theme and style: grey helper texts and the menu label follow the theme's
  weak text color at a readable level; colored texts (count numbers, Packs page) use Bulma's
  "on scheme" variants, made for text on the page background; selected small link buttons stay
  readable.
- Goal, measured: every visible text of the pages and of the API explorer meets WCAG AA (4.5:1,
  3:1 for large text) in light mode, in the default dark mode and in each dark style.

## Capabilities

### New Capabilities
- `webui-dark-styles`: the dark styles and the text contrast guarantee across themes and styles.

### Modified Capabilities
<!-- None: webui-display-settings is not archived yet; this change adds its own capability -->

## Impact

- Duplicated files (all packs): `webui_base.html` (panel radio buttons, early script),
  `bluebanquise-webui.js` (apply and save the style), `bluebanquise-webui.css` (one block of
  variables per style, the common fixes).
- `tests/test_webui_layout.py` (the new radio buttons).
- No page, API or daemon change. Palette credits in the CSS: Catppuccin, GitHub Primer, Nord and
  Dracula are MIT licensed; only their color values are used.
