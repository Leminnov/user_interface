# webui-user-menu Specification

## Purpose

Gives every WebUI page a way home through the logo, and groups the session actions and the About
information in one user menu.

## Requirements

### Requirement: Logo links to the cluster overview
On every page of every pack, the logo and the "BlueBanquise" wordmark SHALL be one link to the
cluster overview of the federator, with an accessible name that says so.

#### Scenario: Back home from a host page
- **WHEN** an operator on the Slurm page of c004 clicks the logo
- **THEN** the cluster overview opens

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

### Requirement: Switch user and log out
Switch user SHALL forget the login of every pack and ask for a login at once. Log out SHALL forget
it and open a logged-out page, served without login, that shows no cluster data and offers a Log in
button back to the cluster overview. In `oidc` mode both SHALL end the identity provider session.

#### Scenario: Log out
- **WHEN** a user chooses Log out
- **THEN** the logged-out page is shown without a login window, and pressing Log in asks for a login

#### Scenario: Switch user
- **WHEN** an operator chooses Switch user and logs in as a viewer
- **THEN** the page shows the viewer's name and role, and operator actions are refused

### Requirement: About dialog
Every page SHALL open an About dialog from the user menu, showing the WebUI collection version and,
for each pack of the menu, its version, contract, BlueBanquise core version and compatibility.

#### Scenario: About with a pack stopped
- **WHEN** the Slurm pack is stopped and a user opens About
- **THEN** Slurm is listed as not answering, and the other packs with their versions and compatibility
