# webui-display-settings Specification

## Purpose

Lets each WebUI user choose the theme and colors that suit them, remembered by their browser, on
every page of every pack.

## Requirements

### Requirement: Theme setting
The top bar of every page SHALL have a Display button opening a panel where the user chooses the
theme: System, Light or Dark. System SHALL be the default and SHALL follow the operating system
theme, including when it changes while a page is open. The choice SHALL be saved in the browser
and applied before the page is drawn. A theme saved by an earlier version (light or dark) SHALL
keep working.

#### Scenario: Back to the system theme
- **WHEN** a user who forced dark mode chooses System, and the operating system is in light mode
- **THEN** the page turns light at once, and later pages follow the operating system

#### Scenario: System theme changes
- **WHEN** System is chosen and the operating system switches to dark mode while a page is open
- **THEN** the page, including the API explorer, turns dark without a reload

### Requirement: State colors setting
In the same panel the user SHALL be able to choose the state colors: Standard (default) or
Colour-blind safe, saved in the browser. The chosen palette SHALL apply wherever host states are
shown by color: map squares, legends, overview pack cards and host list rows.

#### Scenario: Choosing the colour-blind palette
- **WHEN** an operator chooses Colour-blind safe on the supervision page, then opens the cluster overview
- **THEN** the map squares, the legend, the pack card bands and the host list rows use the colour-blind palette

### Requirement: Colour-blind palette guarantees
In the colour-blind safe palette, every pair of states SHALL be at least 30 apart (CIE ΔE) in
normal vision and under simulated protanopia, deuteranopia and tritanopia. Every state color SHALL
be at least 3:1 against the card background in light and dark mode. Error squares SHALL carry a
pattern, so that an error is not shown by color alone.

#### Scenario: Deuteranopia
- **WHEN** an operator with deuteranopia uses the colour-blind palette on the cluster map
- **THEN** ok, error, maintenance and unknown squares are clearly different, and error squares are hatched

### Requirement: Readable host list rows
In the host list, the text of each row SHALL be at least 4.5:1 against the row's state color,
in both palettes.

#### Scenario: Error row
- **WHEN** the supervision host list shows a host in error, in either palette
- **THEN** its row text is at least 4.5:1 against the error color
