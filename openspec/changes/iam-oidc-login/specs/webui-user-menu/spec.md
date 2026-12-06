# Spec Delta

## MODIFIED Requirements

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
