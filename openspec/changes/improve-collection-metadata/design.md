# Design

## Context

- The collection root is `collections/management/`, so repository-level `tests/`, `.github/` and
  `openspec/` are outside it and not built. `__pycache__` can appear under `roles/*/files` after
  local test runs (upstream's tree has them).
- Supported distributions (from the infrastructure roles' READMEs): RHEL 9/10,
  Ubuntu 24.04/26.04, Debian 13, openSUSE Leap 16. Each ships its own ansible-core version.
- `community.general` is used for one module, `apache2_module`, in all four pack roles.

## Goals / Non-Goals

**Goals:** reproducible installs, honest metadata, a README that lets a newcomer install and
contribute.

**Non-Goals:**
- Changing the collection version or publishing to Galaxy.
- A changelog generator (`antsibull-changelog`). A hand-written `CHANGELOG.md` is enough at this
  size, and upstream does not use fragments.
- Merging or splitting repositories.

## Decisions

- **Choose bounds by testing, not by guessing.** The upper bound is `<15.0.0`, because 14.x is the
  newest major today (14.1.0). The lower bound is the oldest `community.general` major that
  installs and passes `ansible-lint` with the oldest ansible-core in the supported distributions.
  The tasks find both versions. `requires_ansible` uses that same oldest ansible-core.
- **`build_ignore: ['**/__pycache__', '**/*.pyc']`** in `galaxy.yml`, so local test runs never
  leak bytecode into a build.
- **The README links, it does not repeat.** The root README gives orientation and commands. Pack
  details stay in the collection and role READMEs. The development commands are the ones from
  `add-tests-and-ci`. If that change is not merged yet, the README links its section once it
  exists.
- **The CI change keeps upstream's `.ansible-lint` unchanged**, including its skips for
  `galaxy[no-runtime]` and `galaxy[no-changelog]`. This change makes those rules pass anyway.

## Risks / Trade-offs

- [A too-tight lower bound breaks installs on older distributions] → It is tested against the
  oldest supported ansible-core before it is set.
- [The upper bound needs raising for each new major] → That is intended. A bump is a one-line
  change, verified by CI.

## Open Questions

- Should `repository` and `issues` in `galaxy.yml` stay on `bluebanquise/bluebanquise`, where the
  collection is published, or point to `bluebanquise/user_interface`? This changes only two URL
  lines. Keep upstream until maintainers decide.
