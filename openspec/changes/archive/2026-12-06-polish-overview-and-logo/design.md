# Design

## Context

- Official logo: `bluebanquise/documentation/images/BlueBanquise_logo.svg` (light background,
  17.8 KB, Inkscape, 32 paths: an iceberg plus the "BlueBanquise" wordmark) and
  `BlueBanquise_logo_dark.svg`. The documentation repository is CC BY-NC-SA 4.0. The user
  confirmed the logo may be used in this MIT collection. That confirmation is the basis of this
  change, and the template records where the icon comes from.
- The top bar (`move-session-to-top-right`) holds `p.webui-brand` with the text "BlueBanquise".
- Duplicated-file headers are written in comments of the file type (`#`, `//`, `/* */`, `{# #}`).
  An SVG file could only carry an XML comment, which `check_duplicated_files.py` does not read.
- Map squares are `.tile-host` (1.1rem) in the duplicated CSS. Maps are built by each pack's
  `index.html` script with `element(...)`, and the overview sets `tile.title` to the host name and
  states.
- Overview pack cards: `column is-one-quarter` with a `box`, and a `.tile-host` square plus a
  state word.

## Goals / Non-Goals

**Goals:** a recognizable BlueBanquise mark, a favicon without a 404, an overview that reads at a
glance, keyboard-usable maps.

**Non-Goals:** redesigning other pages or the color palette, or animations.

## Decisions

- **Icon:** derived once from the official light SVG. The wordmark paths and the Inkscape
  metadata are removed, and the coordinates are rounded. Outline strokes use `currentColor`, the
  above-water fills a light blue, and the underwater fills the logo blue. That follows the theme
  without a second file. Target size: under 4 KB.
- **No separate file:** the icon is an inline `<svg>` in `webui_base.html` (`aria-hidden`, the
  text stays the accessible name), and the favicon is the same SVG as a data URI in `<link
  rel="icon">`, with a `prefers-color-scheme` rule inside so the tab icon also suits dark browser
  chrome. No static file means no new duplicated file without a header, and no request that can
  fail. The template gives the origin in a Jinja comment.
- **Wordmark:** `<span class="webui-brand-blue">Blue</span><span class="webui-brand-grey">Banquise</span>`,
  with the official colors: "Blue" `#108bde` in both themes, "Banquise" `#565656` in light mode
  and `#969696` in dark mode. The icon outlines follow the same rule as the official variants
  (`#141414` light, `#c8c8c8` dark, through `currentColor`). Contrast is checked in task 3.1. If
  the blue falls under 4.5:1 on the dark bar, the dark variant's lighter blue `#249ff2` is used
  there.
- **Pack cards:** `column is-one-third-desktop is-half-tablet is-full-mobile`, with the box at
  `height: 100%`. The band is a 0.4rem top border on the box (`webui-pack-card` plus `state-*`
  border colors), set by the existing script where it sets the square today. The square is
  removed, and the state word stays.
- **Host squares:** `.tile-host` becomes 1.4rem, with `a.tile-host:focus-visible { outline: 2px
  solid var(--bulma-link); outline-offset: 2px }`. The script that sets `title` also sets
  `aria-label` to the same text (overview, supervision, slurm and operation maps).
  - The legend squares use the same class, so they grow too, which keeps them consistent.

## As implemented

- **Icon:** the 20 iceberg paths of the official light SVG (the 12 wordmark paths dropped), fills
  kept as in the logo (`#108bde`, the five above-water ones at 30% opacity), outlines in
  `currentColor`, numbers rounded to one decimal, square viewBox measured by Chromium. At 28 and
  16 pixels the logo's own stroke widths (0.7 to 1 unit of 135) came out at about 0.2px, nearly
  invisible: the strokes are drawn at a fixed 1px (`vector-effect="non-scaling-stroke"`), compared
  side by side with 1.5px, which smudged at 16px. Inline icon 3.6 KB, favicon data URI 3.8 KB:
  about 7.4 KB per page, not 4 KB.
- **Wordmark contrast:** "Blue" `#108bde` measured 3.48:1 on the light top bar and 4.74:1 on the
  dark one. The brand is 1.25rem (20px) and is set to weight 700, which makes it large text for
  WCAG 1.4.3, where 3:1 is required; the official blue is kept in both themes. "Banquise" is 7.0:1
  (light) and 5.8:1 (dark), the icon outline 12.1:1 and 14.6:1.
- **Pack cards:** the state is in `data-state` on the card (set by the script), the band color in
  CSS; the state colors became shared variables (`--webui-state-*`) used by the squares and the
  bands. The federator host page got the same cards.
- **Accessible names:** a shared `labelTile(tile, text)` sets `title` and `aria-label`, and
  `role="img"` on squares without a link (viewers), so they have a name too.
- **Tests:** the layout test now reads the wordmark from `.webui-brand-text` and checks the icon
  (`aria-hidden`) and the favicon (data URI, under 4 KB) on every page; the explorer test that
  forbids outside URLs allows `data:image/` URIs, which load nothing.

## Risks / Trade-offs

- [The inline SVG makes every page about 4 KB bigger] → Pages are small and served on the
  management network.
- [The logo licence] → It rests on the user's confirmation, recorded here. If maintainers
  decide otherwise, removing the inline SVG and the favicon line reverts it.
- [Bigger squares make large clusters' maps taller] → 1.4rem keeps a 1000-host group within a few
  rows on a desktop. The map already wraps.
