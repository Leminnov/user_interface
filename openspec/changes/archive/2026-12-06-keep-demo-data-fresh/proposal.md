# Proposal

## Why

`resources/workflow/webui_demo.py` writes its demo data once, at start. The pages flag data older
than three refresh periods as "old data", in grey: after 90 seconds for Slurm (refreshed every
30 s) and 3 minutes for operation (every 60 s). A few minutes into a demo, the overview and the
Slurm and operation maps are all grey, which hides the states the demo is meant to show and makes
the UI look broken.

## What Changes

- The demo keeps its data current, as the real workers do: every few seconds it updates the
  "read at" times of the Slurm state and the power states, and every few minutes the times of the
  supervision probe passes. States are not changed.
- Actions made from the pages during the demo (maintenance, notes, acknowledgements, jobs) are
  never overwritten.
- A `--frozen` option keeps today's behavior (data written once), to see the "old data" display
  on purpose.

## Capabilities

### New Capabilities
- `webui-demo`: what the local demo provides: packs, users, demo data, and data kept current.

### Modified Capabilities
<!-- None -->

## Impact

- `resources/workflow/webui_demo.py`, `tests/test_webui_demo.py`, and the "Local demo" section of
  `collections/management/README.md`.
- Demo only: no role, daemon or page changes.
