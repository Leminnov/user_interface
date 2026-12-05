# collection-packaging Specification

## Purpose

Makes the `bluebanquise.management` collection install the same way everywhere, by declaring the
Ansible and dependency versions it supports and shipping a changelog with every build.

## Requirements

### Requirement: Dependencies have tested version bounds
`galaxy.yml` SHALL declare every collection dependency with a lower and an upper version bound.
The upper bound SHALL exclude the next untested major release. `"*"` SHALL NOT be used.

#### Scenario: Install with the default resolver
- **WHEN** `ansible-galaxy collection install` installs the built collection on a clean system
- **THEN** it installs a `community.general` within the declared range

#### Scenario: Future major release
- **WHEN** `community.general` 15.0.0 is published
- **THEN** it is not installed for this collection until the bound is raised

### Requirement: Supported Ansible versions are declared
The collection SHALL ship `meta/runtime.yml` with `requires_ansible` set to the oldest
ansible-core version it is tested with.

#### Scenario: Too-old ansible-core
- **WHEN** the collection is installed on an ansible-core older than `requires_ansible`
- **THEN** `ansible-galaxy` warns that the version is not supported

### Requirement: Builds include a changelog
The collection SHALL ship a changelog file at its root. It SHALL have an entry for the
`galaxy.yml` version being built.

#### Scenario: Building a release
- **WHEN** `ansible-galaxy collection build collections/management` runs
- **THEN** the archive contains the changelog, with an entry for the version in `galaxy.yml`

### Requirement: Builds contain only collection content
The built archive SHALL contain the roles, README, changelog, `meta/` and `galaxy.yml` metadata,
and no test, CI or planning files.

#### Scenario: Inspecting the archive
- **WHEN** an admin lists the built `bluebanquise-management-<version>.tar.gz`
- **THEN** it holds no `tests/`, `.github/`, `openspec/` or `__pycache__` entries
