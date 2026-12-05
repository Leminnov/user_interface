# Design

## Context

- Bulma 1.0.4 builds its dark theme from variables on `:root`: the background hue and saturation
  (`--bulma-scheme-h`, `--bulma-scheme-s`), lightness levels (`--bulma-scheme-main-l`, `-bis-l`,
  `-ter-l`, `--bulma-background-l`, `--bulma-border-l`...), the text hue, saturation and
  lightnesses, and for each accent (`primary`, `link`, `info`, `success`, `warning`, `danger`) a
  hue, saturation and lightness. Derived colors (`--bulma-link`, `--bulma-scheme-main`...) are
  `hsl(var(...))` declared on `:root`, so redefining the components on `<html>` changes them.
  Inverted text lightnesses (`--bulma-link-invert-l`...) are computed when Bulma is built, for its
  own accent lightnesses.
- Display settings (`theme-and-palette-settings`): `data-theme` (forced theme) and `data-palette`
  on `<html>`, an early script in `webui_base.html`, the panel in the shared JavaScript.
- Measurement script (scratch): every visible text node of 13 pages and the API explorer of two
  packs, against its composed background, Display panel open. Baseline: light 36 texts under AA
  (4 kinds), dark 47 (9 kinds).

## Goals / Non-Goals

**Goals:** four dark styles faithful to their palettes' backgrounds and text, recognizable
accents, every text at WCAG AA, no flash of the wrong colors at load.

**Non-Goals:** light styles; custom colors; restyling Swagger UI per style (its dark theme keeps
its own operation colors, on the style's page background).

## Decisions

- **Attribute only while dark.** `data-dark-style="<name>"` is set on `<html>` only when the page
  is dark (forced dark, or system dark with no forced light), by the early script and by the
  shared JavaScript on every change (theme radio, style radio, system theme change). One CSS
  block per style, `[data-dark-style="nord"] { ... }`, without repeating it for the forced and the
  system cases. It is declared after Bulma, at the same specificity as Bulma's dark rules, so it
  wins.
- **What a style sets.** Background hue and saturation and the lightness levels of the palette's
  base, mantle and surface colors; text hue, saturation and lightnesses (body, strong, weak);
  accent hue and saturation from the palette (link: the palette blue; primary: its purple or
  blue; success, danger, warning, info: its green, red, yellow, cyan). Accent lightnesses stay
  Bulma's, so the inverted texts Bulma computed for them keep working; where the measurement shows
  a failure, the lightness is adjusted for that style.
  - Alternative rejected: exact accent colors (pastel lightnesses). White button text on pastel
    accents falls far under 4.5:1, and every inverted color would need redefining.
- **Common fixes** (all themes): `.has-text-grey` and `.menu-label` use `--bulma-text-weak`, with
  `--bulma-text-weak-l` set where needed (light and each dark style) to reach 4.5:1 on the menu and
  page backgrounds; `.has-text-success`, `-danger`, `-link`, `-warning`, `-info` use Bulma's
  `--bulma-*-on-scheme` colors, made for text on the page background; the selected small link
  button keeps its text readable, hovered or not.
- **Panel:** a third fieldset, "Dark style", with five radio buttons, saved as `dark-style`.

## Risks / Trade-offs

- [Accents are the palettes' hues at Bulma's lightness, not their exact pastel colors] → Needed
  for readable button text; backgrounds and body text, the bulk of the look, are the palettes'.
- [Swagger UI's operation colors do not follow the style] → They sit on the style's background
  and are measured readable; restyling Swagger UI per style is out of scope.
- [Five more radio buttons make the panel taller] → About 360px, inside a 390x844 phone screen.
