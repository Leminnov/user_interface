# webui-branding Specification

## Purpose

Shows the BlueBanquise identity on every WebUI page, in the top bar and in browser tabs, in both
light and dark themes.

## Requirements

### Requirement: Logo in the top bar
The top bar of every page of every pack SHALL show the BlueBanquise iceberg icon, derived from the
official logo, before the "BlueBanquise" text. The text is styled like the official wordmark: "Blue"
in blue, "Banquise" in grey. The icon outlines SHALL follow the theme: dark on a light page,
light on a dark page.

#### Scenario: Light and dark
- **WHEN** a page is shown in light mode, then in dark mode
- **THEN** the icon and the wordmark are visible and contrasted in both

#### Scenario: Phone
- **WHEN** a page is shown at 390 pixels wide
- **THEN** the icon stays visible, and only the text may be shortened

### Requirement: Favicon
Every page of every pack SHALL declare a favicon showing the same icon, without an extra
request that can fail.

#### Scenario: Browser tab
- **WHEN** a WebUI page is opened
- **THEN** its tab shows the iceberg icon, and no request for /favicon.ico returns 404
