# Proposal

## Why

This repository has no automated checks: no unit tests, no linters, no CI workflow. The packs
depend on a few small, security-critical functions: the WebUI login and route levels, the nodeset
and reason validation in front of `scontrol` and BMC power actions, the job id check used to
build file paths, and the drift comparison. A regression in any of these is silent until a
cluster is affected. All of them are plain Python and can be tested without Slurm, a BMC or
root.

A baseline run (2026-12-05) shows the gap is small: `flake8 --ignore E501,E226,W503` is clean.
`ansible-lint` reports 18 findings, all of them either rules the upstream `.ansible-lint` skips
(`name[casing]`, `galaxy[no-changelog]`, `galaxy[no-runtime]`) or a missing `community.general`
collection in the lint environment (`syntax-check[unknown-module]` on `apache2_module`).

## What Changes

- Add a GitHub Actions workflow that runs on every pull request and on push to `main`:
  - flake8, yamllint and ansible-lint, with the same flags and config as
    `bluebanquise/bluebanquise`;
  - `resources/workflow/check_duplicated_files.py`, from `add-duplicated-files-check`;
  - the unit tests.
- Add the upstream `.ansible-lint` and `.yamllint` at the repository root.
- Add a pytest suite under `tests/` for the security-critical functions of every pack. The suite
  runs offline, without root and without any cluster service.
- Add a short "Development" section to `collections/management/README.md` listing the local
  commands.

## Capabilities

### New Capabilities
- `ci-quality-gates`: what every change must pass before merging (lint, duplicated files, unit
  tests) and where these checks run.
- `pack-input-validation`: the validation rules the packs enforce on user input (nodesets, Slurm
  reasons, job ids, route levels). They are written down now so the tests have a contract to
  check.

### Modified Capabilities
<!-- None: no spec exists yet in openspec/specs/. -->

## Impact

- New files: `.github/workflows/ci.yml`, `.ansible-lint`, `.yamllint`, `tests/` (with its
  `requirements.txt` and `conftest.py`), `pytest.ini`.
- No change to runtime code is planned. If a test finds a bug, the fix goes in this change, with
  the test that shows it.
- Depends on `add-duplicated-files-check` (the CI step runs its script).
