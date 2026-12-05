# Proposal

## Why

User review of the pack cards (screenshot): the counts are still plain text chips ("2 error",
"240/472 CPUs allocated"); each number should be shown visually, not only as text. And the packs
should come in the order Supervision, Operation, Slurm everywhere, not Supervision, Slurm,
Operation.

## What Changes

- **Facts in the summary contract:** every pack adds `cluster.facts` to `GET api/summary`: a list
  of `{value, label, state, total}` (state: ok, error, maintenance, unknown, or null for a neutral
  fact; total: optional, for a share such as CPUs). Fields are only added: contract 1. The
  `cluster.text` sentence stays, for other readers.
  - supervision: ok, error, maintenance, unknown hosts;
  - operation: on (ok), off (neutral), BMC error (error), unknown;
  - slurm: ok, drained (maintenance), down (error), unknown nodes; CPUs allocated of total; jobs
    running and pending (neutral).
- **Fact tiles on the pack cards:** each fact is a small tile: the number large, its label under
  it, a bar in its state color on the left; a share gets a fill bar; a count of zero is dimmed.
  A pack without facts (older) keeps the chips.
- **Pack order** Supervision, Operation, Slurm: in the demo, and as the recommended order in the
  documentation and the commented defaults of `bluebanquise_webui_packs`, which sets the order of
  the menu, the cards, the host page, About and the API explorer.

## Capabilities

### New Capabilities
- `webui-pack-facts`: the facts of the summary contract and their tiles.

### Modified Capabilities
<!-- pack-openapi-contracts: FederatorSummary gains cluster.facts, identical in every pack. -->

## Impact

- The three pack daemons (summary), their `openapi.yaml` (shared FederatorSummary schema), the
  federator README (contract, order), the commented defaults; federator `index.html`, shared JS and
  CSS (tiles); the demo menu; tests.
