# Design

## Context

- Dark styles (`dark-styles`): `data-dark-style` on `<html>` set only while the page is dark, by
  the early script and the shared JS; one `:root[data-dark-style="..."]` block of Bulma variables
  per style; accent lightnesses lowered where white text needs it; every text measured.
- In light mode Bulma's levels are: main 100%, bis 98%, ter 96%, background 96%, borders 93% and
  86%, text 29%, strong 21%; the common rule sets the weak text at 45%.

## Goals / Non-Goals

**Goals:** four light styles faithful to their palettes' light variants, every text at WCAG AA,
the same mechanism as the dark styles.

**Non-Goals:** a Dracula light style (Dracula has no official light variant); custom colors.

## Decisions

- **Mirror of the dark styles:** `data-light-style` set only while the page is light; the early
  script and `applyStyles()` (shared JS, replacing `applyDarkStyle()`) set one or the other on every
  change (theme, style, system theme). Saved as `light-style`.
- **Blocks:** `:root[data-light-style="..."]`, palette values (HSL of the official colors):
  - Catppuccin Latte: base `#eff1f5`, mantle `#e6e9ef`, crust `#dce0e8`, surface `#ccd0da`, text
    `#4c4f69`; blue, mauve, green, red, yellow, sky accents.
  - GitHub Light (Primer): canvas `#ffffff`, subtle `#f6f8fa`, border `#d0d7de`, fg `#1f2328`,
    muted `#656d76`; accent blue, success, danger, attention.
  - Nord Light: nord6 `#eceff4`, nord5 `#e5e9f0`, nord4 `#d8dee9`, text nord0 `#2e3440`; frost
    nord10 and aurora accents.
  - Solarized Light: base3 `#fdf6e3`, base2 `#eee8d5`, text base00 `#657b83` darkened to reach
    4.5:1; blue, green, red, yellow accents.
- **Contrast:** measured with the page text script for each style; accent and text lightnesses
  adjusted where it fails (as for the dark styles), recorded below.
- **Panel:** fieldsets Theme, Light style, Dark style, State colors.

## Risks / Trade-offs

- [The panel gets taller] → About 500px, inside a 390x844 phone screen.
- [Adjusted colors differ from the originals] → Only where needed for WCAG AA, recorded.
