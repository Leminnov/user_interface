# Proposal

## Why

`collections/management/README.md` says the duplicated WebUI files are kept identical by a CI check
(`resources/workflow/check_duplicated_files.py`). It also says federator tests use a fake pack
(`resources/workflow/webui_fake_pack.py`). Neither file exists in this repository. They stayed in
`bluebanquise/bluebanquise` when the collection was copied here. So nothing enforces the "every
copy identical" rule, and the documented commands fail. The copies are identical today: the
upstream check, run against this tree, reports 24 files and no problem. Nothing keeps them that way.

## What Changes

- Add `resources/workflow/check_duplicated_files.py`, taken from upstream commit `0422ebac`. It
  checks every file carrying a `DUPLICATED FILE:` header against the copies it lists, and checks
  that every `bulma.min.css` is identical.
- Add `resources/workflow/webui_fake_pack.py`, taken from upstream commit `72829720`. It is a
  test-only pack that answers the federator summary contract (version 1) from a JSON file.
- Make the commands in `collections/management/README.md` work as written from the repository
  root. The README text itself only changes if a path differs.
- This change does not wire the check into CI. `add-tests-and-ci` does that.

## Capabilities

### New Capabilities
- `duplicated-files-check`: detects drift between the copies of a duplicated WebUI file and
  between the vendored `bulma.min.css` files.
- `federator-fake-pack`: a fake WebUI pack that answers the federator summary contract from a
  JSON file, so a federator test can show an unreachable, stale or incompatible pack.

### Modified Capabilities
<!-- None: no spec exists yet in openspec/specs/. -->

## Impact

- New `resources/workflow/` directory with two standalone Python 3 scripts (standard library
  only). They are never installed by a role.
- No change to the roles, the daemons or the WebUI.
- `add-tests-and-ci` depends on this change for its "Check duplicated WebUI files" step.
