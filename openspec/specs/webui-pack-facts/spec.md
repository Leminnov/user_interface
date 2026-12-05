# webui-pack-facts Specification

## Purpose

Shows the numbers of each pack as visual facts with their meaning, from data the pack gives, not
from parsing a sentence.

## Requirements

### Requirement: Facts in the summary
The summary of every pack SHALL include `cluster.facts`, a list of facts, each with a number
(`value`), a `label`, a `state` (ok, error, maintenance, unknown, or null when the fact is neutral)
and, for a share, a `total`. The state counts of a pack SHALL be listed even when zero. The
contract SHALL stay 1.

#### Scenario: Slurm
- **WHEN** Slurm has 6 nodes ok, 2 drained, 2 down, 240 of 472 CPUs allocated, 17 jobs running and 5 pending
- **THEN** its facts are 6 ok (ok), 2 drained (maintenance), 2 down (error), 0 unknown (unknown), 240 CPUs allocated of 472, 17 running and 5 pending (neutral)

### Requirement: Fact tiles
A pack card SHALL show each fact as a tile: the number large, its label under it, a mark in its
state color (none when neutral), a fill bar for a share, a dimmed number for zero; every text at
WCAG AA. A pack without facts SHALL keep the chips of its summary text.

#### Scenario: Shares
- **WHEN** the Slurm card shows 240 of 472 CPUs allocated
- **THEN** its tile reads "240 / 472" and shows a bar filled to about half

### Requirement: Recommended pack order
The demo, the documentation and the commented defaults SHALL list the packs in the order
Supervision, Operation, Slurm, after the cluster overview.

#### Scenario: Demo menu
- **WHEN** the demo runs
- **THEN** the menu, the cards and About list Supervision, Operation, Slurm in this order
