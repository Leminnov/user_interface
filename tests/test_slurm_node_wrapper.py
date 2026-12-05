"""
bluebanquise-slurm-node: the root-owned wrapper, run as the SlurmUser through sudo
(specs/pack-input-validation). It is the security boundary: it checks every argument whatever
its caller sent.

The wrapper runs as a real subprocess, with fake sinfo, squeue and scontrol first on PATH. Each
fake command appends its argument list (JSON) to a log file, so a test sees exactly which Slurm
commands ran.
"""

import json
import os
import stat
import subprocess
import sys

import pytest

from conftest import role_path

WRAPPER = role_path('bluebanquise_slurm', 'files', 'bluebanquise-slurm-node')

FAKE_COMMAND = '''#!{python}
import json, os, sys
with open(os.environ['FAKE_SLURM_LOG'], 'a') as f:
    f.write(json.dumps([os.path.basename(sys.argv[0])] + sys.argv[1:]) + '\\n')
name = os.path.basename(sys.argv[0])
if name == 'sinfo' and '--format=%N' in sys.argv:
    print('c001\\nc002\\nc002')
elif name == 'sinfo':
    print('c001|idle|0/4/0/4|Unknown|all*|none')
    print('c002|drained|0/0/4/4|2026-12-05T10:00:00|all*|disk | smart')
    print('c002|drained|0/0/4/4|2026-12-05T10:00:00|gpu|disk | smart')
elif name == 'squeue':
    print('RUNNING\\nPENDING\\nPENDING')
'''


@pytest.fixture
def slurm(tmp_path):
    """Returns run(*args) -> (exit code, stdout, stderr, list of Slurm commands run)."""
    bin_folder = tmp_path / 'bin'
    bin_folder.mkdir()
    for name in ('sinfo', 'squeue', 'scontrol'):
        path = bin_folder / name
        path.write_text(FAKE_COMMAND.format(python=sys.executable))
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / 'slurm.log'

    def run(*args):
        log.write_text('')
        environment = {'PATH': str(bin_folder) + os.pathsep + os.environ['PATH'], 'FAKE_SLURM_LOG': str(log)}
        result = subprocess.run([sys.executable, '-I', WRAPPER] + list(args), env=environment,
                                capture_output=True, text=True, timeout=30)
        commands = [json.loads(line) for line in log.read_text().splitlines()]
        return result.returncode, result.stdout, result.stderr, commands

    return run


def scontrol_calls(commands):
    return [command for command in commands if command[0] == 'scontrol']


@pytest.mark.parametrize('args', [[], ['delete', 'c001'], ['status', 'extra'], ['drain', 'c001'], ['resume']])
def test_bad_command_line_exits_2(slurm, args):
    code, _, stderr, commands = slurm(*args)
    assert code == 2
    assert 'usage' in stderr
    assert commands == []


def test_unknown_node_runs_no_scontrol(slurm):
    code, _, stderr, commands = slurm('drain', 'c999', 'maintenance')
    assert code == 1
    assert 'not a Slurm node' in stderr
    assert scontrol_calls(commands) == []
    code, _, _, commands = slurm('resume', 'c999')
    assert code == 1
    assert scontrol_calls(commands) == []


@pytest.mark.parametrize('reason', ['--x', '-', 'one\ntwo', 'tab\there', 'sep\u2028arator', '', ' ', 'x' * 201])
def test_bad_reason_runs_no_slurm_command(slurm, reason):
    code, _, _, commands = slurm('drain', 'c001', reason)
    assert code == 1
    assert commands == []


def test_drain_is_one_argument_list(slurm):
    reason = '[op] disk "sda"; rm -rf / $(id)'
    code, stdout, _, commands = slurm('drain', 'c001', reason)
    assert code == 0
    assert 'c001 drained' in stdout
    assert scontrol_calls(commands) == [
        ['scontrol', 'update', 'NodeName=c001', 'State=DRAIN', 'Reason="' + reason + '"'],
    ]


def test_reason_of_200_characters_is_accepted(slurm):
    code, _, _, commands = slurm('drain', 'c001', 'x' * 200)
    assert code == 0
    assert len(scontrol_calls(commands)) == 1


def test_resume(slurm):
    code, _, _, commands = slurm('resume', 'c002')
    assert code == 0
    assert scontrol_calls(commands) == [['scontrol', 'update', 'NodeName=c002', 'State=RESUME']]


def test_status(slurm):
    code, stdout, _, commands = slurm('status')
    assert code == 0
    assert scontrol_calls(commands) == []
    data = json.loads(stdout)
    # A node listed once per partition is kept once, with all its partitions
    assert data['nodes']['c002']['partitions'] == ['all', 'gpu']
    # The reason is the last field and may hold "|"
    assert data['nodes']['c002']['reason'] == 'disk | smart'
    assert data['nodes']['c001']['reason'] == ''
    assert data['nodes']['c001']['reason_time'] == ''
    assert data['cpus'] == {'allocated': 0, 'idle': 4, 'other': 4, 'total': 8}
    assert data['jobs'] == {'running': 1, 'pending': 2}
