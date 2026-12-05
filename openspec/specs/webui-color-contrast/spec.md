# webui-color-contrast Specification

## Purpose

Keeps the state colors of the WebUI (banners, tags, buttons) readable in both light and dark
mode, so a dark-mode user is never shown glaring or illegible states.

## Requirements

### Requirement: State colors follow the theme
Notifications, tags and buttons that show a state SHALL use colors that follow the light or dark
theme. A light-only background SHALL NOT be shown on a dark page.

#### Scenario: Error banner in dark mode
- **WHEN** a host with an unacknowledged error is opened in dark mode
- **THEN** the banner uses a dark-toned red background with light text

#### Scenario: Light mode unchanged
- **WHEN** the same page is opened in light mode
- **THEN** the banner looks as before: light red background, dark text

### Requirement: State text has enough contrast
The text of every state notification, tag and button SHALL have a contrast ratio of at least 4.5:1
with its background, in light and dark mode.

#### Scenario: Old data chip
- **WHEN** the operation host page shows "old data (was on)" in dark mode
- **THEN** its text contrast with the chip background is at least 4.5:1
