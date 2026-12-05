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

## Version data (task 1.1, 2026-12-05)

`ansible-core` shipped by each supported OS. Sources: the OS package repositories, queried in
containers (`dnf info` from appstream, `apt-cache policy`, `zypper info`):

| OS | Image | ansible-core |
|----|-------|--------------|
| RHEL 9 | `rockylinux/rockylinux:9` | 2.14.18 |
| RHEL 10 | `almalinux:10` | 2.16.19 |
| Ubuntu 24.04 | `ubuntu:24.04` | 2.16.3 |
| openSUSE Leap 16 | `opensuse/leap:16.0` | 2.18.3 |
| Debian 13 | `debian:trixie` | 2.19.11 |
| Ubuntu 26.04 | `ubuntu:26.04` | 2.20.1 |

BlueBanquise's bootstrap (`bootstrap/requirements.txt` upstream) installs an unpinned
`ansible-core` with pip, so newer versions are common too.

`requires_ansible` of the latest release of each `community.general` major. Source: the Galaxy
API (`/api/v3/plugin/ansible/content/published/collections/index/community/general/versions/<v>/`):

| community.general | requires_ansible |
|-------------------|------------------|
| 8.6.11, 9.5.13 | >=2.13.0 |
| 10.7.9 | >=2.15.0 |
| 11.4.10 | >=2.16.0 |
| 12.6.8 | >=2.17.0 |
| 13.5.2 | >=2.18.0 |
| 14.1.0 | >=2.19.0 |

Result: `community.general: ">=9.0.0,<15.0.0"` and `requires_ansible: ">=2.15.0"`. 9.x is the
newest major that supports ansible-core 2.14 (RHEL 9). `requires_ansible` was meant to be
`>=2.14.0`, but ansible-lint (`meta-runtime[unsupported-version]`) only accepts versions still
supported upstream, and an inline `noqa` does not silence this rule. The user chose `>=2.15.0` so
the lint config stays identical to upstream. The roles still pass `--syntax-check` on
ansible-core 2.14.18; it only prints "Collection bluebanquise.management does not support Ansible
version". `ansible-galaxy` does not choose a dependency version by `requires_ansible`, so on
ansible-core 2.14 to 2.18, install a `community.general` that supports it explicitly. The README
says how.

Checked: built with ansible-core 2.14.18 and 2.22.1. Both archives have no bytecode (even with a
`__pycache__` planted in a role), and include `CHANGELOG.md` and `meta/runtime.yml`, but no
`tests/`, `.github/` or `openspec/`. Installed with `community.general` 9.5.13 (2.14) and 14.1.0
(2.22, resolved from the range). ansible-lint passes with both, and with `galaxy[no-runtime]`
and `galaxy[no-changelog]` enabled. ansible-core 2.13.13 warns that the collection does not
support it.

## Risks / Trade-offs

- [A too-tight lower bound breaks installs on older distributions] → It is tested against the
  oldest supported ansible-core before it is set.
- [The upper bound needs raising for each new major] → That is intended. A bump is a one-line
  change, verified by CI.

## Open Questions

- Should `repository` and `issues` in `galaxy.yml` stay on `bluebanquise/bluebanquise`, where the
  collection is published, or point to `bluebanquise/user_interface`? This changes only two URL
  lines. Keep upstream until maintainers decide.
