# webui-pack-cards Specification

## Purpose

Makes a pack card readable at a glance: its state first, then its facts, then the age of its data.

## Requirements

### Requirement: Pack card layout
Each pack card of the overview and of the host page SHALL show, in this order: the pack name, its
facts as separate chips or tiles (text split at its commas, never inside parentheses, and not when
it starts with a label such as "failed: ssh, ..."), and the age of the data. The pack state SHALL
be the colored band on top of the card, without a state badge (removed after review).

#### Scenario: Slurm in error
- **WHEN** the Slurm pack reports "6 ok, 2 drained, 2 down" in error
- **THEN** its card has the error band, and shows "6 ok", "2 drained" and "2 down"

#### Scenario: Host error with probe names
- **WHEN** the supervision pack reports "error (ssh, ssh_check_fs_usage)" for a host
- **THEN** the host page card shows it as one chip

### Requirement: Card notice
A card SHALL show a short notice next to the pack name only when it can not show its numbers:
loading, unavailable, old data, or not managed by the pack (host page).

#### Scenario: Pack not answering
- **WHEN** the Slurm pack does not answer
- **THEN** its card says "unavailable", with the reason under it

### Requirement: The whole card is a link
The whole card SHALL open the pack (the host's page in the pack, on the host page), lift slightly
on hover, and show a focus ring when its link has the keyboard focus.

#### Scenario: Keyboard
- **WHEN** an operator tabs to a pack card
- **THEN** the card shows a focus ring, and Enter opens the pack
