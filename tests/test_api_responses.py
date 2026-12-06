"""
Every operation of every pack, with realistic data, so that each answer is validated against the
pack's OpenAPI description (tests/conftest.py, Python 3.10 or later). Other test files check the
security rules; this one checks the shapes of the answers.
"""

import os
import time

import pytest
import yaml

from conftest import basic, load_pack, role_path

NOW = int(time.time())


def client_for(module, webui_users, role):
    module.webui_auth.pack = role
    webui_users(module.webui_auth, {'view': 'viewer', 'op': 'operator'})
    return module.app.test_client()


def get(client, path, user='op'):
    response = client.get(path, headers=basic(user))
    return response


def post(client, path, body, user='op', method='post'):
    return getattr(client, method)(path, json=body, headers=basic(user))


# ─── federator ──────────────────────────────────────────────────────────────────

@pytest.fixture
def federator(webui_users):
    module = load_pack('bluebanquise_federator', 'bluebanquise-federator')
    module.settings = {'openapi_file': role_path('bluebanquise_federator', 'files', 'openapi.yaml'),
                       'version': '1.0.0', 'collection_version': '0.1.0', 'bluebanquise_version': '3.4.1',
                       'webui_packs': [{'name': 'cluster', 'label': 'Cluster overview'}, {'name': 'supervision', 'label': 'Supervision'}]}
    module.hosts = {
        'c001': {'group': 'fn_compute', 'groups': ['fn_compute', 'os_el9'],
                 'network_interfaces': [{'interface': 'eno1', 'ip4': '10.10.3.1', 'network': 'net-1'}]},
        'mgt1': {'group': 'none', 'groups': [], 'network_interfaces': []},
    }
    return client_for(module, webui_users, 'federator')


def test_federator_hosts(federator):
    response = get(federator, '/api/hosts', 'view')
    assert response.status_code == 200
    # readable: whether this user may open the host page (viewers may not)
    assert response.get_json()['hosts'][0] == {'host': 'c001', 'group': 'fn_compute', 'readable': False}
    assert get(federator, '/api/hosts', 'op').get_json()['hosts'][0]['readable'] is True


def test_federator_about(federator):
    """specs/webui-version-compatibility: the federator's versions, for About"""
    response = get(federator, '/api/about', 'view')
    assert response.status_code == 200
    assert response.get_json() == {'contract': 1, 'pack': 'cluster', 'version': '1.0.0', 'collection': '0.1.0', 'bluebanquise': '3.4.1', 'clusters': []}


def test_federator_packs(federator):
    """specs/webui-multi-cluster: what the overview of another cluster reads first"""
    response = get(federator, '/api/packs', 'view')
    assert response.status_code == 200
    assert response.get_json() == {'contract': 1, 'version': '1.0.0', 'collection': '0.1.0', 'bluebanquise': '3.4.1',
                                   'packs': [{'name': 'supervision', 'label': 'Supervision'}]}


def test_federator_host(federator):
    response = get(federator, '/api/hosts/c001')
    assert response.status_code == 200
    assert response.get_json()['network_interfaces'][0]['interface'] == 'eno1'
    assert get(federator, '/api/hosts/c999').status_code == 404
    assert get(federator, '/api/hosts/c001', 'view').status_code == 403


# ─── operation ──────────────────────────────────────────────────────────────────

@pytest.fixture
def operation(tmp_path, webui_users):
    module = load_pack('bluebanquise_operation', 'bluebanquise-operation-api')
    for folder in ('jobs', 'requests', 'consoles'):
        (tmp_path / folder).mkdir()
    (tmp_path / 'power.yml').write_text(yaml.safe_dump({
        'c001': {'ok': True, 'detail': 'on', 'as_of': NOW},
        'c002': {'ok': False, 'detail': 'could not get node power status', 'as_of': NOW},
    }))
    (tmp_path / 'consoles' / 'c001.log').write_bytes(b'\x1b[0mBIOS\r\nBooting...\r\n')
    module.settings = {
        'jobs_path': str(tmp_path / 'jobs'), 'requests_path': str(tmp_path / 'requests'),
        'power_file': str(tmp_path / 'power.yml'), 'console_path': str(tmp_path / 'consoles'),
        'status_interval': 60, 'version': '1.0.0', 'collection_version': '0.1.0', 'bluebanquise_version': None,
    }
    module.hosts = {name: {'group': 'fn_compute', 'bmc': name + '-bmc', 'protocol': 'IPMI'} for name in ('c001', 'c002', 'c003')}
    module.tmp_path = tmp_path
    return module, client_for(module, webui_users, 'operation')


