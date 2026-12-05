# Design

## Context

Both scripts already exist and are committed in `bluebanquise/bluebanquise` under
`resources/workflow/`: `check_duplicated_files.py` (commit `0422ebac`) and `webui_fake_pack.py`
(commit `72829720`). Running the upstream check from this repository's root passes today
(24 files, exit 0). Upstream also has an uncommitted, work-in-progress `check_openapi.py` that
needs `files/openapi.yaml` in every pack. This repository has no `openapi.yaml` files.

## Goals / Non-Goals

**Goals:**
- Make the README commands work in this repository with the same behavior as upstream.
- Keep the scripts in sync with upstream, so a later merge of this repository back into
  `bluebanquise/bluebanquise` (or the other way round) has no conflict.

**Non-Goals:**
- `check_openapi.py` and the `openapi.yaml` contracts. They are unfinished upstream.
- Running the check in CI (`add-tests-and-ci`).
- Changing the duplicated-files policy. Option 3 of the review (a shared role) was declined.

## Decisions

- **Copy the committed upstream versions unchanged**, not the upstream working tree. Being
  byte-identical keeps the two repositories easy to diff. The alternative, rewriting the scripts
  for this repository, would make them drift for no gain.
- **Keep the path `resources/workflow/`**, as upstream does and as the README already documents.
  No README rewrite is needed.
- **Standard library only.** The check runs before any dependency is installed, both locally and
  as the first CI step.

## Risks / Trade-offs

- [The upstream scripts change later] → Each script's header names its upstream origin. The
  task list includes a diff against upstream before committing.
- [The fake pack accepts any user] → It binds to 127.0.0.1, its header says "never install it on
  a real cluster", and no role installs it.
