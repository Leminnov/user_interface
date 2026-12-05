"""drift.compare() of bluebanquise-supervision: what is on a host against what the inventory
expects. Only values present in "expected" are compared."""

import copy

import pytest

from conftest import load_module


@pytest.fixture(scope='module')
def drift():
    return load_module('bluebanquise_supervision', 'files/lib/drift.py', 'supervision_drift')


GATHERED = {
    'cpu': {'architecture': 'x86_64', 'sockets': 2, 'cores_per_socket': 32, 'threads_per_core': 2},
    'gpu': ['NVIDIA H100', 'NVIDIA H100'],
    'pcie': [{'name': '41:00.0', 'width': '16', 'speed': '32GT/s', 'description': 'Mellanox ConnectX-7'}],
    'os': {'distribution': 'rhel', 'version': '9.4'},
    'kernel': '5.14.0-427.el9.x86_64',
    'firewall': True,
    'access_control': 'enforcing',
    'network_interfaces': [
        {'name': 'eno1', 'ip4': ['10.10.0.1/16'], 'ib_rate': None},
        {'name': 'ib0', 'ip4': ['10.20.0.1/16'], 'ib_rate': '400'},
    ],
}

EXPECTED = {
    'cpu': {'architecture': 'x86_64', 'sockets': 2, 'cores_per_socket': 32, 'threads_per_core': 2},
    'gpu': ['NVIDIA H100', 'NVIDIA H100'],
    'pcie': [{'name': '41:00.0', 'width': 16, 'speed': '32GT/s'}],
    'os': {'distribution': 'RHEL', 'version': '9'},
    'kernel': '5.14.0-427.el9.x86_64',
    'firewall': True,
    'access_control': 'enforcing',
    'network_interfaces': [{'name': 'eno1', 'ip4': '10.10.0.1'}, {'name': 'ib0', 'ip4': '10.20.0.1', 'ib_rate': '400'}],
}


def test_no_drift(drift):
    assert drift.compare(EXPECTED, GATHERED) == []


def test_nothing_expected_is_never_a_drift(drift):
    assert drift.compare({}, GATHERED) == []


def test_major_version_matches_minor(drift):
    assert drift.compare({'os': {'distribution': '', 'version': '9'}}, GATHERED) == []
    findings = drift.compare({'os': {'distribution': '', 'version': '9.2'}}, GATHERED)
    assert findings == ['os.version: expected 9.2, found 9.4']
    # "9" must not match "90.1"
    gathered = copy.deepcopy(GATHERED)
    gathered['os']['version'] = '90.1'
    assert len(drift.compare({'os': {'distribution': '', 'version': '9'}}, gathered)) == 1


@pytest.mark.parametrize('change, finding', [
    (lambda g: g['cpu'].update(sockets=1), 'cpu.sockets: expected 2, found 1'),
    (lambda g: g.update(kernel='6.1.0'), 'kernel: expected 5.14.0-427.el9.x86_64, found 6.1.0'),
    (lambda g: g.update(gpu=['NVIDIA H100']), 'gpu: expected 2 (NVIDIA H100, NVIDIA H100), found 1 (NVIDIA H100)'),
    (lambda g: g.update(firewall=False), 'firewall: expected active, found inactive'),
    (lambda g: g.update(access_control='permissive'), 'access_control: expected enforcing, found permissive'),
    (lambda g: g['pcie'][0].update(width='8'), 'pcie 41:00.0: expected width x16, found x8'),
    (lambda g: g.update(pcie=[]), 'pcie 41:00.0: not found'),
    (lambda g: g['network_interfaces'][1].update(ib_rate='200'), 'network interface ib0: expected ib_rate 400, found 200'),
    (lambda g: g['network_interfaces'][0].update(ip4=['10.10.0.9/16']), 'network interface eno1: expected ip4 10.10.0.1, found 10.10.0.9'),
    (lambda g: g['network_interfaces'].pop(0), 'network interface eno1: not found'),
])
def test_one_finding_per_drift(drift, change, finding):
    gathered = copy.deepcopy(GATHERED)
    change(gathered)
    assert drift.compare(EXPECTED, gathered) == [finding]


def test_no_selinux_is_disabled(drift):
    gathered = copy.deepcopy(GATHERED)
    gathered['access_control'] = 'none'
    assert drift.compare({'access_control': 'disabled'}, gathered) == []


def test_gpu_order_does_not_matter(drift):
    gathered = copy.deepcopy(GATHERED)
    gathered['gpu'] = ['B', 'A']
    assert drift.compare({'gpu': ['A', 'B']}, gathered) == []
