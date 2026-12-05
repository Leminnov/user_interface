# BlueBanquise user interface

BlueBanquise user and machine interfaces: the WebUI packs, REST APIs and command line tools used
to run a cluster once [BlueBanquise](https://github.com/bluebanquise/bluebanquise) has deployed
it.

This repository holds the `bluebanquise.management` Ansible collection. The same collection lives
in `collections/management` of
[bluebanquise/bluebanquise](https://github.com/bluebanquise/bluebanquise), where the
`bluebanquise.infrastructure` collection deploys the cluster itself (provisioning, networks,
base services). Work on the WebUI is studied and prepared here.

## Packs

Each role of the collection is a **pack**: a few daemons with a JSON REST API and a small WebUI
focused on one need, all served by Apache under `/webui/<pack>/`, with one login for all of them.

| Pack | What it does |
|------|--------------|
| [federator](collections/management/roles/bluebanquise_federator) | Cluster overview, the entry point of the WebUI (`/webui/`) |
| [operation](collections/management/roles/bluebanquise_operation) | Power and next boot device of hosts through their BMC, console logs |
| [slurm](collections/management/roles/bluebanquise_slurm) | State of the Slurm nodes, drain and resume |
| [supervision](collections/management/roles/bluebanquise_supervision) | Health probes, drift check, events, maintenance, Prometheus exporter |

The [collection README](collections/management/README.md) describes how the packs fit together and
how the WebUI login is protected ([WebUI security](collections/management/README.md#webui-security)).
Each pack README describes its variables, files, API and security model.

## Layout

| Path | Content |
|------|---------|
| `collections/management/` | The `bluebanquise.management` collection: roles, `galaxy.yml`, `meta/runtime.yml`, [changelog](collections/management/CHANGELOG.md) |
| `resources/workflow/` | Development tools: the duplicated WebUI files check, the OpenAPI contract check, a fake pack to test the federator, the local demo |
| `tests/` | Unit tests of the pack daemons (pytest), with no root, network, Slurm or BMC needed |
| `.github/workflows/ci.yml` | CI: lint, duplicated files check, unit tests |
| `openspec/` | Planned and archived changes ([OpenSpec](https://github.com/Fission-AI/OpenSpec)) |

## Install

Build the collection and install it on the management host, with `community.general`:

```
ansible-galaxy collection build collections/management
ansible-galaxy collection install bluebanquise-management-*.tar.gz
```

The collection needs ansible-core 2.15 or later, and `community.general` 9.x to 14.x. With the
ansible-core 2.14 of RHEL 9, install `community.general` 9.x first, as later versions need a newer
ansible-core (the collection then warns that it does not support 2.14, and works):

```
ansible-galaxy collection install 'community.general:>=9.0.0,<10.0.0'
```

Apply the `bluebanquise.infrastructure.http_server` role on the host first, then the packs, as
described in each pack README.

## Try it locally

Run the WebUI packs on your machine, with demo data, and open http://127.0.0.1:8180/ (users
`admin`, `op` and `view`, password `<user>-pw`):

```
pip install -r tests/requirements.txt
python3 resources/workflow/webui_demo.py
```

See [Local demo](collections/management/README.md#local-demo).

## Development

Run the CI checks locally from the repository root, in a Python virtual environment: see
[Development](collections/management/README.md#development) in the collection README. In short:

```
pip install -r tests/requirements.txt
python3 -m pytest
python3 resources/workflow/check_duplicated_files.py
```

Some WebUI files are copied on purpose in every pack (see
[Duplicated files](collections/management/README.md#duplicated-files)): change every copy.

## License

MIT, see [LICENSE](LICENSE).
