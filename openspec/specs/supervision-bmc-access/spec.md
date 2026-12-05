# supervision-bmc-access Specification

## Purpose

Keeps BMC credentials used by the supervision `check_bmc` probe out of places other local users
can read, and lets admins verify BMC TLS certificates when they have a CA for them.

## Requirements

### Requirement: IPMI password never appears on a command line
`check_bmc` SHALL pass the IPMI password to `ipmitool` through the `IPMI_PASSWORD` environment
variable with `-E`. It SHALL never pass it as a command-line argument. Logged or reported
commands SHALL mask the password.

#### Scenario: Probe running
- **WHEN** `check_bmc` queries a BMC over IPMI
- **THEN** no process argument list on the host contains the BMC password

#### Scenario: Probe output on failure
- **WHEN** `ipmitool` fails and `check_bmc` reports the error
- **THEN** the output contains no password

### Requirement: Redfish TLS verification is opt-in with a CA bundle
When `bluebanquise_supervision_bmc_ca_bundle` is set, `check_bmc` SHALL verify Redfish server
certificates against that bundle. When it is unset, `check_bmc` SHALL connect without
verification, as `bluebanquise_power` does.

#### Scenario: CA bundle set, certificate signed by it
- **WHEN** the bundle signs the BMC certificate
- **THEN** the Redfish checks run normally

#### Scenario: CA bundle set, untrusted certificate
- **WHEN** the BMC presents a certificate the bundle does not sign
- **THEN** `check_bmc` exits 2 with `CRITICAL` and a certificate verification message, and sends no credentials

#### Scenario: No CA bundle
- **WHEN** the variable is unset
- **THEN** the behavior is unchanged