def test_operation_summary_and_hosts(operation):
    module, client = operation
    summary = get(client, '/api/summary', 'view').get_json()
    assert summary['hosts']['c002']['state'] == 'error'
    # specs/webui-version-compatibility: versions in the summary, null when the core version is unknown
    assert (summary['collection'], summary['bluebanquise']) == ('0.1.0', None)
    # specs/webui-pack-facts: on (ok), off (neutral), BMC error, unknown, zeros included
    assert [(f['label'], f['state']) for f in summary['cluster']['facts']] == [('on', 'ok'), ('off', None), ('BMC error', 'error'), ('unknown', 'unknown')]
    assert sum(f['value'] for f in summary['cluster']['facts'][2:]) == 2
    hosts = get(client, '/api/hosts').get_json()
    assert hosts['counts'] == {'on': 1, 'off': 0, 'error': 1, 'unknown': 1}
    assert get(client, '/api/hosts/c001').get_json()['power'] == 'on'
    assert get(client, '/api/hosts/c003').get_json()['power'] is None
    assert get(client, '/api/hosts/c001/summary').get_json()['power'] == 'on'
    assert get(client, '/api/hosts/c009/summary').status_code == 404


def test_operation_console(operation):
    module, client = operation
    first = get(client, '/api/hosts/c001/console').get_json()
    assert first['reset'] is True and first['text'] == 'BIOS\nBooting...\n'
    with open(module.tmp_path / 'consoles' / 'c001.log', 'ab') as f:
        f.write(b'login: \r\n')
    following = get(client, '/api/hosts/c001/console?offset={}&inode={}'.format(first['offset'], first['inode'])).get_json()
    assert following == {'offset': first['offset'] + 9, 'inode': first['inode'], 'reset': False, 'text': 'login: \n'}
    assert get(client, '/api/hosts/c001/console?offset=x&inode=1').status_code == 400
    assert get(client, '/api/hosts/c002/console').status_code == 404


def test_operation_jobs(operation):
    module, client = operation
    job_id = post(client, '/api/boot', {'hosts': 'c[001-002]', 'device': 'pxe'}).get_json()['job']
    # The worker ended it
    module.common.update_job(module.settings, job_id, 'success', 'Done',
                             {'c001': {'ok': True, 'detail': 'pxe'}, 'c002': {'ok': True, 'detail': 'pxe'}})
    jobs = get(client, '/api/jobs').get_json()['jobs']
    assert jobs[0]['job'] == job_id and jobs[0]['ended'] is not None
    assert get(client, '/api/jobs?host=c003').get_json()['jobs'] == []
    assert get(client, '/api/jobs/' + job_id).get_json()['results']['c001']['ok'] is True
    (module.tmp_path / 'jobs' / (job_id + '.log')).write_text('ipmitool: ok\n')
    assert get(client, '/api/jobs/{}/log'.format(job_id)).get_json() == {'text': 'ipmitool: ok\n'}


# ─── slurm ──────────────────────────────────────────────────────────────────────

@pytest.fixture
def slurm(tmp_path, webui_users):
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
    (tmp_path / 'state.yml').write_text(yaml.safe_dump({
        'as_of': NOW, 'error': None,
        'nodes': {
            'c001': {'state': 'mixed', 'reason': '', 'reason_time': '', 'partitions': ['all']},
            'c002': {'state': 'drained', 'reason': '[op] disk', 'reason_time': '2026-12-05T10:00:00', 'partitions': ['all', 'gpu']},
            'c003': {'state': 'idle*', 'reason': 'Not responding', 'reason_time': '2026-12-05T09:00:00', 'partitions': ['all']},
        },
        'cpus': {'allocated': 32, 'idle': 32, 'other': 64, 'total': 128},
        'jobs': {'running': 3, 'pending': 1},
    }))
    module.settings = {
        'state_file': str(tmp_path / 'state.yml'), 'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'), 'refresh_interval': 30, 'version': '1.0.0',
        'collection_version': '0.1.0', 'bluebanquise_version': '3.4.1',
    }
    module.hosts = {'c001': {'group': 'fn_compute'}}
    return module, client_for(module, webui_users, 'slurm')


