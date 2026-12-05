"""bluebanquise-supervision forget-host-key (specs/supervision-ssh-trust). The command line tool
runs as a subprocess with the real ssh-keygen, on a known_hosts file of tmp_path. Not run as
root, the tool does not switch user."""

import getpass
import os
import shutil
import subprocess
import sys

import pytest
import yaml

from conftest import role_path

CLI = role_path('bluebanquise_supervision', 'files', 'bluebanquise-supervision')
LIB = role_path('bluebanquise_supervision', 'files', 'lib')

pytestmark = pytest.mark.skipif(shutil.which('ssh-keygen') is None, reason='needs ssh-keygen')


@pytest.fixture
def cluster(tmp_path):
    """Settings of a test cluster: 3 supervised hosts, c001 and c002 with stored (hashed) host
    keys. Returns (settings path, known_hosts path, function to run the tool)."""
    subprocess.run(['ssh-keygen', '-q', '-t', 'ed25519', '-N', '', '-f', str(tmp_path / 'key')], check=True)
    key = ' '.join((tmp_path / 'key.pub').read_text().split()[:2])
    known_hosts = tmp_path / 'known_hosts'
    known_hosts.write_text('c001 {k}\nc002 {k}\nc003 {k}\n'.format(k=key))
    subprocess.run(['ssh-keygen', '-H', '-f', str(known_hosts)], check=True, capture_output=True)

    hosts_file = tmp_path / 'hosts.yml'
    hosts_file.write_text(yaml.safe_dump({'hosts': {name: {'group': 'fn_compute', 'probes': {}} for name in ('c001', 'c002', 'c003')}}))
    settings = {
        'user': getpass.getuser(),
        'hosts_file': str(hosts_file),
        'hosts_data_path': str(tmp_path / 'hosts'),
        'ssh_host_key_checking': 'accept-new',
        'ssh_known_hosts_file': str(known_hosts),
        'log_level': 'WARNING',
    }
    settings_file = tmp_path / 'settings.yml'

    def run(*args, mode='accept-new'):
        settings['ssh_host_key_checking'] = mode
        settings_file.write_text(yaml.safe_dump(settings))
        environment = dict(os.environ, PYTHONPATH=LIB, PYTHONDONTWRITEBYTECODE='1', SUDO_USER='alice')
        return subprocess.run([sys.executable, CLI, '--settings', str(settings_file)] + list(args),
                              env=environment, capture_output=True, text=True, timeout=60)

    return settings, known_hosts, run


def stored(known_hosts, hostname):
    return subprocess.run(['ssh-keygen', '-F', hostname, '-f', str(known_hosts)], capture_output=True).returncode == 0


def notes(settings, hostname):
    path = os.path.join(settings['hosts_data_path'], hostname, 'events.yml')
    if not os.path.exists(path):
        return []
    return [event for event in yaml.safe_load(open(path)) or [] if event['kind'] == 'Note']


def test_forget_nodeset(cluster):
    settings, known_hosts, run = cluster
    result = run('forget-host-key', 'c[001-002]')
    assert result.returncode == 0, result.stdout + result.stderr
    assert not stored(known_hosts, 'c001')
    assert not stored(known_hosts, 'c002')
    assert stored(known_hosts, 'c003')
    for hostname in ('c001', 'c002'):
        events = notes(settings, hostname)
        assert len(events) == 1
        assert events[0]['by'] == 'alice'
        assert 'SSH host key forgotten' in events[0]['message']
    assert notes(settings, 'c003') == []


def test_forget_host_without_stored_key(cluster):
    settings, known_hosts, run = cluster
    run('forget-host-key', 'c001')
    result = run('forget-host-key', 'c001')
    assert result.returncode == 0
    assert 'none was stored' in result.stdout


def test_known_hosts_not_created_yet(cluster):
    settings, known_hosts, run = cluster
    known_hosts.unlink()
    result = run('forget-host-key', 'c001')
    assert result.returncode == 0
    assert not known_hosts.exists()


@pytest.mark.parametrize('mode', ['off', 'strict'])
def test_refused_outside_accept_new(cluster, mode):
    settings, known_hosts, run = cluster
    before = known_hosts.read_text()
    result = run('forget-host-key', 'c001', mode=mode)
    assert result.returncode == 1
    assert 'only applies to ssh_host_key_checking accept-new' in result.stdout
    assert known_hosts.read_text() == before
    assert notes(settings, 'c001') == []


def test_unknown_host_changes_nothing(cluster):
    settings, known_hosts, run = cluster
    before = known_hosts.read_text()
    result = run('forget-host-key', 'c[001-009]')
    assert result.returncode == 1
    assert 'not a supervised host' in result.stdout
    assert known_hosts.read_text() == before
    assert notes(settings, 'c001') == []


def test_invalid_nodeset(cluster):
    settings, known_hosts, run = cluster
    result = run('forget-host-key', 'c[001-')
    assert result.returncode == 1
    assert 'not a valid nodeset' in result.stdout
