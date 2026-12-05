# cluster-overview-display Specification

## Purpose

Makes the cluster overview easy to read at a glance: pack states that stand out, and host squares
that are easy to point at, with the mouse or the keyboard.

## Requirements

### Requirement: Pack cards fill the row and show their state
The overview's pack cards SHALL fill the width: three per row on desktop, two on tablet, one on
phone, all of equal height in a row. Each card SHALL show its pack state as a colored band, using
the map colors, together with the state word.

#### Scenario: Pack in error
- **WHEN** the supervision pack reports error
- **THEN** its card has a red band and says "error"

#### Scenario: Old data
- **WHEN** a pack's data is old
- **THEN** its card has a grey band and says "old data"

### Requirement: Host squares are easy to target
Host squares on every map SHALL be at least 1.4rem wide. Linked squares SHALL show a visible
outline when focused with the keyboard. Each square SHALL have an accessible name equal to its
tooltip text (host name and states).

#### Scenario: Keyboard navigation
- **WHEN** an operator tabs through the cluster map
- **THEN** the focused square is outlined, and a screen reader reads its host name and states
