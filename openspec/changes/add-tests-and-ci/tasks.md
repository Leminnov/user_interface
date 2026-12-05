# Tasks

## 1. Lint configuration

- [ ] 1.1 Copy `.ansible-lint` and `.yamllint` from `bluebanquise/bluebanquise` to the repository root. Verify that `ansible-lint collections/` reports no findings after `ansible-galaxy collection install community.general`.
- [ ] 1.2 Run `yamllint -c .yamllint collections/` and fix any finding in the YAML files. Verify it exits 0.
- [ ] 1.3 Add `tests/requirements-lint.txt` (flake8, yamllint, ansible-lint pinned to a major version). Verify `flake8 collections/management resources/workflow --ignore E501,E226,W503` exits 0.

## 2. Test harness

- [ ] 2.1 Add `tests/requirements.txt` (pytest, Flask, Werkzeug, waitress, PyYAML, ClusterShell, requests) and `pytest.ini` (`testpaths = tests`). Verify `python3 -m pytest --collect-only` runs cleanly.
- [ ] 2.2 Add `tests/conftest.py` with a `load_pack(role, script)` fixture that loads a daemon in isolation, a `users_file` fixture writing `users.yml` and `users.d/` to `tmp_path`, and a `client(pack, user, role)` helper adding Basic auth. Verify with a smoke test that loading the slurm and operation daemons in the same session gives each its own `common`.

## 3. Unit tests

- [ ] 3.1 `tests/test_webui_auth.py`: 401 without credentials, for an unknown user and for a wrong password; `users.d` cannot replace a `users.yml` user; invalid role or hash ignored; 415 for a non-JSON POST; 403 for a missing route level and for an insufficient level, each with an AUDIT `refused` line; an AUDIT line with a new line in the message stays one line, cut at 8000 characters. Verify `pytest tests/test_webui_auth.py` passes.
- [ ] 3.2 `tests/test_slurm_api.py`: `nodeset_size` on lists, ranges, multiplied brackets and invalid text; `nodeset_field` refuses `@group`, `c*`, `c[1-100000000]` (without calling NodeSet; check with a monkeypatched NodeSet that raises) and unknown nodes; a drain reason with `\n`, a leading `-` or too long gets 400; a viewer POST gets 403; 409 when a running job holds a node. Verify the file passes.
- [ ] 3.3 `tests/test_slurm_node_wrapper.py`: with fake `sinfo`/`scontrol` on `PATH`, an unknown subcommand exits 2, an unknown node exits 1, a reason `--x` or one with a new line exits 1, and none of these call `scontrol`; a valid drain calls `scontrol update NodeName=c001 State=DRAIN Reason="..."` as one argument list. Verify the file passes.
- [ ] 3.4 `tests/test_operation_api.py`: the same nodeset cases as 3.2 against the operation pack; `GET /api/jobs/<not-a-uuid>` gets 404 without reading any file. Verify the file passes.
- [ ] 3.5 `tests/test_supervision_drift.py`: `drift.compare` reports nothing for equal data, one finding per differing key (cpu, kernel, interfaces), and skips keys missing from `expected`. Verify the file passes.
- [ ] 3.6 If a test exposes a bug, fix it in the runtime code in every copy of the file (and run the duplicated files check), with the test that shows the bug. Verify the full suite passes.

## 4. CI workflow

- [ ] 4.1 Add `.github/workflows/ci.yml` with jobs `lint`, `duplicated-files` and `unit-tests` (Python 3.9 and 3.13), triggered on `pull_request` and `push` to `main`. Verify with `actionlint`, then (after the user approves a push) with a green run on the branch.
- [ ] 4.2 Prove each gate can fail. Locally, or on a throwaway branch pushed only with the user's approval, add a flake8 finding, a drifted duplicated file and a failing assertion. Verify each makes its own job fail, then delete the branch.

## 5. Documentation

- [ ] 5.1 Add a "Development" section to `collections/management/README.md` with the local commands for lint, the duplicated files check and the tests. Verify each command runs as written from the repository root.
