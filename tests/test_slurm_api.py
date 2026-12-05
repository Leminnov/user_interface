"""bluebanquise-slurm-api: nodesets, drain reasons, levels and running jobs
(specs/pack-input-validation)."""

import pytest
import yaml

from conftest import audit_lines, basic, load_pack

NODES = ['c001', 'c002', 'c003', 'c004', 'login1']


@pytest.fixture
def pack(tmp_path):
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
    nodes = {}
    for name in NODES:
        nodes[name] = {'state': 'idle', 'reason': '', 'reason_time': '', 'partitions': ['all']}
    (tmp_path / 'state.yml').write_text(yaml.safe_dump({
        'as_of': 1794746670, 'error': None, 'nodes': nodes,
        'cpus': {'allocated': 0, 'idle': 8, 'other': 0, 'total': 8}, 'jobs': {'running': 0, 'pending': 0},
    }))
    module.settings = {
        'state_file': str(tmp_path / 'state.yml'),
        'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'),
        'refresh_interval': 30,
        'version': 'test',
    }
    module.hosts = {}
    module.webui_auth.pack = 'slurm'
    return module


@pytest.fixture
def client(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer', 'op': 'operator'})
    return pack.app.test_client()


def drain(client, hosts, reason='maintenance', user='op'):
    return client.post('/api/drain', json={'hosts': hosts, 'reason': reason}, headers=basic(user))


# ─── nodeset_size ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize('text, size', [
    ('c001', 1),
    ('c001,login1', 2),
    ('c[001-004]', 4),
    ('c[001-004],login1', 5),
    ('c[1-2,5]', 3),
    ('r[1-2]c[1-3]', 6),
    ('c[1-100000000]', 100000000),
])
def test_nodeset_size(pack, text, size):
    assert pack.nodeset_size(text) == size


@pytest.mark.parametrize('text', ['c[a-b]', 'c[1-2-3]', 'c[-4]', 'c[1-]'])
def test_nodeset_size_invalid(pack, text):
    assert pack.nodeset_size(text) is None


# ─── nodeset_field ──────────────────────────────────────────────────────────────

@pytest.mark.parametrize('hosts', ['@compute', 'c*', 'c001 c002', 'c001;id', '', '   ', None, 42, 'c' * 1001])
def test_nodeset_field_refuses_bad_text(pack, hosts):
    nodeset, message = pack.nodeset_field({'hosts': hosts}, {name: {} for name in NODES})
    assert nodeset is None
    assert message


def test_huge_range_is_refused_before_expansion(pack, monkeypatch):
    def no_expansion(*args, **kwargs):
        raise AssertionError('NodeSet must not be called')

    monkeypatch.setattr(pack, 'NodeSet', no_expansion)
    nodeset, message = pack.nodeset_field({'hosts': 'c[1-100000000]'}, {name: {} for name in NODES})
    assert nodeset is None
    assert '100000000' in message


def test_unknown_node_is_named(pack):
    nodeset, message = pack.nodeset_field({'hosts': 'c[003-006]'}, {name: {} for name in NODES})
    assert nodeset is None
    assert 'c[005-006]' in message


def test_known_nodeset(pack):
    nodeset, message = pack.nodeset_field({'hosts': ' c[001-002],login1 '}, {name: {} for name in NODES})
    assert message is None
    assert str(nodeset) == 'c[001-002],login1'


# ─── drain and resume ───────────────────────────────────────────────────────────

def test_drain_writes_a_request(pack, client, capsys):
    response = drain(client, 'c[001-002]')
    assert response.status_code == 202
    job = response.get_json()['job']
    request = yaml.safe_load(open(pack.common.request_file(pack.settings, job)))
    assert request['action'] == 'drain'
    assert request['hosts'] == 'c[001-002]'
    assert request['reason'] == 'maintenance'
    assert request['by'] == 'op'
    lines = audit_lines(capsys.readouterr().out)
    assert len(lines) == 1 and 'result="ok"' in lines[0]


@pytest.mark.parametrize('hosts', ['@compute', 'c[1-100000000]', 'c999'])
def test_drain_bad_nodeset_is_400(client, hosts):
    assert drain(client, hosts).status_code == 400


@pytest.mark.parametrize('reason', [
    None, '', '   ', '--help', '-x', 'line one\nline two', 'tab\there', 'bell\x07',
    'separator\u2028here', 'paragraph\u2029here', 42,
])
def test_drain_bad_reason_is_400(client, reason):
    response = drain(client, 'c001', reason)
    assert response.status_code == 400
    assert 'reason' in response.get_json()['error'].lower()


def test_drain_reason_length_counts_the_user_prefix(pack, client):
    # Slurm gets "[op] <reason>": 200 characters in total
    limit = pack.common.MAX_REASON - len('[op] ')
    assert drain(client, 'c001', 'x' * limit).status_code == 202
    assert drain(client, 'c002', 'x' * (limit + 1)).status_code == 400


def test_drain_accepts_french_narrow_no_break_space(client):
    assert drain(client, 'c001', 'panne\u202f: disque').status_code == 202


def test_viewer_can_not_drain_or_resume(client):
    assert drain(client, 'c001', user='view').status_code == 403
    assert client.post('/api/resume', json={'hosts': 'c001'}, headers=basic('view')).status_code == 403


def test_running_job_holds_its_nodes(client, capsys):
    assert drain(client, 'c[001-002]').status_code == 202
    response = client.post('/api/resume', json={'hosts': 'c[002-003]'}, headers=basic('op'))
    assert response.status_code == 409
    assert 'c002' in response.get_json()['error']
    assert 'c003' not in response.get_json()['error']
    lines = audit_lines(capsys.readouterr().out)
    assert 'result="failed"' in lines[-1]
    # Other nodes are free
    assert client.post('/api/resume', json={'hosts': 'c003'}, headers=basic('op')).status_code == 202


def test_body_must_be_an_object(client):
    response = client.post('/api/drain', json=['c001'], headers=basic('op'))
    assert response.status_code == 400


# ─── jobs ───────────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('job_id', ['not-a-uuid', '..', 'ABCDEF00-0000-4000-8000-000000000000'])
def test_invalid_job_id_reads_no_file(pack, client, monkeypatch, job_id):
    def no_read(*args, **kwargs):
        raise AssertionError('no file must be read')

    monkeypatch.setattr(pack.common, 'read_job', no_read)
    assert client.get('/api/jobs/' + job_id, headers=basic('op')).status_code == 404


def test_path_traversal_is_404(client):
    assert client.get('/api/jobs/..%2F..%2Fetc%2Fpasswd', headers=basic('op')).status_code == 404
