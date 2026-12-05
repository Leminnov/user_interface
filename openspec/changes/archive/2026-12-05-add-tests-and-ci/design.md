# Design

## Context

- The daemons are extension-less scripts (`files/bluebanquise-slurm-api`, ...). At import time
  they add a hardcoded `/usr/lib/bluebanquise/<pack>/lib` to `sys.path` and import `common` and
  `webui_auth`. Settings and hosts are loaded only in `main()`, so importing a daemon has no side
  effect beyond creating the Flask app.
- Each pack has its own `common.py`, and the four are not identical. `nodeset_size` and
  `nodeset_field` are written twice (operation and slurm) without a `DUPLICATED FILE` header.
- Runtime dependencies: Flask, Werkzeug, waitress, PyYAML, ClusterShell and requests (all in
  `bluebanquise-venv`). The Slurm node wrapper runs on the system `/usr/bin/python3 -I`, which
  is 3.9 on RHEL 9.
- Upstream `bluebanquise/bluebanquise` already runs flake8, ansible-lint and the duplicated files
  check in `.github/workflows/static_analysis.yml`, with `.ansible-lint` and `.yamllint` at its
  root.

## Goals / Non-Goals

**Goals:**
- One workflow, with failures that point at the cause, mirroring upstream checks.
- Tests for the behaviors in `specs/pack-input-validation`, one test file per module tested.

**Non-Goals:**
- Molecule or any test that deploys a role or runs systemd units.
- Browser or JavaScript tests of the WebUI.
- Coverage thresholds. Coverage is reported, not enforced.
- `check_openapi.py`, which is not in this repository.

## Decisions

- **Load each pack in isolation.** A `conftest.py` fixture loads a pack by path with
  `importlib.machinery.SourceFileLoader`, after putting that pack's `files/lib` first on
  `sys.path` and removing `common` and `webui_auth` from `sys.modules`. This is needed because
  every pack has a module named `common`. The alternative, renaming or packaging the modules,
  would change runtime code and the install layout only for tests.
- **Test through Flask's test client** for authentication, levels, 415 and 404. Each test
  monkeypatches `webui_auth.USERS_FILE` and `USERS_FOLDER` to a `tmp_path`, and the pack's
  `settings` and `common.read_state` to fixtures. This tests the real `before_request` chain, not
  a copy of it.
- **Test `webui_auth.py` once.** The duplicated files check guarantees the four copies are
  identical, so testing the slurm copy covers all of them.
- **Slurm node wrapper:** run it as a subprocess with `/usr/bin/env python3 -I`, with a `PATH`
  holding fake `sinfo`, `squeue` and `scontrol` scripts. Each fake script appends its argv to a
  log file. This checks the real exit codes and that no `scontrol` call happens on refusal.
- **CI layout:** one workflow, `ci.yml`, with three jobs so failures are separate: `lint`
  (flake8, yamllint, ansible-lint after `ansible-galaxy collection install community.general`),
  `duplicated-files`, and `unit-tests` (matrix: Python 3.9 and 3.13). Actions are pinned to
  commit SHAs with a version comment (`actions/checkout` v7.0.1, `actions/setup-python` v7.1.0,
  the latest releases at implementation time), as zizmor requires. Upstream still uses
  `@v1`/`@v2`, whose Node runtimes GitHub has deprecated. Jobs run on `ubuntu-24.04`, because
  `actions/python-versions` has no Python 3.9 build for Ubuntu 26.04. The workflow token is
  read-only (`permissions: contents: read`), and checkout does not keep credentials.
- **Copy the upstream lint config files as is**, so a finding means the same thing in both
  repositories.

## Risks / Trade-offs

- [Tests depend on internal names (`settings`, `common.read_state`)] → This is acceptable for
  white-box tests of security code. A rename shows up as a clear test failure, not a silent
  pass.
- [ansible-lint versions add rules over time] → Pin `ansible-lint` to a major version in
  `tests/requirements-lint.txt`, and bump it on purpose.
- [Python 3.9 is past end of life on GitHub runners] → `setup-python` still provides it. Drop it
  when RHEL 9 is no longer supported.

## Open Questions

- Which Python version does `bluebanquise-venv` ship? If it is newer than 3.13, add it to the
  matrix. This only changes a matrix line.
