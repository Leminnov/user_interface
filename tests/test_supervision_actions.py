"""The documented drain action of bluebanquise-supervision (specs/supervision-sudo-rules): the
on_fail command of the README, run by the probe daemon, through sudo as the SlurmUser, into the
Slurm node wrapper of the bluebanquise_slurm role.

A fake sudo on PATH checks it is asked for "-n -u slurm <wrapper>" and runs the real wrapper of
the repository, which finds fake sinfo and scontrol on PATH."""

import json
import os
import re
import stat
import sys

import pytest
import yaml

from conftest import load_pack, role_path

README = role_path('bluebanquise_supervision', 'README.md')
WRAPPER_INSTALLED = '/usr/lib/bluebanquise/bluebanquise-slurm/bluebanquise-slurm-node'
WRAPPER = role_path('bluebanquise_slurm', 'files', 'bluebanquise-slurm-node')

FAKE_SUDO = '''#!/bin/sh
# Only what the sudoers rule allows: -n -u slurm <wrapper> ...
[ "$1" = "-n" ] && [ "$2" = "-u" ] && [ "$3" = "slurm" ] && [ "$4" = "{installed}" ] || {{ echo "sudo: not allowed: $*" >&2; exit 1; }}
shift 4
exec {python} -I {wrapper} "$@"
'''

FAKE_SLURM = '''#!{python}
import json, os, sys
with open(os.environ['FAKE_SLURM_LOG'], 'a') as f:
    f.write(json.dumps([os.path.basename(sys.argv[0])] + sys.argv[1:]) + '\\n')
if os.path.basename(sys.argv[0]) == 'sinfo':
    print('c001\\nc002')
'''


def documented_action():
    match = re.search(r"on_fail: '(sudo -n -u slurm [^']*)'", open(README).read())
    assert match, 'the README documents the drain action'
    return match.group(1)


@pytest.fixture
def fake_tools(tmp_path, monkeypatch):
    bin_folder = tmp_path / 'bin'
    bin_folder.mkdir()
    files = {
        'sudo': FAKE_SUDO.format(installed=WRAPPER_INSTALLED, python=sys.executable, wrapper=WRAPPER),
        'sinfo': FAKE_SLURM.format(python=sys.executable),
        'scontrol': FAKE_SLURM.format(python=sys.executable),
    }
    for name, content in files.items():
        path = bin_folder / name
        path.write_text(content)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / 'slurm.log'
    log.write_text('')
    monkeypatch.setenv('PATH', str(bin_folder) + os.pathsep + os.environ['PATH'])
    monkeypatch.setenv('FAKE_SLURM_LOG', str(log))
    return lambda: [json.loads(line) for line in log.read_text().splitlines()]


@pytest.fixture
def probe(tmp_path):
    module = load_pack('bluebanquise_supervision', 'bluebanquise-supervision-probe')
    settings = {'hosts_data_path': str(tmp_path / 'hosts'), 'action_timeout': 60}
    return module, settings


def action_events(settings, hostname):
    path = os.path.join(settings['hosts_data_path'], hostname, 'events.yml')
    return [event for event in yaml.safe_load(open(path)) if event['kind'] == 'Action']


def test_documented_action_drains_the_node(probe, fake_tools):
    module, settings = probe
    module.run_action(settings, 'c001', 'on_fail', documented_action(), ['ssh', 'check_bmc'])
    scontrol = [command for command in fake_tools() if command[0] == 'scontrol']
    assert scontrol == [['scontrol', 'update', 'NodeName=c001', 'State=DRAIN', 'Reason="supervision: ssh,check_bmc"']]
    events = action_events(settings, 'c001')
    assert events[-1]['message'] == 'on_fail exited with code 0: c001 drained'


def test_probe_names_can_not_inject(probe, fake_tools, tmp_path):
    module, settings = probe
    marker = tmp_path / 'pwned'
    hostile = 'x"; touch {}; echo "'.format(marker)
    module.run_action(settings, 'c001', 'on_fail', documented_action(), [hostile])
    assert not marker.exists()
    scontrol = [command for command in fake_tools() if command[0] == 'scontrol']
    assert scontrol[0][4] == 'Reason="supervision: {}"'.format(hostile)


def test_unknown_host_is_not_drained(probe, fake_tools):
    module, settings = probe
    module.run_action(settings, 'login9', 'on_fail', documented_action(), ['ssh'])
    assert [command for command in fake_tools() if command[0] == 'scontrol'] == []
    assert 'exited with code 1' in action_events(settings, 'login9')[-1]['message']
