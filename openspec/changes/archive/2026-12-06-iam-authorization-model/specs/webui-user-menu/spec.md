# Spec Delta

## MODIFIED Requirements

### Requirement: User menu
The top bar SHALL show a user menu button with the user name and roles, in place of the Log out
button. The menu SHALL hold My access, Switch user, Log out and About, and SHALL work with the
mouse and the keyboard (Escape closes it).

#### Scenario: Opening the menu
- **WHEN** a user opens the user menu
- **THEN** it lists My access, Switch user, Log out and About

#### Scenario: Several roles
- **WHEN** a user has the roles operator and slurm-operator
- **THEN** the user menu button shows the user name and both roles
