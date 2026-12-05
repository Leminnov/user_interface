# Spec Delta

## ADDED Requirements

### Requirement: The explorer follows the WebUI theme
The API explorer SHALL use Swagger UI's dark theme when the WebUI is in dark mode (system theme
or moon/sun button) and its light theme otherwise, including when the theme is switched while the
page is open. Every text of the explorer, with its operations expanded, "Try it out" open, the
schemas and the Authorize dialog shown, SHALL meet WCAG AA contrast (4.5:1, or 3:1 for large
text) in both themes. The vendored Swagger UI files SHALL NOT be edited.

#### Scenario: Dark system theme
- **WHEN** an operator with a dark system theme opens the explorer
- **THEN** the API title, descriptions, parameters, responses, schemas and the Authorize dialog are light text on dark backgrounds, readable at WCAG AA

#### Scenario: Switching the theme on the page
- **WHEN** the operator presses the moon/sun button on the explorer
- **THEN** the explorer switches theme at once, without reloading the page or losing the expanded operations

#### Scenario: Light theme
- **WHEN** the explorer is shown in light mode
- **THEN** it keeps Swagger UI's light look, and the method labels and buttons that were under WCAG AA use darker shades of the same colors
