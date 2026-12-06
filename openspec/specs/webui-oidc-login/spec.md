# webui-oidc-login Specification

## Purpose

Lets the site's identity provider log WebUI users in, so the packs never handle their passwords,
and its groups decide their access.

## Requirements

### Requirement: Authentication mode
The administrator SHALL choose the authentication mode of every pack at once: `local` (the
default, users and passwords of the inventory) or `oidc` (the site's OpenID Connect provider).

#### Scenario: Upgrade without change
- **WHEN** an inventory without the mode setting is deployed
- **THEN** every pack keeps asking for the local users' passwords as before

### Requirement: Login through the identity provider
In `oidc` mode, a page opened without a session SHALL send the browser to the identity provider,
and back to that page once logged in. The packs SHALL never receive a password.

#### Scenario: First page of the day
- **WHEN** a user opens `/webui/slurm/` without a session
- **THEN** the identity provider's login page is shown, and after login the Slurm page

### Requirement: One session for every pack
A login SHALL give one session for every pack of the host. The session SHALL end after an idle
time and after a maximum duration, both set in the inventory.

#### Scenario: Idle user
- **WHEN** a user does nothing for longer than the idle time, then opens a page
- **THEN** the identity provider is asked again

### Requirement: Identity from the identity provider
In `oidc` mode, the user name and the groups SHALL come from claims of the identity provider, the
claim names set in the inventory. The groups SHALL be matched against the bindings exactly as local
users' groups.

#### Scenario: Group from the identity provider
- **WHEN** a user whose groups claim holds `gpu-team` logs in, and `gpu-team` is bound to role `slurm-operator` on `@mg_gpu`
- **THEN** the user can drain the nodes of `mg_gpu` and nothing else

### Requirement: Identity cannot be forged
The user name and groups SHALL reach the packs only from Apache, after the identity provider
login. Identity headers sent by a client SHALL be ignored.

#### Scenario: Client sends identity headers
- **WHEN** a logged-in viewer sends a request with headers naming another user and the group `hpc-ops`
- **THEN** the pack sees the viewer's own name and groups

### Requirement: Session end on API calls
In `oidc` mode, an API call made after the session ended SHALL get 401 instead of a login page,
and the page SHALL say that the session ended and how to log in again.

#### Scenario: Session ended behind an open page
- **WHEN** a page refreshes its data after the session ended
- **THEN** it shows that the session ended, with a way to log in again

### Requirement: Mode settings are checked
The role SHALL fail in `oidc` mode when the issuer, the client id, the client secret or the crypto
passphrase is missing, or when HTTPS only is off, unless plain HTTP is explicitly allowed for a
test lab.

#### Scenario: HTTP in production
- **WHEN** `oidc` mode is set without `bluebanquise_webui_https_only`
- **THEN** the role fails, saying that session cookies would travel unencrypted
