# webui-page-layout Specification

## Purpose

Gives every page of every WebUI pack the same layout, so operators always find the session
controls, the packs menu and the notifications in the same place.

## Requirements

### Requirement: Session controls are in the top right corner
Every WebUI page of every pack SHALL show, at the right end of a top bar: the logged in user's
name, their level, the dark/light mode button and the Log out button. The left menu SHALL NOT show
them anymore.

#### Scenario: Operator on a wide screen
- **WHEN** an operator opens any page of the slurm pack on a 1280 pixels wide window
- **THEN** their name, the tag operator, the mode button and Log out are at the right end of the top bar

#### Scenario: Every pack
- **WHEN** a user opens the federator, supervision, slurm and operation pages
- **THEN** the session controls are at the same place on each

### Requirement: The top bar stays visible
The top bar SHALL span the whole width of the window and stay at the top when the page scrolls.
On a narrow screen, it SHALL stay above the menu, with the session controls still on its right
side.

#### Scenario: Long page
- **WHEN** a user scrolls down a long hosts list
- **THEN** the top bar, with Log out, is still visible

#### Scenario: Phone-sized window
- **WHEN** a page is opened on a 390 pixels wide window
- **THEN** the top bar comes first, its session controls are on the right, and nothing overflows the window

### Requirement: Left menu content
The left menu SHALL keep the packs list, the pages of the current pack and the pack name and
version, below the top bar.

#### Scenario: Navigating between packs
- **WHEN** a user clicks Supervision in the left menu of the slurm pack
- **THEN** the supervision overview opens, with the same top bar

### Requirement: Session controls keep working
Log out and the dark/light mode button SHALL behave as before the move. The mode choice is still
remembered by the browser, and Log out still makes the browser ask for a login on the next page.

#### Scenario: Log out from the top bar
- **WHEN** an operator clicks Log out in the top bar and opens another pack
- **THEN** the browser asks for a user and password

#### Scenario: Dark mode
- **WHEN** a user clicks the mode button and reloads the page
- **THEN** the page is still in the chosen mode

### Requirement: Notifications do not cover the session
Notifications SHALL appear below the top bar, on the right, never over the session controls.

#### Scenario: Action notification
- **WHEN** an action shows a notification
- **THEN** the Log out button stays visible and clickable
