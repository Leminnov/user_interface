# webui-transport-security Specification

## Purpose

Makes sure WebUI credentials, sent with every request under HTTP Basic auth, travel only over
HTTPS when the admin asks for it, and warns clearly when they do not.

## Requirements

### Requirement: HTTPS only is an opt-in shared setting
`bluebanquise_webui_https_only` SHALL default to false. When true, each pack's Apache
configuration SHALL redirect a plain-HTTP request for its prefix to the same URL over HTTPS, with
a permanent redirect, before the request reaches the pack.

#### Scenario: HTTP request with HTTPS only
- **WHEN** the variable is true and a browser opens `http://mgt1/webui/slurm/`
- **THEN** Apache answers 301 to `https://mgt1/webui/slurm/`, and the daemon receives nothing

#### Scenario: Default
- **WHEN** the variable is not set
- **THEN** plain HTTP is served as before

### Requirement: TLS terminated in front of Apache is recognized
With HTTPS only on, a request SHALL NOT be redirected when it carries
`X-Forwarded-Proto: https`, so TLS can end at a proxy such as HAProxy in front of Apache.

#### Scenario: HAProxy terminates TLS
- **WHEN** HAProxy forwards an HTTPS request over HTTP with `X-Forwarded-Proto: https`
- **THEN** Apache proxies it to the pack without a redirect

### Requirement: HSTS is sent over HTTPS
With HTTPS only on, responses for a pack's prefix served over HTTPS SHALL carry
`Strict-Transport-Security` with a max-age of at least one year.

#### Scenario: HTTPS response
- **WHEN** a pack page is served over HTTPS with the setting on
- **THEN** the response includes the HSTS header

### Requirement: Plain HTTP is flagged at deployment
When the setting is false, each pack role SHALL print a warning during the play that WebUI
passwords travel unencrypted.

#### Scenario: Deploying without HTTPS
- **WHEN** a pack role runs with the setting false
- **THEN** the play output contains the warning, and the play does not fail

### Requirement: Pack daemons reachable only through Apache
The WebUI and REST API daemon of each pack SHALL listen on a Unix socket that only Apache and the
pack daemons can open, in both authentication modes, and on no network port. (The Prometheus
exporter of Supervision is not concerned.)

#### Scenario: Local account on the management host
- **WHEN** an unprivileged account of the management host tries to connect to a pack daemon
- **THEN** the connection is refused by the socket's permissions
