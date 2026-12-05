# Design

## Context

- Each pack builds `cluster.text` from its counts (supervision and operation count states, Slurm
  also CPUs and jobs). Cards split that text into chips (`showFacts()`).
- The FederatorSummary schema must be identical in every pack (checked by `check_openapi.py`).
- The order of the menu and the cards is `bluebanquise_webui_packs`, set by the administrator.

## Goals / Non-Goals

**Goals:** numbers read at a glance with their meaning, from the packs' own data; a stable card
layout; the order Supervision, Operation, Slurm wherever this repository shows the packs.

**Non-Goals:** facts on the host page (host summaries are one sentence); imposing an order on
administrators who set another one.

## Decisions

- **Facts are data, not parsing:** the packs know what each count means; the WebUI does not guess
  it from words like "drained". Zero counts are listed so cards keep the same tiles.
- **Tile:** a wrapping row of tiles (see As implemented), each with a 3px left bar
  in `--webui-state-<state>` (palette aware; none for neutral facts), the value in 1.4rem bold, the
  label in 0.75rem weak text; a share shows "value / total", wider, with a fill bar;
  zero shows the value in the weak text color (still at WCAG AA). Built with `element()` and
  `textContent`, the bar width set with `style.width`.
- **Order:** the demo menu, and a complete example in the federator README and commented defaults,
  in the order cluster, supervision, operation, slurm. Not enforced in code.

## As implemented

- Tiles first used a grid of equal columns: "maintenance" was cut mid-word in a 1/3-width card.
  They now wrap in a row: each tile is at least as wide as its label (labels never break) and the
  tiles grow to fill their row; the share tile starts wider. Tiles have the card's background and a
  thin border (a shaded background lowered the contrast of the weak label text).
- Checks (Chromium): facts 17/17 (card order, the tiles of each pack with their states, operation's
  neutral "off", Slurm's dimmed zero and "240 / 472" with a 51% bar, palette marks, the order in the
  menu, About and the API explorer, WCAG AA and no overflow in light and dark, both palettes, 1280
  and 390); every page text at WCAG AA in all themes and dark styles; cards 16/16, cluster list
  29/29, state colors 274/274, phone, buttons 16/16, display settings 32/32, session 15/15, About
  15/15, cross-origin writes 3/3; tests 395 (3.13) and 370 + 2 skipped (3.9).

## Risks / Trade-offs

- [Slurm's card holds seven tiles] → Two rows on desktop; the CPU share spans two columns.
