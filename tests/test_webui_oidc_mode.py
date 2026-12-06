"""
Pack daemons on Unix sockets (specs/webui-transport-security) and the identity of each
authentication mode (specs/webui-oidc-login, specs/webui-emergency-access,
specs/pack-input-validation). Apache's part (the identity provider login, the headers it sets and
removes) is checked in the lab (resources/workflow/oidc_lab/).
"""

import logging
import sys

import pytest
import yaml

from conftest import basic, load_pack, role_path, user_entry

PACKS = [
    ('bluebanquise_federator', 'bluebanquise-federator', 'cluster'),
    ('bluebanquise_operation', 'bluebanquise-operation-api', 'operation'),
    ('bluebanquise_slurm', 'bluebanquise-slurm-api', 'slurm'),
    ('bluebanquise_supervision', 'bluebanquise-supervision-api', 'supervision'),
]

NODES = ['c001', 'c002', 'c003', 'c004']


def oidc(user, groups='', via='oidc'):
    """The headers Apache sets in oidc mode."""
    headers = {'X-BlueBanquise-Auth': via}
    if user is not None:
        headers['X-BlueBanquise-User'] = user
        headers['X-BlueBanquise-Groups'] = groups
    return headers


# ─── Unix sockets ───────────────────────────────────────────────────────────────

@pytest.mark.parametrize('role, script, name', PACKS)
def test_main_serves_on_the_unix_socket(role, script, name, monkeypatch, webui_users, tmp_path):
    module = load_pack(role, script)
    settings = {'api_socket': '/run/bluebanquise-webui/{}.sock'.format(name), 'url_prefix': '/webui/' + name,
                'log_level': 'INFO', 'webui_path': str(tmp_path), 'webui_packs': [], 'hosts_file': str(tmp_path / 'h.yml'),
                'user': 'x', 'api_user': 'x', 'auth': 'oidc', 'allowed_origins': []}
    webui_users(module.webui_auth, {'adm': 'admin'})
    if hasattr(module, 'common'):
        monkeypatch.setattr(module.common, 'load_settings', lambda path: settings)
        monkeypatch.setattr(module.common, 'drop_privileges', lambda user: None)
        monkeypatch.setattr(module.common, 'load_hosts', lambda settings: {})
    else:
        monkeypatch.setattr(module, 'read_yaml', lambda path: settings if path.endswith('.yml') and 'h.yml' not in path else {})
    calls = []
    monkeypatch.setattr(module, 'serve', lambda app, **kwargs: calls.append(kwargs))
    monkeypatch.setattr(sys, 'argv', [script, '--settings', '/etc/x.yml'])
    module.main()
    assert calls == [{'unix_socket': '/run/bluebanquise-webui/{}.sock'.format(name), 'unix_socket_perms': '660',
                      'url_prefix': '/webui/' + name}]
    assert module.webui_auth.auth_mode == 'oidc'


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
        'webui_packs': [{'name': 'cluster', 'label': 'Cluster overview'}, {'name': 'slurm', 'label': 'Slurm'}],
    }
    module.app.template_folder = role_path('bluebanquise_slurm', 'files', 'webui', 'templates')
    module.hosts = {}
    module.webui_auth.pack = 'slurm'
    webui_users(module.webui_auth, {'adm': 'admin', 'local-op': 'operator'}, login={'max_failures': 3, 'failure_window': 300})
    webui_access(roles={'slurm-operator': ['cluster.read', 'hosts.read', 'slurm.drain']}, bindings=[
        {'group': 'gpu-team', 'role': 'slurm-operator', 'scope': {'groups': [], 'nodesets': ['c[003-004]']}, 'until': None},
        {'group': 'hpc-ops', 'role': 'operator', 'scope': 'all', 'until': None},
    ])
    return module


def drain(client, hosts, headers):
    return client.post('/api/drain', json={'hosts': hosts, 'reason': 'test'}, headers=headers)


def test_socket_client_is_behind_apache(slurm):
    """Through the socket waitress reports the client as localhost: failures count against the
    address Apache saw (the last X-Forwarded-For entry)."""
    client = slurm.app.test_client()
    environ = {'REMOTE_ADDR': 'localhost'}
    for _ in range(3):
        client.get('/api/summary', headers=dict(basic('adm', 'wrong'), **{'X-Forwarded-For': '6.6.6.6, 10.0.0.5'}), environ_base=environ)
    assert client.get('/api/summary', headers=dict(basic('adm'), **{'X-Forwarded-For': '10.0.0.5'}), environ_base=environ).status_code == 429
    assert client.get('/api/summary', headers=dict(basic('adm'), **{'X-Forwarded-For': '10.0.0.6'}), environ_base=environ).status_code == 200


# ─── oidc mode ──────────────────────────────────────────────────────────────────

