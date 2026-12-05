# webui-phone-layout Specification

## Purpose

Makes every WebUI page usable on a phone-sized screen, with no content cut and no sideways
scrolling of the page.

## Requirements

### Requirement: Pages fit a phone-sized window
Every WebUI page of every pack SHALL fit a 390 pixels wide window: the page itself SHALL NOT
scroll sideways. Wide tables MAY scroll inside their own box.

#### Scenario: Slurm overview on a phone
- **WHEN** the Slurm overview is opened in a 390 pixels wide window
- **THEN** the page is no wider than the window, and the legend is entirely visible

#### Scenario: Wide table
- **WHEN** the "Last actions" table is wider than the screen
- **THEN** it scrolls inside its box, and the rest of the page does not move sideways

### Requirement: Count cards stay readable on phones
On screens narrower than 769 pixels, count cards SHALL show at most two per row, and each number
SHALL fit on one line.

#### Scenario: CPUs allocated
- **WHEN** the Slurm overview shows "240 / 472" CPUs on a 390 pixels wide window
- **THEN** the number is on one line, in a card that shares its row with at most one other card

### Requirement: Compact menu on phones
On screens narrower than 769 pixels, the packs menu SHALL be a single row of links, scrolling
sideways when needed, with the current pack highlighted. Wide screens SHALL keep the vertical
menu.

#### Scenario: Phone
- **WHEN** a page is opened on a 390 pixels wide window
- **THEN** the packs menu takes one row below the top bar, and the page title is visible without scrolling

#### Scenario: Desktop
- **WHEN** a page is opened on a 1280 pixels wide window
- **THEN** the menu is the vertical list on the left, as before
