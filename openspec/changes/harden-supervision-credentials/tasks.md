# Tasks

## 1. SSH host key checking

- [ ] 1.1 Add `bluebanquise_supervision_ssh_host_key_checking: "off"` and an unset `bluebanquise_supervision_ssh_known_hosts_file` to `defaults/main.yml`, plus an `assert` task (valid value; file set in `strict` mode). Render both into `bluebanquise-supervision.yml.j2`. Verify with `ansible-playbook --check` on a test inventory: `yes` and `strict` without a file both fail with clear messages.
- [ ] 1.2 Make `ssh_command()` in `files/bluebanquise-supervision-probe` build the options for each mode. Add the changed-key message to the `ssh` probe result. Verify with unit tests in `tests/test_supervision_ssh.py`: options for each mode, and the message from sample ssh stderr.
- [ ] 1.3 Add `forget-host-key <nodeset>` to `files/bluebanquise-supervision`: refuse outside `accept-new`, run `ssh-keygen -R` as the supervision user, and write a `Note` event per host. Verify with unit tests (a fake `ssh-keygen` and `runuser` on `PATH`) and by hand on a test host: forget, then the next probe passes.
- [ ] 1.4 Update the supervision README (Security, Variables, Command line tool) with the three modes, the reinstall procedure and `forget-host-key`. Verify the documented commands match `bluebanquise-supervision --help`.

## 2. BMC credentials

- [ ] 2.1 Switch `ipmitool()` in `files/probes/check_bmc` to `-E` with `IPMI_PASSWORD` in a copied environment. Verify with a unit test that the argv has no password and the environment has it, and by hand with `ps -ef | grep ipmitool` during a probe on a test BMC.
- [ ] 2.2 Add an unset `bluebanquise_supervision_bmc_ca_bundle`, render it into settings, and use it in `redfish_get()` as `verify=`. Keep `disable_warnings()` only when it is unset. Verify with unit tests (requests mocked: verify value per setting; SSLError gives `CRITICAL` and exit 2).
- [ ] 2.3 Document both in the README Security and Variables sections. Verify the README variable table lists both new variables with their defaults.

## 3. Sudo rules

- [ ] 3.1 Accept string or `{command, runas}` entries in `templates/sudoers.j2`, with an `assert` for full paths and valid `runas`. Verify by rendering both entry types with `ansible-playbook --check --diff`, then passing the output through `visudo -cf`.
- [ ] 3.2 Add the warning task for `/usr/bin/scontrol`, shells and root commands outside `/usr/lib/bluebanquise/`. Verify the warning appears for a `/usr/bin/scontrol` entry and not for the wrapper mapping.
- [ ] 3.3 Replace the `scontrol` examples in `defaults/main.yml` and the README with the wrapper: `on_fail: 'sudo -n -u slurm /usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node drain "$SUPERVISION_HOST" "supervision: $SUPERVISION_PROBES"'` and the matching `runas: slurm` entry. State that the Slurm pack must be on the same host. Verify on a test cluster (or with a fake wrapper) that a failing probe drains the node with that reason.

## 4. Integration

- [ ] 4.1 Run the full CI checks locally (lint, duplicated files, pytest). Verify all pass.
