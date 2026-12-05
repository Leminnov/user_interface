# webui-dark-styles Specification

## Purpose

Lets each user pick the look of the dark theme among well-known palettes, with every text staying
readable.

## Requirements

### Requirement: Dark style setting
The Display panel SHALL offer a dark style: Default, Catppuccin Mocha, GitHub Dark, Nord or
Dracula. Default SHALL be the default. The style SHALL apply whenever the page is dark (System
with a dark system theme, or Dark) and SHALL NOT change light mode. The choice SHALL be saved in
the browser and applied before the page is drawn.

#### Scenario: Nord at night
- **WHEN** a user with Theme System and Dark style Nord opens a page while the system theme is dark
- **THEN** the page uses the Nord backgrounds, text and accent colors

#### Scenario: Light mode untouched
- **WHEN** the same user's system theme switches to light while the page is open
- **THEN** the page turns to the standard light theme at once

### Requirement: Readable texts in every theme and style
Every visible text of the WebUI pages and of the API explorer SHALL meet WCAG AA contrast
(4.5:1, or 3:1 for large text) in light mode, in the default dark mode and in each dark style.
The host state colors SHALL NOT depend on the dark style.

#### Scenario: Small grey texts
- **WHEN** a page shows "Updated…" or "Data from…" in dark mode, with any dark style
- **THEN** the text is at least 4.5:1 against its background

#### Scenario: Count numbers in light mode
- **WHEN** the operation page shows its counts in light mode
- **THEN** each colored number is at least 3:1 against the card