def test_slurm_hosts(slurm):
    module, client = slurm
    hosts = get(client, '/api/hosts').get_json()
    assert hosts['counts'] == {'ok': 1, 'maintenance': 1, 'error': 1, 'unknown': 0}
    assert hosts['hosts'][1]['drained'] is True
    assert get(client, '/api/hosts/c003').get_json()['state'] == 'error'
    summary = get(client, '/api/hosts/c002/summary').get_json()
    assert summary['slurm_state'] == 'drained' and summary['drained'] is True
    assert get(client, '/api/hosts/c009/summary').status_code == 404


def test_slurm_summary_facts(slurm):
    """specs/webui-pack-facts: the state counts (zeros included), the CPU share and the jobs"""
    module, client = slurm
    cluster = get(client, '/api/summary', 'view').get_json()['cluster']
    assert cluster['facts'] == [
        {'value': 1, 'label': 'ok', 'state': 'ok'}, {'value': 1, 'label': 'drained', 'state': 'maintenance'},
        {'value': 1, 'label': 'down', 'state': 'error'}, {'value': 0, 'label': 'unknown', 'state': 'unknown'},
        {'value': 32, 'label': 'CPUs allocated', 'state': None, 'total': 128},
        {'value': 3, 'label': 'jobs running', 'state': None}, {'value': 1, 'label': 'jobs pending', 'state': None}]
    assert cluster['text'] == '1 ok, 1 drained, 1 down, 32/128 CPUs allocated, 3 running, 1 pending jobs'


def test_slurm_never_read(slurm, tmp_path):
    module, client = slurm
    module.settings['state_file'] = str(tmp_path / 'missing.yml')
    hosts = get(client, '/api/hosts').get_json()
    assert hosts['as_of'] is None and hosts['cpus'] == {} and hosts['hosts'] == []


def test_slurm_jobs(slurm):
    module, client = slurm
    job_id = post(client, '/api/drain', {'hosts': 'c001', 'reason': 'disk'}).get_json()['job']
    jobs = get(client, '/api/jobs?host=c001').get_json()['jobs']
    assert jobs[0]['job'] == job_id and jobs[0]['state'] == 'running'
    assert get(client, '/api/jobs/' + job_id).get_json()['reason'] == 'disk'


# ─── supervision ────────────────────────────────────────────────────────────────

@pytest.fixture
def supervision(tmp_path, webui_users):
    module = load_pack('bluebanquise_supervision', 'bluebanquise-supervision-api')
    for folder in ('hosts', 'jobs', 'requests'):
        (tmp_path / folder).mkdir()
    module.settings = {
        'hosts_data_path': str(tmp_path / 'hosts'), 'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'), 'loop_interval': 1800, 'version': '1.1.0',
        'collection_version': '0.1.0', 'bluebanquise_version': '3.4.1',
    }
    module.hosts = {'c001': {'group': 'fn_compute'}, 'c002': {'group': 'fn_compute'}, 'c003': {'group': 'none'}}
    common = module.common
    # c001: failed probe pass (SSH refused a changed key, drift found), error not acknowledged
    common.write_yaml(common.host_file(module.settings, 'c001', 'probes.yml'), {
        'host': 'c001', 'started': common.now(), 'finished': common.now(), 'request_id': None,
        'ssh': False, 'ssh_error': 'Host key verification failed.', 'failed': ['ssh', 'check_bmc', 'drift'],
        'probes': {'check_bmc': {'args': None, 'exit_code': 2, 'error': True, 'duration': 1.2,
                                 'stdout': 'CRITICAL: fan', 'stderr': ''},
                   'ssh_check_services': {'args': 'sshd', 'exit_code': None, 'error': True, 'duration': 0,
                                          'stdout': '', 'stderr': 'Skipped: SSH connection to the host failed'}},
        'drift': {'error': True, 'duration': 0, 'findings': [], 'stderr': 'Skipped: SSH connection to the host failed'},
    })
    common.latch_error(module.settings, 'c001', 'Failed: ssh, check_bmc, drift')
    # c002: good probe pass, older format (no ssh_error)
    common.write_yaml(common.host_file(module.settings, 'c002', 'probes.yml'), {
        'host': 'c002', 'started': common.now(), 'finished': common.now(), 'request_id': 'x',
        'ssh': True, 'failed': [], 'probes': {}})
    return module, client_for(module, webui_users, 'supervision')


