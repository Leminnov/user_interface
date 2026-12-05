"""check_bmc probe: BMC credentials never on a command line, opt-in Redfish certificate
verification (specs/supervision-bmc-access)."""

import json
import os
import stat
import sys

import pytest
import requests
import yaml

from conftest import load_module

PASSWORD = 'S3cret pass;$(id)'

FAKE_IPMITOOL = '''#!{python}
import json, os, sys
with open(os.environ['FAKE_IPMITOOL_LOG'], 'a') as f:
    f.write(json.dumps({{'argv': sys.argv[1:], 'password': os.environ.get('IPMI_PASSWORD')}}) + '\\n')
if 'sdr' in sys.argv:
    print('CPU Temp | 30h | ok | 3.1 | 45 degrees C')
'''


@pytest.fixture
def check_bmc():
    return load_module('bluebanquise_supervision', 'files/probes/check_bmc', 'supervision_check_bmc')


@pytest.fixture
def fake_ipmitool(tmp_path, monkeypatch):
    """ipmitool on PATH that logs its arguments and the IPMI_PASSWORD it got."""
    bin_folder = tmp_path / 'bin'
    bin_folder.mkdir()
    path = bin_folder / 'ipmitool'
    path.write_text(FAKE_IPMITOOL.format(python=sys.executable))
    path.chmod(path.stat().st_mode | stat.S_IXUSR)
    log = tmp_path / 'ipmitool.log'
    log.write_text('')
    monkeypatch.setenv('PATH', str(bin_folder) + os.pathsep + os.environ['PATH'])
    monkeypatch.setenv('FAKE_IPMITOOL_LOG', str(log))
    return lambda: [json.loads(line) for line in log.read_text().splitlines()]


BMC = {'address': '10.10.100.1', 'user': 'ADMIN', 'password': PASSWORD, 'protocol': 'IPMI'}


def test_ipmi_password_only_in_environment(check_bmc, fake_ipmitool):
    problems = check_bmc.check_ipmi(dict(BMC), 24)
    calls = fake_ipmitool()
    assert len(calls) == 2
    for call in calls:
        assert PASSWORD not in ' '.join(call['argv'])
        assert '-P' not in call['argv']
        assert '-E' in call['argv']
        assert call['password'] == PASSWORD
    assert problems == []


def test_ipmi_password_not_left_in_probe_environment(check_bmc, fake_ipmitool):
    check_bmc.check_ipmi(dict(BMC), 24)
    assert 'IPMI_PASSWORD' not in os.environ


def test_ipmi_failure_output_has_no_password(check_bmc, monkeypatch):
    def failing_run(cmd, **kwargs):
        class Result:
            returncode = 1
            stdout = ''
            stderr = 'Error: Unable to establish IPMI v2 / RMCP+ session'
        return Result()

    monkeypatch.setattr(check_bmc.subprocess, 'run', failing_run)
    problems = check_bmc.check_ipmi(dict(BMC), 24)
    assert problems and all(PASSWORD not in problem for problem in problems)


class FakeResponse:
    status_code = 200

    def json(self):
        return {'Members': []}


@pytest.fixture
def redfish_calls(monkeypatch):
    calls = {'get': [], 'disable_warnings': 0}

    def fake_get(url, **kwargs):
        calls['get'].append(kwargs)
        return FakeResponse()

    def fake_disable_warnings(*args, **kwargs):
        calls['disable_warnings'] = calls['disable_warnings'] + 1

    monkeypatch.setattr(requests, 'get', fake_get)
    monkeypatch.setattr(requests.packages.urllib3, 'disable_warnings', fake_disable_warnings)
    return calls


def test_redfish_without_ca_is_unchanged(check_bmc, redfish_calls):
    check_bmc.redfish_get(dict(BMC, protocol='Redfish'), 'Systems')
    assert redfish_calls['get'][0]['verify'] is False
    assert redfish_calls['disable_warnings'] == 1


def test_redfish_with_ca_verifies(check_bmc, redfish_calls):
    check_bmc.redfish_get(dict(BMC, protocol='Redfish', ca_bundle='/etc/pki/bmc-ca.pem'), 'Systems')
    assert redfish_calls['get'][0]['verify'] == '/etc/pki/bmc-ca.pem'
    assert redfish_calls['disable_warnings'] == 0


def test_redfish_untrusted_certificate_is_critical(check_bmc, monkeypatch, capsys):
    def untrusted(url, **kwargs):
        raise requests.exceptions.SSLError('certificate verify failed: self-signed certificate')

    monkeypatch.setattr(requests, 'get', untrusted)
    with pytest.raises(SystemExit) as exit_info:
        check_bmc.check_redfish(dict(BMC, protocol='Redfish', ca_bundle='/etc/pki/bmc-ca.pem'), 24)
    assert exit_info.value.code == 2
    out = capsys.readouterr().out
    assert out.startswith('CRITICAL: certificate verification of BMC 10.10.100.1 failed')
    assert PASSWORD not in out


def test_ca_bundle_read_from_hosts_file(check_bmc, tmp_path, monkeypatch):
    hosts_file = tmp_path / 'hosts.yml'
    hosts_file.write_text(yaml.safe_dump({'hosts': {'c001': {'bmc': {
        'ip4': '10.10.100.1', 'protocol': 'Redfish', 'user': 'ADMIN', 'password': PASSWORD,
        'ca_bundle': '/etc/pki/bmc-ca.pem'}}}}))
    monkeypatch.setattr(check_bmc, 'CONFIG_PATH', str(hosts_file))
    bmc = check_bmc.load_bmc_config('c001')
    assert bmc['ca_bundle'] == '/etc/pki/bmc-ca.pem'
    assert bmc['address'] == '10.10.100.1'
