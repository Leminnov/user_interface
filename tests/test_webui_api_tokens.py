"""
API tokens (specs/webui-api-tokens) and client bindings (specs/webui-authorization): local tokens
in local mode, identity provider tokens checked by Apache in oidc mode (Apache's part is checked in
the OIDC lab).
"""

import datetime
import os
import re
import subprocess
import sys

import pytest
import yaml

from conftest import audit_lines, basic, load_module, load_pack, role_path, user_entry

NODES = ['c001', 'c002', 'c003', 'c004']

# Fixed tokens of the tests: bbt_<name>_<43 characters>
READER = 'bbt_backup_' + 'r' * 43
DRAINER = 'bbt_drainer_' + 'd' * 43
OLD = 'bbt_old_' + 'o' * 43


@pytest.fixture
def slurm(tmp_path, webui_users, webui_access):
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
    nodes = {name: {'state': 'idle', 'reason': '', 'reason_time': '', 'partitions': ['all']} for name in NODES}
    (tmp_path / 'state.yml').write_text(yaml.safe_dump({
        'as_of': 1794746670, 'error': None, 'nodes': nodes,
        'cpus': {'allocated': 0, 'idle': 8, 'other': 0, 'total': 8}, 'jobs': {'running': 0, 'pending': 0}}))
    module.settings = {
        'state_file': str(tmp_path / 'state.yml'), 'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'), 'refresh_interval': 30, 'version': 'test',
        'webui_path': role_path('bluebanquise_slurm', 'files', 'webui'),
        'webui_packs': [{'name': 'slurm', 'label': 'Slurm'}],
    }
    module.app.template_folder = role_path('bluebanquise_slurm', 'files', 'webui', 'templates')
    module.hosts = {}
    module.webui_auth.pack = 'slurm'
    auth = module.webui_auth
    module.write_users = lambda tokens: webui_users(auth, {'adm': 'admin', 'drainer': user_entry('drainer', None, groups=['interns'])},
                                                    login={'max_failures': 3, 'failure_window': 300}, tokens=tokens)
    module.write_users({
        'backup': {'token_hash': auth.token_hash(READER), 'groups': ['readers']},
        'drainer': {'token_hash': auth.token_hash(DRAINER), 'groups': []},
        'old': {'token_hash': auth.token_hash(OLD), 'groups': ['readers'], 'until': '2026-01-31'},
    })
    webui_access(roles={'slurm-operator': ['cluster.read', 'hosts.read', 'slurm.drain']}, bindings=[
        {'group': 'readers', 'role': 'viewer', 'scope': 'all', 'until': None},
        {'client': 'drainer', 'role': 'slurm-operator', 'scope': {'groups': [], 'nodesets': ['c[003-004]']}, 'until': None},
        {'client': 'nightly-drain', 'role': 'slurm-operator', 'scope': 'all', 'until': None},
    ])
    return module


def bearer(token):
    return {'Authorization': 'Bearer ' + token}


def drain(client, hosts, headers):
    return client.post('/api/drain', json={'hosts': hosts, 'reason': 'test'}, headers=headers)


# ─── local tokens ───────────────────────────────────────────────────────────────

def test_local_token_gets_the_access_of_its_groups(slurm):
    client = slurm.app.test_client()
    assert client.get('/api/summary', headers=bearer(READER)).status_code == 200
    assert drain(client, 'c001', bearer(READER)).status_code == 403


def test_local_token_with_a_client_binding_is_audited_by_name(slurm, capsys):
    client = slurm.app.test_client()
    assert drain(client, 'c003', bearer(DRAINER)).status_code == 202
    refused = drain(client, 'c001', bearer(DRAINER))
    assert refused.status_code == 403 and 'does not cover c001' in refused.get_json()['error']
    lines = audit_lines(capsys.readouterr().out)
    assert lines[0].startswith('AUDIT user="token:drainer"') and 'result="ok"' in lines[0]


def test_client_binding_never_matches_a_person(slurm):
    """Local user drainer (Basic) gets nothing from the client binding of the token drainer."""
    client = slurm.app.test_client()
    assert drain(client, 'c003', basic('drainer')).status_code == 403


def test_token_only_on_api_routes(slurm):
    response = slurm.app.test_client().get('/', headers=bearer(READER))
    assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Bearer realm="BlueBanquise"'
    assert slurm.app.test_client().get('/static/bluebanquise-webui.css', headers=bearer(READER)).status_code == 401


@pytest.mark.parametrize('token', [
    'bbt_backup_' + 'x' * 43,          # wrong secret
    'bbt_nobody_' + 'r' * 43,          # unknown name
    'bbt_backup',                      # malformed
    'r' * 43,                          # no prefix
    OLD,                               # past its last day
])
def test_wrong_tokens_get_401_without_login_window(slurm, token):
    response = slurm.app.test_client().get('/api/summary', headers=bearer(token))
    assert response.status_code == 401
    assert response.headers['WWW-Authenticate'] == 'Bearer realm="BlueBanquise"'


def test_token_works_until_the_end_of_its_last_day(slurm, monkeypatch):
    monkeypatch.setattr(slurm.webui_auth, 'today', lambda: datetime.date(2026, 1, 31))
    assert slurm.app.test_client().get('/api/summary', headers=bearer(OLD)).status_code == 200