def test_supervision_reads(supervision):
    module, client = supervision
    summary = get(client, '/api/summary', 'view').get_json()
    assert summary['cluster']['state'] == 'error'
    assert (summary['collection'], summary['bluebanquise']) == ('0.1.0', '3.4.1')
    assert summary['cluster']['facts'] == [{'value': 1, 'label': 'ok', 'state': 'ok'}, {'value': 1, 'label': 'error', 'state': 'error'},
                                           {'value': 0, 'label': 'maintenance', 'state': 'maintenance'}, {'value': 1, 'label': 'unknown', 'state': 'unknown'}]
    assert summary['hosts']['c003']['text'] == 'never probed'
    assert get(client, '/api/hosts').get_json()['counts'] == {'ok': 1, 'error': 1, 'maintenance': 0, 'unknown': 1}
    host = get(client, '/api/hosts/c001').get_json()
    assert host['probes']['ssh_error'] == 'Host key verification failed.'
    assert get(client, '/api/hosts/c003').get_json()['probes'] is None
    host_summary = get(client, '/api/hosts/c001/summary').get_json()
    assert host_summary['latched'] is True and 'drift' in host_summary['failed']
    assert get(client, '/api/hosts/c003/summary').get_json()['last_probe'] is None
    events = get(client, '/api/hosts/c001/events').get_json()['events']
    assert events[0]['kind'] == 'Error' and 'by' not in events[0]
    assert get(client, '/api/hosts/c009/events').status_code == 404


def test_supervision_probe_job(supervision):
    module, client = supervision
    response = post(client, '/api/hosts/c002/probe', {})
    assert response.status_code == 202
    job = get(client, '/' + response.get_json()['url']).get_json()
    assert job['state'] == 'running' and job['host'] == 'c002' and job['ended'] is None
    module.common.update_job(module.settings, job['job'], 'success', 'c002: every probe passed')
    assert get(client, '/' + response.get_json()['url']).get_json()['state'] == 'success'
    assert post(client, '/api/hosts/c009/probe', {}).status_code == 404


def test_supervision_acknowledge(supervision):
    module, client = supervision
    assert post(client, '/api/hosts/c001/acknowledge', {}).status_code == 400
    assert post(client, '/api/hosts/c001/acknowledge', {'reason': 'fan replaced'}).status_code == 200
    # Nothing left to acknowledge
    assert post(client, '/api/hosts/c001/acknowledge', {'reason': 'again'}).status_code == 409
    events = get(client, '/api/hosts/c001/events').get_json()['events']
    assert events[-1]['kind'] == 'Acknowledge' and events[-1]['by'] == 'op'


def test_supervision_maintenance(supervision):
    module, client = supervision
    assert post(client, '/api/hosts/c002/maintenance', {'reason': 'DIMM swap'}).status_code == 200
    assert post(client, '/api/hosts/c002/maintenance', {'reason': 'twice'}).status_code == 409
    assert get(client, '/api/hosts/c002').get_json()['maintenance']['active'] is True
    assert post(client, '/api/hosts/c002/maintenance', {'reason': 'done'}, method='delete').status_code == 200
    assert post(client, '/api/hosts/c002/maintenance', {'reason': 'done'}, method='delete').status_code == 409
    assert post(client, '/api/hosts/c002/maintenance', {'reason': 'x\ny'}, method='delete').status_code == 400


def test_supervision_notes(supervision):
    module, client = supervision
    assert post(client, '/api/hosts/c003/notes', {'text': 'fan is noisy'}).status_code == 200
    assert post(client, '/api/hosts/c003/notes', {'text': ''}).status_code == 400
    assert post(client, '/api/hosts/c003/notes', {'text': 'x'}, user='view').status_code == 403
    assert get(client, '/api/hosts/c003/events').get_json()['events'][-1]['message'] == 'fan is noisy'


def test_answers_are_validated():
    """This file is pointless without response validation: make that visible on Python 3.9."""
    from conftest import OpenAPI
    if OpenAPI is None:
        pytest.skip('openapi-core needs Python 3.10 or later: answers are not validated here')
    assert os.path.exists(role_path('bluebanquise_supervision', 'files', 'openapi.yaml'))
