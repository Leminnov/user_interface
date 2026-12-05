# Proposal

## Why

Action buttons use many solid colors at the same level, so nothing stands out and color carries
no meaning:
- supervision host page: Probe now (teal), Acknowledge error (red), Start maintenance (blue),
  Stop maintenance (light blue) and Add note (outlined), five styles in one row, with both
  maintenance buttons always shown;
- operation: power On (green), Off (red) and Reset (orange), all solid;
- Slurm: Drain (blue) and Resume (green).

Disruptive actions (power off, reset, drain) look no different from harmless ones (probe, note).

## What Changes

- One rule for action buttons in every pack:
  - disruptive actions (power off, power reset, drain) are red outlined;
  - at most one solid colored button per action area, for its main harmless action (Probe now);
  - every other action is a plain button.
- Buttons that do not apply right now are disabled, with a tooltip saying why: Acknowledge when
  there is no error to acknowledge, Start maintenance during a maintenance, Stop maintenance
  outside one.
- Behavior is unchanged: same actions, same confirmations, same server checks.

## Capabilities

### New Capabilities
- `webui-action-buttons`: how action buttons show their kind (main, disruptive, other) and when
  they are available.

### Modified Capabilities
<!-- None -->

## Impact

- Templates: supervision `host.html`; slurm `index.html` and `host.html`; operation
  `index.html` and `host.html`.
- `bluebanquise-webui.css` (duplicated, all packs): one rule so the red outline is readable in light
  mode (Bulma's outlined danger text is 2.8:1 on white). No API change.
