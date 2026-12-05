# Spec Delta

## Purpose

Makes a pack card readable at a glance: its state first, then its facts, then the age of its data.

## ADDED Requirements

### Requirement: Pack card layout
Each pack card of the overview and of the host page SHALL show, in this order: the pack name and
its state as a badge colored with the state color of the chosen palette (text at least 4.5:1); the
facts of the summary as separate chips (split at its commas, never inside parentheses, and not when
the text starts with a label such as "failed: ssh, ..."); the
age of the data. Old data and an unavailable pack SHALL say so in the badge.

#### Scenario: Slurm in error
- **WHEN** the Slurm pack reports "6 ok, 2 drained, 2 down" in error
- **THEN** its card shows an error badge, then the chips "6 ok", "2 drained" and "2 down"

#### Scenario: Host error with probe names
- **WHEN** the supervision pack reports "error (ssh, ssh_check_fs_usage)" for a host
- **THEN** the host page card shows it as one chip

### Requirement: The whole card is a link
The whole card SHALL open the pack (the host's page in the pack, on the host page), lift slightly
on hover, and show a focus ring when its link has the keyboard focus.

#### Scenario: Keyboard
- **WHEN** an operator tabs to a pack card
- **THEN** the card shows a focus ring, and Enter opens the pack
