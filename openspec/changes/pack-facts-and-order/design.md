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
- **Tile:** a grid of tiles (`repeat(auto-fill, minmax(5.5rem, 1fr))`), each with a 3px left bar
  in `--webui-state-<state>` (palette aware; none for neutral facts), the value in 1.4rem bold, the
  label in 0.75rem weak text; a share shows "value / total" and spans two columns with a fill bar;
  zero shows the value in the weak text color (still at WCAG AA). Built with `element()` and
  `textContent`, the bar width set with `style.width`.
- **Order:** the demo menu, and a complete example in the federator README and commented defaults,
  in the order cluster, supervision, operation, slurm. Not enforced in code.

## Risks / Trade-offs

- [Slurm's card holds seven tiles] → Two rows on desktop; the CPU share spans two columns.
