# webui-action-buttons Specification

## Purpose

Makes action buttons tell their kind at a glance, the same way in every pack: disruptive actions
stand out, one main action per area, the rest stay quiet, and unavailable actions say why.

## Requirements

### Requirement: Disruptive actions are styled as such
Actions that stop or disturb work on hosts (power off, power reset, drain) SHALL be red outlined
buttons, in every pack and page that offers them. They keep their confirmation dialog.

#### Scenario: Operation power buttons
- **WHEN** the operation overview or host page is shown
- **THEN** Off and Reset are red outlined, and On is a plain button

#### Scenario: Slurm drain
- **WHEN** the Slurm overview or node page is shown
- **THEN** Drain is red outlined and Resume is a plain button

### Requirement: At most one main action per area
Each group of action buttons SHALL have at most one solid colored button, for its main harmless
action. Every other button SHALL be plain or outlined.

#### Scenario: Supervision host actions
- **WHEN** a supervision host page is shown
- **THEN** Probe now is the only solid colored button of the actions box

### Requirement: Unavailable actions are disabled with a reason
An action that cannot apply to the host's current state SHALL be disabled, with a tooltip giving
the reason. It SHALL become available again when the state changes, without reloading the page.

#### Scenario: Host in maintenance
- **WHEN** a supervision host is in maintenance
- **THEN** Start maintenance is disabled ("already in maintenance") and Stop maintenance is enabled

#### Scenario: Nothing to acknowledge
- **WHEN** a supervision host has no unacknowledged error
- **THEN** Acknowledge error is disabled ("no error to acknowledge")

#### Scenario: State changes
- **WHEN** the operator starts a maintenance from the page
- **THEN** after the page refreshes its data, Start is disabled and Stop is enabled
