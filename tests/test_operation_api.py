"""bluebanquise-operation-api: nodesets, actions and job ids (specs/pack-input-validation). Power
and boot actions reach every BMC of the cluster: they get the same nodeset rules as the Slurm
pack."""

import pytest

from conftest import audit_lines, basic, load_pack

HOSTS = ['c001', 'c002', 'c003', 'c004', 'login1']


@pytest.fixture
def pack(tmp_path):
    module = load_pack('bluebanquise_operation', 'bluebanquise-operation-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
    module.settings = {
        'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'),
        'status_interval': 60,
        'version': 'test',
    }
    module.hosts = {}
    for name in HOSTS:
        module.hosts[name] = {'group': 'fn_compute', 'bmc': name + '-bmc', 'protocol': 'IPMI'}
    module.webui_auth.pack = 'operation'
    return module


@pytest.fixture
def client(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer', 'op': 'operator'})
    return pack.app.test_client()


def power(client, hosts, action='reset', user='op'):
    return client.post('/api/power', json={'hosts': hosts, 'action': action}, headers=basic(user))


@pytest.mark.parametrize('text, size', [('c[001-004],login1', 5), ('r[1-2]c[1-3]', 6), ('c[1-100000000]', 100000000)])
def test_nodeset_size(pack, text, size):
    assert pack.nodeset_size(text) == size


@pytest.mark.parametrize('hosts', ['@compute', 'c*', 'c001 c002', 'c001;id', '', None, 'c' * 1001, 'c999'])
def test_nodeset_field_refuses(pack, hosts):
    nodes, message = pack.nodeset_field({'hosts': hosts})
    assert nodes is None
    assert message


def test_huge_range_is_refused_before_expansion(pack, monkeypatch):
    def no_expansion(*args, **kwargs):
        raise AssertionError('NodeSet must not be called')

    monkeypatch.setattr(pack, 'NodeSet', no_expansion)
    nodes, message = pack.nodeset_field({'hosts': 'c[1-100000000]'})
    assert nodes is None
    assert '100000000' in message


def test_unknown_host_is_named(pack):
    nodes, message = pack.nodeset_field({'hosts': 'c[004-005]'})
    assert nodes is None
    assert 'c005' in message


def test_power_writes_a_job_and_a_request(pack, client, capsys, tmp_path):
    response = power(client, 'c[001-002]')
    assert response.status_code == 202
    job = pack.common.read_job(pack.settings, response.get_json()['job'])
    assert (job['action'], job['parameter'], job['hosts'], job['by']) == ('power', 'reset', 'c[001-002]', 'op')
    assert (tmp_path / 'requests' / job['job']).exists()
    lines = audit_lines(capsys.readouterr().out)
    assert len(lines) == 1 and 'action="power.reset"' in lines[0] and 'result="ok"' in lines[0]


@pytest.mark.parametrize('action', ['cycle', '', None, 'on; reboot'])
def test_unknown_power_action_is_400(client, action):
    assert power(client, 'c001', action).status_code == 400


@pytest.mark.parametrize('device', ['usb', '', None])
def test_unknown_boot_device_is_400(client, device):
    response = client.post('/api/boot', json={'hosts': 'c001', 'device': device}, headers=basic('op'))
    assert response.status_code == 400


@pytest.mark.parametrize('hosts', ['@compute', 'c[1-100000000]', 'c999'])
def test_power_bad_nodeset_is_400(client, hosts):
    assert power(client, hosts).status_code == 400


def test_viewer_can_not_power(client):
    assert power(client, 'c001', user='view').status_code == 403


def test_running_job_holds_its_hosts(client):
    assert power(client, 'c[001-002]').status_code == 202
    response = power(client, 'c002', 'off')
    assert response.status_code == 409
    assert power(client, 'c003', 'off').status_code == 202


@pytest.mark.parametrize('path', ['/api/jobs/{}', '/api/jobs/{}/log'])
@pytest.mark.parametrize('job_id', ['not-a-uuid', '..', 'ABCDEF00-0000-4000-8000-000000000000'])
def test_invalid_job_id_reads_no_file(pack, client, monkeypatch, path, job_id):
    def no_read(*args, **kwargs):
        raise AssertionError('no file must be read')

    monkeypatch.setattr(pack.common, 'read_job', no_read)
    assert client.get(path.format(job_id), headers=basic('op')).status_code == 404


def test_path_traversal_is_404(client):
    assert client.get('/api/jobs/..%2F..%2Fetc%2Fpasswd/log', headers=basic('op')).status_code == 404


def test_console_of_unknown_host_is_404(client):
    """The host name is checked before it is used in a path."""
    assert client.get('/api/hosts/..%2F..%2Fetc%2Fpasswd/console', headers=basic('op')).status_code == 404
    assert client.get('/api/hosts/c999/console', headers=basic('op')).status_code == 404


def test_every_route_has_a_valid_level(pack):
    for rule in pack.app.url_map.iter_rules():
        assert pack.ROUTE_LEVELS.get(rule.endpoint) in pack.webui_auth.LEVELS, rule.rule
