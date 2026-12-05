# Design

## Context

- Theme today: an early script in `webui_base.html` sets `data-theme` on `<html>` from
  `localStorage.theme`; Bulma follows `prefers-color-scheme` when the attribute is absent. The
  moon/sun button (`#theme-toggle`) always sets the attribute, so the system theme is lost once
  pressed. The API explorer follows `currentTheme()` through a MutationObserver on `data-theme`
  and a `matchMedia` listener.
- State colors: since `polish-overview-and-logo`, the four colors are CSS variables
  (`--webui-state-ok`...) used by `.state-*` (map squares, legends, rows) and the overview card
  bands. Host list rows (`tr.row-host`) set their text color per state: white, or dark for ok and
  unknown.
- Palette measurement (scratch script): Machado 2009 matrices at full severity in linear RGB,
  CIE76 ΔE in Lab, worst pair over normal vision and the three simulations.
  - Standard: worst 15 (ok/unknown under deuteranopia); against cards, ok 2.1:1 and unknown
    2.0:1 on white, maintenance 3.2:1 on dark.
  - Okabe-Ito variants: worst 13 to 20, mostly the grey against a color.
  - A search over hues that keep the meanings (ok green to cyan, error red to orange,
    maintenance blue to violet, unknown grey), requiring 3:1 against both card backgrounds:
    ok `#0a9bc7`, error `#ff5805`, maintenance `#b300ff`, unknown `#636363`, worst pair 35.

## Goals / Non-Goals

**Goals:** System theme by default and selectable again; a measured colour-blind safe palette;
readable row text; small and accessible controls that fit the 390px top bar.

**Non-Goals:** more themes (high contrast, custom colors); server-side user preferences (the
browser is enough, and works without changing the user file); changing the Bulma colors of tags
and counts, which always come with a word.

## Decisions

- **One Display button, one panel.** A `<details class="webui-settings">` in the session nav,
  before Log out: the `<summary>` is a small icon button ("Display settings" as its accessible
  name), the panel holds two `<fieldset>` of radio buttons (Theme, State colors). Native elements:
  keyboard and screen readers work without ARIA plumbing. The script closes it on Escape and on a
  click outside. The panel is positioned under the top bar, right-aligned, inside the window at
  390px.
  - Alternative rejected: a cycling button (system, light, dark). Three states behind one icon are
    hard to read, and the palette needs a place anyway.
- **Storage and early apply.** `localStorage.theme`: `system`, `light` or `dark` (absent means
  system, so existing values keep working); `localStorage.palette`: `standard` or `colorblind`.
  The early script sets `data-theme` (or removes it for system) and `data-palette="colorblind"`
  before drawing. Changing a radio applies and saves at once. `currentTheme()` is unchanged, so the
  explorer keeps following it (attribute removal triggers its observer; the system change its
  `matchMedia` listener).
- **Palette as variables.** `[data-palette="colorblind"]` redefines the four `--webui-state-*`
  variables and new `--webui-state-*-text` variables for row text. Rows use the text variables:
  standard ok, error and unknown dark (`#14161a`), maintenance white; colour-blind ok and error
  dark, maintenance and unknown white. Measured: every pair at least 4.5:1 (lowest 5.02:1,
  standard error with dark text).
- **Hatch:** in the colour-blind palette, `.tile-host.state-error` gets
  `repeating-linear-gradient(45deg, ...)` dark stripes over the orange, so legends and maps show
  it the same way.

## As implemented

- As designed. The palette panel is 240px wide and sits inside the window at 390px.
- Measured in Chromium from the computed colors (32/32 checks): colour-blind worst pair 35.0
  (standard 15.2); states on the cards 3.16:1 to 6.01:1 (light) and 3.01:1 to 5.74:1 (dark); row
  text 4.82:1 to 6.01:1 (colour-blind) and 5.02:1 to 8.83:1 (standard). System follows a live
  system change on a pack page and on the API explorer; Light and Dark survive a reload; a theme
  saved by the earlier moon/sun button still applies; the panel opens with Enter, radio buttons
  change with the arrows, Escape closes it and gives the focus back to the button.
- Left as designed: the count numbers above the maps keep the Bulma colors (green, red, blue) in
  the colour-blind palette. They always come with their label, but next to an orange and blue map
  they look inconsistent; making them follow the palette is a small follow-up if wanted.

## Risks / Trade-offs

- [The theme takes two clicks instead of one] → The panel also holds the palette, and System
  removes most reasons to switch by hand.
- [The colour-blind palette changes meanings users know (green = ok)] → It is opt-in, the legend
  of every map shows it, and tooltips and screen reader names still give the state in words.
- [Standard error rows change from white to dark text] → The only way to reach 4.5:1 on that red
  without changing the standard color.
