# Design

## Context

- Supervision `host.html`: `button is-primary` (Probe now), `is-danger` (Acknowledge error),
  `is-link` (Start maintenance), `is-link is-light` (Stop maintenance), plain (Add note). The page
  already loads `maintenance.active` and `summary.latched` (`GET api/hosts/<host>`) and refreshes
  them.
- Slurm `index.html` and `host.html`: `is-link` (Drain), `is-success` (Resume). Operation
  `index.html` and `host.html`: `is-success` (On), `is-danger` (Off), `is-warning` (Reset), plain
  boot devices (PXE, Disk, BIOS).
- Off, Reset, Drain and Resume already ask for confirmation (`confirm()`). The server checks
  levels and states whatever the buttons show.
- `improve-dark-mode-contrast` (same branch) replaces `is-light` with `is-soft`. This change
  removes the Stop maintenance `is-light` altogether.

## Goals / Non-Goals

**Goals:** colors that mean something (red means disruptive), fewer competing colors, and the
current state reflected in the buttons.

**Non-Goals:** custom confirmation dialogs (browser `confirm()` stays), new actions, or changing
which levels may act.

## Decisions

- **Classes:** disruptive actions `button is-danger is-outlined`; the main action of an area
  `button is-link` (supervision: Probe now); others `button`. Bulma's outlined and plain buttons
  follow the theme, so dark mode stays readable.
- **No main action in the operation and Slurm areas.** Every power or drain action is either
  disruptive or deliberate, and none deserves the emphasis. The nodeset field stays the focus.
- **Availability in supervision:** the page function that renders the host state also sets
  `disabled` and `title` on Acknowledge, Start maintenance and Stop maintenance, from `latched`
  and `maintenance.active`. The page already refreshes after each action and every
  `refresh` seconds, so the buttons follow the state. When the state is unknown (still loading),
  the buttons stay enabled: the server answers 409 with the reason, as today.
- **Alternative rejected:** hiding unavailable buttons. The layout would jump, and operators
  would not learn that the action exists.

- **Readable red outline (found during apply):** Bulma 1.0.4 draws `is-danger is-outlined` with
  the danger color at 70% lightness, 2.8:1 on a white box, and an outlined button does not fill on
  hover. A rule in the duplicated `bluebanquise-webui.css` uses Bulma's
  `--bulma-danger-on-scheme-l` (40% light, 70% dark) for the text and border, and a 12% red tint
  on hover, focus and press. Measured: 5.83:1 at rest and 5.16:1 hovered in light mode, 6.46:1 and
  5.52:1 in dark mode.

## Risks / Trade-offs

- [Operators used to green On and red Off] → The labels are unchanged, and Off and Reset are still
  red (outlined).
- [The button state lags the real state between refreshes] → The server still refuses (409), and
  the page shows its message.
