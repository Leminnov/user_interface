"""SSH host key checking of the supervision probes (specs/supervision-ssh-trust)."""

import pytest

from conftest import load_pack

CHANGED_KEY_STDERR = '''@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
@    WARNING: REMOTE HOST IDENTIFICATION HAS CHANGED!     @
@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@@
IT IS POSSIBLE THAT SOMEONE IS DOING SOMETHING NASTY!
Host key for c001 has changed and you have requested strict checking.
Host key verification failed.
'''

KNOWN_HOSTS = '/var/lib/bluebanquise-supervision/.ssh/known_hosts'


@pytest.fixture
def probe():
    return load_pack('bluebanquise_supervision', 'bluebanquise-supervision-probe')


def settings_for(mode, known_hosts=None, tmp_path=None):
    settings = {'ssh_key_path': '/key', 'ssh_gate_timeout': 10, 'ssh_probe_timeout': 60,
                'local_probe_timeout': 60, 'action_timeout': 60}
    if mode is not None:
        settings['ssh_host_key_checking'] = mode
    if known_hosts is not None:
        settings['ssh_known_hosts_file'] = known_hosts
    if tmp_path is not None:
        settings['hosts_data_path'] = str(tmp_path / 'hosts')
        settings['probes_path'] = str(tmp_path / 'probes')
    return settings


def options(command):
    """-o options of an ssh command line, as a dict."""
    result = {}
    for index, value in enumerate(command):
        if value == '-o':
            key, _, option = command[index + 1].partition('=')
            result[key] = option
    return result


HOST = {'ssh_username': 'bluebanquise'}


@pytest.mark.parametrize('mode', [None, '', 'off'])
def test_off_mode_keeps_previous_behavior(probe, mode):
    command = probe.ssh_command(settings_for(mode), HOST, 'c001', 10)
    assert options(command)['StrictHostKeyChecking'] == 'no'
    assert options(command)['UserKnownHostsFile'] == '/dev/null'
    assert 'HostKeyAlias' not in options(command)
    assert options(command)['BatchMode'] == 'yes'
    assert command[-1] == 'c001'


def test_accept_new_mode(probe):
    command = probe.ssh_command(settings_for('accept-new', KNOWN_HOSTS), HOST, 'c001', 10)
    assert options(command)['StrictHostKeyChecking'] == 'accept-new'
    assert options(command)['UserKnownHostsFile'] == KNOWN_HOSTS
    # Stored under the supervised host name, whatever ssh_config rewrites it into
    assert options(command)['HostKeyAlias'] == 'c001'
    assert options(command)['BatchMode'] == 'yes'


def test_strict_mode(probe):
    command = probe.ssh_command(settings_for('strict', '/etc/ssh/ssh_known_hosts'), HOST, 'c001', 10)
    assert options(command)['StrictHostKeyChecking'] == 'yes'
    assert options(command)['UserKnownHostsFile'] == '/etc/ssh/ssh_known_hosts'
    assert options(command)['HostKeyAlias'] == 'c001'
    assert options(command)['BatchMode'] == 'yes'


@pytest.mark.parametrize('mode, known_hosts', [('yes', None), ('accept-new', None), ('strict', ''), ('Strict', '/x')])
def test_invalid_settings_are_refused(probe, mode, known_hosts):
    with pytest.raises(ValueError):
        probe.common.ssh_host_key_mode(settings_for(mode, known_hosts))


def test_changed_key_message_in_accept_new(probe):
    message = probe.common.ssh_gate_error(settings_for('accept-new', KNOWN_HOSTS), 'c001', CHANGED_KEY_STDERR)
    assert message.startswith('Host key verification failed.')
    assert 'bluebanquise-supervision forget-host-key c001' in message


def test_changed_key_message_in_strict(probe):
    message = probe.common.ssh_gate_error(settings_for('strict', '/etc/ssh/ssh_known_hosts'), 'c001', CHANGED_KEY_STDERR)
    assert '/etc/ssh/ssh_known_hosts' in message
    assert 'forget-host-key' not in message


def test_other_ssh_error_has_no_hint(probe):
    message = probe.common.ssh_gate_error(settings_for('accept-new', KNOWN_HOSTS), 'c001',
                                          'ssh: connect to host c001 port 22: Connection refused\n')
    assert message == 'ssh: connect to host c001 port 22: Connection refused'


def test_empty_stderr(probe):
    assert probe.common.ssh_gate_error(settings_for('off'), 'c001', '') == 'SSH connection failed'


def test_changed_key_fails_ssh_and_keeps_local_probes(probe, tmp_path, monkeypatch):
    """Changed host key: the ssh probe fails with the forget-host-key hint, no remote probe runs,
    local probes (check_bmc) still run."""
    settings = settings_for('accept-new', KNOWN_HOSTS, tmp_path)
    (tmp_path / 'probes').mkdir()
    for name in ('ssh_check_services', 'check_bmc'):
        (tmp_path / 'probes' / name).write_text('#!/bin/sh\n')
    calls = []

    def fake_run_command(hostname, command, timeout, input_data=None):
        calls.append(command)
        if command[0] == 'ssh':
            return 255, '', CHANGED_KEY_STDERR
        return 0, 'OK: BMC healthy', ''

    monkeypatch.setattr(probe, 'run_command', fake_run_command)
    host_conf = {'ssh_username': 'bluebanquise', 'probes': {'ssh_check_services': 'sshd', 'check_bmc': None}}
    failed = probe.probe_host(settings, host_conf, 'c001', None)

    assert 'ssh' in failed and 'ssh_check_services' in failed and 'check_bmc' not in failed
    ssh_calls = [command for command in calls if command[0] == 'ssh']
    assert len(ssh_calls) == 1 and ssh_calls[0][-1] == 'true'
    data = probe.common.read_probes(settings, 'c001')
    assert data['ssh'] is False
    assert 'forget-host-key' in data['ssh_error']
    assert data['probes']['check_bmc']['error'] is False