def test_local_mode_ignores_identity_headers(slurm):
    client = slurm.app.test_client()
    response = client.get('/api/hosts', headers=oidc('mallory', 'hpc-ops'))
    assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_identity_from_the_identity_provider(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    assert drain(client, 'c[003-004]', oidc('alice', 'gpu-team')).status_code == 202
    refused = drain(client, 'c001', oidc('alice', 'gpu-team'))
    assert refused.status_code == 403 and 'does not cover c001' in refused.get_json()['error']
    # Groups with spaces around the commas, and several groups
    assert drain(client, 'c001', oidc('bob', ' gpu-team , hpc-ops ')).status_code == 202
    # Not in any bound group: logged in, without permission
    assert client.get('/api/summary', headers=oidc('carol', 'interns')).status_code == 403


def test_identity_provider_user_has_no_password_check(slurm):
    """No password is read: a name of the identity provider equal to a local user's gets only the
    groups the identity provider gives."""
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    response = client.get('/api/hosts', headers=oidc('adm', ''))
    assert response.status_code == 403


@pytest.mark.parametrize('headers', [
    {},
    {'X-BlueBanquise-Auth': 'other'},
    {'X-BlueBanquise-User': 'adm', 'X-BlueBanquise-Groups': 'hpc-ops'},
    {'X-BlueBanquise-Auth': 'oidc', 'X-BlueBanquise-User': '', 'X-BlueBanquise-Groups': 'hpc-ops'},
    {'X-BlueBanquise-Auth': 'oidc', 'X-BlueBanquise-User': '(null)'},
])
def test_no_identity_from_apache_is_401_without_login_window(slurm, headers):
    slurm.webui_auth.auth_mode = 'oidc'
    response = slurm.app.test_client().get('/api/summary', headers=headers)
    assert response.status_code == 401 and 'WWW-Authenticate' not in response.headers


def test_basic_credentials_ignored_on_the_normal_address(slurm):
    """A local user's password sent to the normal address in oidc mode is never checked."""
    slurm.webui_auth.auth_mode = 'oidc'
    response = slurm.app.test_client().get('/api/summary', headers=basic('adm'))
    assert response.status_code == 401 and 'WWW-Authenticate' not in response.headers


def test_pages_get_the_mode_of_the_request(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    page = client.get('/', headers=oidc('bob', 'hpc-ops')).get_data(as_text=True)
    assert 'data-auth="oidc"' in page
    page = client.get('/', headers=dict(basic('adm'), **{'X-BlueBanquise-Auth': 'local'})).get_data(as_text=True)
    assert 'data-auth="local"' in page


# ─── emergency listener ─────────────────────────────────────────────────────────

def emergency(user, password=None):
    return dict(basic(user, password), **{'X-BlueBanquise-Auth': 'local'})


def test_emergency_listener_uses_local_users(slurm, caplog):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    with caplog.at_level(logging.WARNING):
        assert drain(client, 'c001', emergency('local-op')).status_code == 202
        assert drain(client, 'c002', emergency('local-op')).status_code == 202
    warnings = [r.getMessage() for r in caplog.records if 'Emergency login' in r.getMessage()]
    assert warnings == ["Emergency login: local user 'local-op' on the emergency listener (oidc mode)"]
    # A wrong password: 401 with the login window, as in local mode
    response = client.get('/api/summary', headers=emergency('local-op', 'wrong'))
    assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_emergency_warning_again_after_the_interval(slurm, caplog, monkeypatch):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    now = [1000.0]
    monkeypatch.setattr(slurm.webui_auth.time, 'monotonic', lambda: now[0])
    with caplog.at_level(logging.WARNING):
        client.get('/api/summary', headers=emergency('adm'))
        now[0] += slurm.webui_auth.EMERGENCY_WARNING_INTERVAL + 1
        client.get('/api/summary', headers=emergency('adm'))
    assert len([r for r in caplog.records if 'Emergency login' in r.getMessage()]) == 2


def test_emergency_failures_are_throttled(slurm):
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    for _ in range(3):
        client.get('/api/summary', headers=emergency('adm', 'wrong'))
    assert client.get('/api/summary', headers=emergency('adm')).status_code == 429


def test_identity_provider_users_not_on_the_emergency_listener(slurm):
    """The emergency listener asks for a local password: identity headers there are ignored."""
    slurm.webui_auth.auth_mode = 'oidc'
    headers = {'X-BlueBanquise-Auth': 'local', 'X-BlueBanquise-User': 'bob', 'X-BlueBanquise-Groups': 'hpc-ops'}
    assert slurm.app.test_client().get('/api/summary', headers=headers).status_code == 401


def test_unknown_mode_falls_back_to_local(slurm, caplog):
    with caplog.at_level(logging.ERROR):
        slurm.webui_auth.start('slurm', [], 'saml')
    assert slurm.webui_auth.auth_mode == 'local'
    assert "Authentication mode 'saml' is not one of local, oidc" in caplog.text


def test_users_with_groups_only_as_emergency_accounts(slurm, webui_users):
    """A local user with groups only works on the emergency listener too."""
    webui_users(slurm.webui_auth, {'g': user_entry('g', None, groups=['gpu-team'])})
    slurm.webui_auth.auth_mode = 'oidc'
    client = slurm.app.test_client()
    assert drain(client, 'c003', emergency('g')).status_code == 202
    assert drain(client, 'c001', emergency('g')).status_code == 403
