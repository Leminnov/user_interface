# OIDC lab

A local lab of the WebUI's `oidc` mode (see "Login with an identity provider" in the
[federator README](../../../collections/management/roles/bluebanquise_federator/README.md)), in one
podman pod:

```
browser --> Apache + mod_auth_openidc (localhost:8280) --Unix sockets--> the four packs (demo data)
                |
                +--> Dex (localhost:5556/dex) --LDAP--> glauth (users and groups of glauth.cfg)
```

- **glauth**: an LDAP server whose users and groups are in `glauth.cfg`.
- **Dex**: the identity provider, with its LDAP connector: the bridge documented for sites with
  only LDAP or FreeIPA (`dex.yaml`).
- **WebUI**: Debian's Apache and `mod_auth_openidc`, with the Apache files rendered from the role
  templates by `render.yml` (after the roles' own checks of the login settings); the packs run
  their real code with the demo data (`webui_demo.py --sockets ... --auth oidc`), as an
  unprivileged user, on sockets in a setgid folder of the `bluebanquise-webui-proxy` group, as the
  roles set them up.

Lab only: the passwords, the client secret and the crypto passphrase are public, and it runs over
plain HTTP (`bluebanquise_webui_oidc_allow_http`).

## Use

Needs podman and `ansible-playbook`. From anywhere:

```
resources/workflow/oidc_lab/lab.sh up      # render, build, start (about a minute the first time)
resources/workflow/oidc_lab/lab.sh logs
resources/workflow/oidc_lab/lab.sh down
```

Open http://localhost:8280/webui/ and log in through Dex. Users (password `<user>-pw`):

| User | LDAP groups | Access (bindings of the demo) |
|------|-------------|-------------------------------|
| `alice` | `hpc-ops` | operator on every host |
| `gpu` | `gpu-team` | drain and resume the GPU nodes |
| `both` | `gpu-team`, `hpc-ops` | both |
| `audrey` | `auditors` | cluster overview and the Access page |
| `vendor` | `hw-vendor` | power, boot and consoles of `c[001-004]` |
| `plain` | none bound | logged in, no permission |

Settings: `LAB_IDLE=<seconds>` (session idle time, default 3600), `LAB_PEER=<WebUI URL>` (an other
cluster in the cluster list), `LAB_PYTHON` (Python of the local Ansible tasks, default
`/usr/bin/python3`).

The emergency listener is on `127.0.0.1:8443` inside the pod, with the demo's local users
(`admin`, `op`... password `<user>-pw`), as an admin would reach it through `ssh -L`:

```
podman exec bluebanquise-oidc-lab-webui curl -u op:op-pw http://127.0.0.1:8443/webui/cluster/api/me
```

Dex keeps no login session of its own: after Log out, it asks for the password again. It offers
no back-channel logout.
