# webui-light-styles Specification

## Purpose

Lets each user pick the look of the light theme among well-known palettes, with every text
readable.

## Requirements

### Requirement: Light style setting
The Display panel SHALL offer a light style: Default, Catppuccin Latte, GitHub Light, Nord Light or
Solarized Light, Default being the default. The style SHALL apply whenever the page is light (System
with a light system theme, or Light) and SHALL NOT change dark mode. The choice SHALL be saved in
the browser and applied before the page is drawn.

#### Scenario: Solarized in the day
- **WHEN** a user with Theme System and Light style Solarized Light opens a page while the system theme is light
- **THEN** the page uses the Solarized Light backgrounds, text and accent colors

#### Scenario: Dark mode untouched
- **WHEN** the same user's system theme switches to dark while the page is open
- **THEN** the page turns to the dark theme and its dark style at once

### Requirement: Readable texts in every light style
Every visible text of the WebUI pages and of the API explorer SHALL meet WCAG AA contrast (4.5:1,
or 3:1 for large text) in each light style. The host state colors SHALL NOT depend on the light
style.

#### Scenario: Solarized body text
- **WHEN** a page is shown with Solarized Light
- **THEN** its body text is at least 4.5:1 against the page background
