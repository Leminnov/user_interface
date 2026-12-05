# ci-quality-gates Specification

## Purpose

Defines the checks every change to the management collection must pass, and makes them run both
in CI and on a developer machine with the same result.

## Requirements

### Requirement: CI runs on every pull request and on main
A CI workflow SHALL run on every pull request and every push to `main`. It SHALL fail when any
check described in this spec fails.

#### Scenario: Pull request with a failing check
- **WHEN** a pull request introduces a flake8 finding
- **THEN** the workflow fails and names the failing step

#### Scenario: Clean change
- **WHEN** every check passes
- **THEN** the workflow succeeds

### Requirement: Static analysis matches upstream BlueBanquise
CI SHALL run flake8 (ignoring E501, E226 and W503) on the collection and `resources/workflow`,
yamllint, and ansible-lint on `collections/`. yamllint and ansible-lint SHALL use the same
configuration as `bluebanquise/bluebanquise`. The collection's dependencies SHALL be installed
first, so modules resolve.

#### Scenario: Module from a dependency
- **WHEN** ansible-lint checks a task using `community.general.apache2_module`
- **THEN** no `syntax-check[unknown-module]` finding is reported

#### Scenario: BlueBanquise task naming
- **WHEN** a task is named `template <|> Render configuration files`
- **THEN** ansible-lint reports no `name[casing]` finding

### Requirement: Duplicated files are checked in CI
CI SHALL run `resources/workflow/check_duplicated_files.py` from the repository root and fail when
it exits non-zero.

#### Scenario: Copies drift
- **WHEN** one copy of `webui_auth.py` changes alone
- **THEN** the CI step fails

### Requirement: Unit tests run offline on supported Python versions
CI SHALL run the unit tests on Python 3.9 and 3.13. The tests SHALL need no root, no network
access, no Slurm, no BMC and no installed role.

#### Scenario: Plain runner
- **WHEN** the tests run on a CI runner with only the packages from `tests/requirements.txt`
- **THEN** they pass without contacting any host or service

### Requirement: Same checks run locally
The repository SHALL document commands that run each CI check locally from the repository root,
with the same configuration as CI.

#### Scenario: Developer runs the tests
- **WHEN** a developer installs `tests/requirements.txt` and runs `python3 -m pytest`
- **THEN** the same tests run as in CI
