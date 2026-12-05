# webui-time-display Specification

## Purpose

Shows every time in the WebUI the same way in every pack, readable at a glance: local time, date
when not today, and how long ago, with the exact timestamp available on demand.

## Requirements

### Requirement: Times are shown in local time with their age
Every time shown on a WebUI page (probe passes, events, maintenance start, Slurm reason times,
job start and end) SHALL be shown in the browser's local time and language, followed by its age.
The time alone is shown for today, with the date otherwise.

#### Scenario: Recent event
- **WHEN** an event happened today at 19:02, eight minutes ago
- **THEN** the page shows "19:02 (8 min ago)" in the browser's time format

#### Scenario: Older maintenance
- **WHEN** a maintenance started yesterday at 09:12
- **THEN** the page shows the date and the time, and "1 day ago" or the hours elapsed

### Requirement: The exact timestamp stays available
Each displayed time SHALL be a `<time>` element whose `datetime` attribute and tooltip hold the
exact timestamp, with seconds and offset.

#### Scenario: Hover
- **WHEN** an operator hovers over a displayed time
- **THEN** the tooltip shows the full timestamp

### Requirement: Times without an offset are not shifted
A timestamp without a UTC offset (Slurm reason times) SHALL be shown as written, never converted
to another time zone.

#### Scenario: Slurm reason time
- **WHEN** Slurm reports a reason time of 2026-12-05T10:00:00
- **THEN** the page shows 10:00, whatever the browser's time zone

### Requirement: Probes that did not run are named so
A probe result without an exit code SHALL be shown as "did not run" (the output then says why),
never as "exit code null".

#### Scenario: SSH gate failed
- **WHEN** an ssh probe was skipped because the SSH connection failed
- **THEN** its line says "did not run" and its output says "Skipped: SSH connection to the host failed"