def test_wrong_tokens_are_throttled(slurm):
    client = slurm.app.test_client()
    for _ in range(3):
        client.get('/api/summary', headers=bearer('bbt_backup_' + 'x' * 43))
    assert client.get('/api/summary', headers=bearer(READER)).status_code == 429


def test_tokens_compared_in_constant_time(slurm, monkeypatch):
    calls = []
    real = slurm.webui_auth.hmac.compare_digest
    monkeypatch.setattr(slurm.webui_auth.hmac, 'compare_digest', lambda a, b: calls.append(1) or real(a, b))
    client = slurm.app.test_client()
    client.get('/api/summary', headers=bearer(READER))
    client.get('/api/summary', headers=bearer('bbt_nobody_' + 'r' * 43))
    assert len(calls) == 2


def test_removed_token_is_refused_at_once(slurm):
    client = slurm.app.test_client()
    assert client.get('/api/summary', headers=bearer(READER)).status_code == 200
    slurm.write_users({'drainer': {'token_hash': slurm.webui_auth.token_hash(DRAINER), 'groups': []}})
    assert client.get('/api/summary', headers=bearer(READER)).status_code == 401


@pytest.mark.parametrize('entry', [
    {'token_hash': 'md5:abc', 'groups': []},
    {'token_hash': 'sha256:' + '0' * 64, 'groups': 'readers'},
    {'token_hash': 'sha256:' + '0' * 64, 'groups': [], 'until': 'soon'},
])
def test_invalid_token_entries_are_ignored(slurm, entry, caplog):
    slurm.write_users({'bad': entry})
    access = slurm.webui_auth.load_access_now()
    assert access['tokens'] == {}
    assert 'token' in caplog.text and 'ignored' in caplog.text


def test_tokens_not_accepted_on_the_emergency_listener(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    headers = dict(bearer(READER), **{'X-BlueBanquise-Auth': 'local'})
    response = slurm.app.test_client().get('/api/summary', headers=headers)
    assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_my_access_of_a_token(slurm):
    with slurm.app.test_request_context('/api/hosts', headers=bearer(DRAINER)):
        assert slurm.webui_auth.check_request(slurm.ROUTE_PERMISSIONS) is None
        me = slurm.webui_auth.my_access()
    assert me['user'] == 'token:drainer' and me['roles'] == ['slurm-operator']
    assert me['bindings'][0]['client'] == 'drainer' and me['bindings'][0]['group'] is None


# ─── identity provider tokens (oidc mode) ───────────────────────────────────────

def idp_token(client=None, user=None, groups=''):
    headers = {'X-BlueBanquise-Auth': 'token', 'X-BlueBanquise-Groups': groups}
    if client is not None:
        headers['X-BlueBanquise-Client'] = client
    if user is not None:
        headers['X-BlueBanquise-User'] = user
    return headers


def test_identity_provider_client_with_a_client_binding(slurm, capsys):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    assert drain(client, 'c001', idp_token('nightly-drain')).status_code == 202
    assert audit_lines(capsys.readouterr().out)[0].startswith('AUDIT user="client:nightly-drain"')
    assert drain(client, 'c001', idp_token('other-client')).status_code == 403


def test_identity_provider_token_groups_and_user_name(slurm, capsys):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    assert client.get('/api/summary', headers=idp_token('cli', user='alice', groups='readers')).status_code == 200
    assert drain(client, 'c001', idp_token('cli', user='alice', groups='readers')).status_code == 403
    assert audit_lines(capsys.readouterr().out)[0].startswith('AUDIT user="alice"')


def test_identity_provider_session_never_gets_a_client_binding(slurm):
    """A person whose user name equals a bound client gets nothing from it."""
    slurm.webui_auth.auth_mode = 'oidc'
    headers = {'X-BlueBanquise-Auth': 'oidc', 'X-BlueBanquise-User': 'nightly-drain', 'X-BlueBanquise-Groups': ''}
    assert drain(slurm.app.test_client(), 'c001', headers).status_code == 403


def test_identity_provider_token_only_on_api_routes(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    response = slurm.app.test_client().get('/', headers=idp_token('nightly-drain'))
    assert response.status_code == 401


def test_identity_provider_token_without_identity(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    assert slurm.app.test_client().get('/api/summary', headers=idp_token(None, None, 'readers')).status_code == 401


def test_bearer_without_apache_in_oidc_mode(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    assert slurm.app.test_client().get('/api/summary', headers=bearer(READER)).status_code == 401


# ─── helper ─────────────────────────────────────────────────────────────────────

def test_new_token_helper():
    path = role_path('bluebanquise_slurm', 'files', 'lib', 'webui_auth.py')
    out = subprocess.run([sys.executable, path, 'token', 'backup'], capture_output=True, text=True,
                         env=dict(os.environ, PYTHONPATH=os.path.dirname(path))).stdout
    token = re.search(r'Token .*: (\S+)', out).group(1)
    digest = re.search(r'token_hash .*: (\S+)', out).group(1)
    auth = load_module('bluebanquise_slurm', 'files/lib/webui_auth.py', 'webui_auth_helper')
    assert auth.TOKEN_FORMAT.match(token).group(1) == 'backup'
    assert digest == auth.token_hash(token)
    bad = subprocess.run([sys.executable, path, 'token', 'with space'], capture_output=True, text=True)
    assert bad.returncode == 1
