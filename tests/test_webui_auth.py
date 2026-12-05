"""
webui_auth.py: users, levels, JSON writes and audit lines (specs/pack-input-validation).

The four copies of webui_auth.py are identical (resources/workflow/check_duplicated_files.py), so
they are tested through one pack, the Slurm one, with its real before_request chain.
"""

import json

import pytest

from conftest import audit_lines, basic, load_pack, user_entry


@pytest.fixture
def pack(tmp_path):
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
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
    webui_users(pack.webui_auth, {'view': 'viewer', 'op': 'operator', 'adm': 'admin'})
    return pack.app.test_client()


# ─── authentication ─────────────────────────────────────────────────────────────

def assert_login_required(response):
    assert response.status_code == 401
    assert response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_no_credentials(client):
    assert_login_required(client.get('/api/summary'))


def test_no_credentials_even_from_localhost(client):
    assert_login_required(client.get('/api/summary', environ_base={'REMOTE_ADDR': '127.0.0.1'}))


def test_unknown_user(client):
    assert_login_required(client.get('/api/summary', headers=basic('nobody')))


def test_wrong_password(client):
    assert_login_required(client.get('/api/summary', headers=basic('view', 'wrong')))


def test_unknown_user_still_checks_a_hash(pack, client, monkeypatch):
    """Same work for an unknown user as for a known one: timing does not reveal user names."""
    checked = []
    real = pack.webui_auth.check_password_hash
    monkeypatch.setattr(pack.webui_auth, 'check_password_hash',
                        lambda password_hash, password: checked.append(password_hash) or real(password_hash, password))
    client.get('/api/summary', headers=basic('nobody'))
    assert checked == [pack.webui_auth.UNKNOWN_USER_HASH]


def test_good_credentials(client):
    assert client.get('/api/summary', headers=basic('view')).status_code == 200


# ─── users files ────────────────────────────────────────────────────────────────

def test_users_d_cannot_replace_a_users_yml_user(pack, webui_users):
    webui_users(pack.webui_auth, {'adm': 'admin'},
                users_d={'service.yml': {'adm': user_entry('adm', 'viewer', 'stolen'), 'svc': 'viewer'}})
    users = pack.webui_auth.load_users()
    assert users['adm']['role'] == 'admin'
    assert 'svc' in users
    client = pack.app.test_client()
    assert client.get('/api/summary', headers=basic('adm', 'stolen')).status_code == 401
    assert client.get('/api/summary', headers=basic('adm')).status_code == 200


@pytest.mark.parametrize('entry', [
    {'password_hash': 'irrelevant', 'role': 'root'},
    {'role': 'admin'},
    {'password_hash': '', 'role': 'admin'},
    'not a mapping',
])
def test_invalid_user_entries_are_ignored(pack, webui_users, entry):
    webui_users(pack.webui_auth, {'bad': entry, 'view': 'viewer'})
    assert set(pack.webui_auth.load_users()) == {'view'}


def test_invalid_role_can_not_log_in(pack, webui_users):
    webui_users(pack.webui_auth, {'boss': user_entry('boss', 'root')})
    assert pack.app.test_client().get('/api/summary', headers=basic('boss')).status_code == 401


def test_users_file_change_is_seen_without_restart(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer'})
    client = pack.app.test_client()
    assert client.get('/api/summary', headers=basic('late')).status_code == 401
    webui_users(pack.webui_auth, {'view': 'viewer', 'late': 'viewer'})
    assert client.get('/api/summary', headers=basic('late')).status_code == 200


# ─── levels and JSON writes ─────────────────────────────────────────────────────

def test_viewer_can_not_drain(client, capsys):
    response = client.post('/api/drain', json={'hosts': 'c001', 'reason': 'x'}, headers=basic('view'))
    assert response.status_code == 403
    lines = audit_lines(capsys.readouterr().out)
    assert len(lines) == 1
    assert 'result="refused"' in lines[0]
    assert 'user="view"' in lines[0]


def test_route_without_level_is_refused_to_admin(pack, webui_users, capsys):
    @pack.app.route('/api/unlisted', methods=['GET'])
    def unlisted():
        return 'should never be served'

    webui_users(pack.webui_auth, {'adm': 'admin'})
    response = pack.app.test_client().get('/api/unlisted', headers=basic('adm'))
    assert response.status_code == 403
    assert 'no valid access level' in response.get_json()['error']


def test_every_route_has_a_valid_level(pack):
    for rule in pack.app.url_map.iter_rules():
        assert pack.ROUTE_LEVELS.get(rule.endpoint) in pack.webui_auth.LEVELS, rule.rule


def test_form_post_is_refused(client, capsys):
    response = client.post('/api/drain', data={'hosts': 'c001', 'reason': 'x'}, headers=basic('adm'))
    assert response.status_code == 415
    lines = audit_lines(capsys.readouterr().out)
    assert len(lines) == 1 and 'result="refused"' in lines[0]


def test_form_post_needs_authentication_first(client):
    assert_login_required(client.post('/api/drain', data={'hosts': 'c001'}))


# ─── audit lines ────────────────────────────────────────────────────────────────

def audit_in_request(pack, message, user='op'):
    with pack.app.test_request_context('/api/drain', method='POST', json={}):
        pack.webui_auth.g.user = {'name': user, 'role': 'operator'}
        pack.webui_auth.audit('drain', 'c001', 'ok', message)


def test_audit_line_can_not_be_forged(pack, capsys):
    audit_in_request(pack, 'done\nAUDIT user="admin" action="everything"')
    out = capsys.readouterr().out
    assert out.count('\n') == 1
    assert len(audit_lines(out)) == 1
    assert '\\nAUDIT user=\\"admin\\"' in out


def test_audit_values_are_json(pack, capsys):
    audit_in_request(pack, 'reason "quoted"', user='j"doe')
    line = audit_lines(capsys.readouterr().out)[0]
    assert 'user=' + json.dumps('j"doe') in line
    assert 'message=' + json.dumps('reason "quoted"') in line


def test_audit_line_is_cut(pack, capsys):
    audit_in_request(pack, 'x' * 20000)
    line = audit_lines(capsys.readouterr().out)[0]
    assert line.endswith('... (cut)')
    assert len(line) == pack.webui_auth.MAX_AUDIT_LINE + len('... (cut)')
