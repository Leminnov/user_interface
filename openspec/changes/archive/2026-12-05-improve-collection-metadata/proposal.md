# Proposal

## Why

The repository and the `bluebanquise.management` collection are hard to adopt and install
reproducibly:

- The repository README is one line ("BlueBanquise user and machine interfaces"). It does not
  explain what is here, how it relates to `bluebanquise/bluebanquise`, how to install it, or how
  to contribute.
- `galaxy.yml` depends on `community.general: "*"`. Any future major release, which may remove
  or change `apache2_module`, is accepted. Version 14.1.0 was published on 2026-11-30.
- The collection has no `meta/runtime.yml` (`requires_ansible`) and no changelog. ansible-lint
  reports `galaxy[no-runtime]` and `galaxy[no-changelog]`; upstream only skips these rules.
- `galaxy.yml` lists one author twice.

## What Changes

- Rewrite the repository `README.md`: purpose, layout, relation to `bluebanquise/bluebanquise`,
  install, the packs (linking the collection README), development commands, license.
- Bound the `community.general` dependency to a tested major range (upper bound `<15.0.0`), with
  a lower bound chosen by testing.
- Add `collections/management/meta/runtime.yml` with `requires_ansible` set to the oldest
  ansible-core version shipped by the supported distributions.
- Add `collections/management/CHANGELOG.md`, starting at the current `0.1.0`, with an entry for
  each change of this branch.
- Remove the duplicate author line in `galaxy.yml`.

## Capabilities

### New Capabilities
- `collection-packaging`: what the collection declares so it installs reproducibly: dependency
  bounds, supported Ansible versions, changelog, and build contents.

### Modified Capabilities
<!-- None: no spec exists yet in openspec/specs/. -->

## Impact

- `README.md` (repository root), `collections/management/galaxy.yml`,
  `collections/management/meta/runtime.yml` (new), `collections/management/CHANGELOG.md` (new).
- Installs with a `community.general` outside the new range will be refused by
  `ansible-galaxy`. Today that range covers every published release from the lower bound up.
- No role, daemon or WebUI change.
