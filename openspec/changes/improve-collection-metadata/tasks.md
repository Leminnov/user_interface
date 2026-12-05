# Tasks

## 1. Version bounds

- [x] 1.1 Find the ansible-core version shipped by each supported distribution (RHEL 9/10, Ubuntu 24.04/26.04, Debian 13, Leap 16), and the oldest `community.general` major that supports the oldest of them. Record both, with sources, in `design.md`. Verify the sources are cited.
- [x] 1.2 Set `community.general` to `">=<lower>,<15.0.0"` in `galaxy.yml`. Verify that `ansible-galaxy collection build` and `ansible-galaxy collection install` of the archive succeed in a venv with the oldest ansible-core, and again with the newest.
- [x] 1.3 Add `collections/management/meta/runtime.yml` with `requires_ansible: ">=<oldest>"` (">=2.15.0", the oldest that ansible-lint accepts, see design.md). Verify that `ansible-lint collections/` no longer reports `galaxy[no-runtime]` when the rule is not skipped (`ansible-lint --skip-list ''` or a temporary config).

## 2. Build contents

- [x] 2.1 Add `build_ignore` for `**/__pycache__` and `**/*.pyc`, and remove the duplicate author line in `galaxy.yml`. Verify with `tar tzf` on the built archive after a pytest run: no bytecode, no `tests/`, `.github/` or `openspec/`.
- [x] 2.2 Add `collections/management/CHANGELOG.md`, with a `0.1.0` entry listing the packs and an "Unreleased" entry for the changes of this branch. Verify the archive contains it and `galaxy[no-changelog]` no longer fires.

## 3. Repository README

- [ ] 3.1 Rewrite the root `README.md`: purpose, layout (`collections/management`, `resources/workflow`, `tests`, `openspec`), relation to `bluebanquise/bluebanquise`, install from a built archive, links to the collection and pack READMEs, development commands, license. Verify every command and link in it works from a fresh clone.
