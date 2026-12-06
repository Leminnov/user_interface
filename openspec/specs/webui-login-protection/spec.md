# webui-login-protection Specification

## Purpose

Limits password guessing against the WebUI packs and lets a user end their session on a shared
console, while keeping HTTP Basic auth and the single login shared by every pack.

## Requirements

### Requirement: Failed logins are throttled per client address
A pack SHALL count failed logins per client address over a sliding window
(`bluebanquise_webui_login_failure_window`, default 300 seconds). Once the count reaches
`bluebanquise_webui_login_max_failures` (default 10), the pack SHALL answer 429 with
`Retry-After` until the oldest failure leaves the window, without checking any password.

#### Scenario: Guessing passwords
- **WHEN** one address sends 10 wrong passwords within 5 minutes
- **THEN** its 11th request gets 429 with a `Retry-After` header, and no password hash is computed

#### Scenario: Window expires
- **WHEN** the oldest counted failure is more than 300 seconds old
- **THEN** that address can try again and gets a normal 401 or 200

#### Scenario: Other clients unaffected
- **WHEN** one address is throttled
- **THEN** a user logging in from another address is served normally

### Requirement: The client address is the one Apache saw
Behind Apache, the client address SHALL be the last `X-Forwarded-For` entry, when the direct peer
is a loopback address. Otherwise it SHALL be the direct peer address. Earlier `X-Forwarded-For`
entries SHALL be ignored.

#### Scenario: Spoofed header
- **WHEN** a client sends `X-Forwarded-For: 1.2.3.4` through Apache, which appends its real address
- **THEN** failures count against its real address, not 1.2.3.4

### Requirement: Throttling is visible to admins
A pack SHALL log a warning naming the address and the attempted user names when an address
becomes throttled. Failures for one user name from several addresses SHALL be logged, but SHALL
NOT lock that user.

#### Scenario: Address becomes throttled
- **WHEN** an address reaches the failure limit
- **THEN** the pack journal has one warning line for it, until its window ends

#### Scenario: Attacker targets a known user
- **WHEN** many addresses fail logins for `admin`
- **THEN** `admin` can still log in from a non-throttled address

### Requirement: Throttling settings are shared and validated
The thresholds SHALL be set once for all packs, from inventory variables, and every pack SHALL
read them without a restart. Values that are not positive integers SHALL fail the role.

#### Scenario: Changed limit
- **WHEN** an admin sets `bluebanquise_webui_login_max_failures: 5` and runs one pack role
- **THEN** every running pack applies the new limit without a restart

### Requirement: Users can log out
Every WebUI page SHALL show a "Log out" control, for every pack at once. In `local` mode and on the
emergency listener, using it SHALL make the browser drop the credentials cached for the WebUI and
show the login prompt on the next page, and the logout request SHALL NOT count as a failed login.
In `oidc` mode, it SHALL end the WebUI session and the identity provider session.

#### Scenario: Shared console
- **WHEN** an operator clicks "Log out" in the Slurm pack and then opens the supervision pack
- **THEN** the browser asks for a user and password (`local`), or the identity provider asks for a login (`oidc`)

#### Scenario: Logout is not a failure
- **WHEN** a user logs out 20 times in a row in `local` mode
- **THEN** their address is not throttled

### Requirement: The logout user name is reserved
The user name used by the logout mechanism SHALL be refused in `users.yml` and `users.d`, both by
the role and by the daemons.

#### Scenario: Inventory defines that user
- **WHEN** `bluebanquise_webui_users` contains that name
- **THEN** the role fails with a message saying the name is reserved
