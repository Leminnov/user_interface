"""
webui_auth.py: failed logins throttling and logout (specs/webui-login-protection). Tested through
the Slurm pack, as test_webui_auth.py (the four copies are identical).
"""

import logging

import pytest

from conftest import basic, load_pack, user_entry

APACHE = {'REMOTE_ADDR': '127.0.0.1'}


@pytest.fixture
def pack(tmp_path):
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    module.settings = {'state_file': str(tmp_path / 'state.yml'), 'refresh_interval': 30, 'version': 'test'}
    module.hosts = {}
    module.webui_auth.pack = 'slurm'
    return module


@pytest.fixture
def clock(pack, monkeypatch):
    """Controlled time of webui_auth: clock['now'] = ..."""
    clock = {'now': 1000.0}
    monkeypatch.setattr(pack.webui_auth.time, 'monotonic', lambda: clock['now'])
    return clock


@pytest.fixture
def client(pack, webui_users, clock):
    webui_users(pack.webui_auth, {'view': 'viewer', 'adm': 'admin'}, login={'max_failures': 3, 'failure_window': 60})
    return pack.app.test_client()


def get(client, user, password=None, client_ip='192.0.2.10', **headers):
    """GET through Apache: the client address is in X-Forwarded-For."""
    all_headers = dict(basic(user, password), **headers)
    all_headers.setdefault('X-Forwarded-For', client_ip)
    return client.get('/api/summary', headers=all_headers, environ_base=APACHE)


def fail(client, times, client_ip='192.0.2.10', user='adm'):
    for _ in range(times):
        assert get(client, user, 'wrong', client_ip).status_code == 401


# ─── settings ───────────────────────────────────────────────────────────────────

def test_default_settings(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer'})
    assert pack.webui_auth.login_settings() == {'max_failures': 10, 'failure_window': 300}


def test_settings_from_users_yml(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer'}, login={'max_failures': 5, 'failure_window': 600})
    assert pack.webui_auth.login_settings() == {'max_failures': 5, 'failure_window': 600}


@pytest.mark.parametrize('login', [{'max_failures': 0}, {'max_failures': '5'}, {'max_failures': True}, {'failure_window': -1}, 'often'])
def test_invalid_settings_fall_back_to_defaults(pack, webui_users, login, caplog):
    webui_users(pack.webui_auth, {'view': 'viewer'}, login=login)
    with caplog.at_level(logging.ERROR):
        assert pack.webui_auth.login_settings() == {'max_failures': 10, 'failure_window': 300}
    assert 'login' in caplog.text


def test_users_d_can_not_set_login(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer'}, extra_d={'svc.yml': {'login': {'max_failures': 1000}, 'users': {}}})
    assert pack.webui_auth.login_settings()['max_failures'] == 10


def test_settings_change_without_restart(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer'}, login={'max_failures': 10, 'failure_window': 300})
    assert pack.webui_auth.login_settings()['max_failures'] == 10
    webui_users(pack.webui_auth, {'view': 'viewer'}, login={'max_failures': 5, 'failure_window': 300})
    assert pack.webui_auth.login_settings()['max_failures'] == 5


@pytest.mark.parametrize('users_d', [False, True])
def test_logout_user_name_is_reserved(pack, webui_users, users_d):
    if users_d:
        webui_users(pack.webui_auth, {'view': 'viewer'}, users_d={'svc.yml': {'logout': 'admin'}})
    else:
        webui_users(pack.webui_auth, {'view': 'viewer', 'logout': user_entry('logout', 'admin')})
    assert 'logout' not in pack.webui_auth.load_users()
    response = pack.app.test_client().get('/api/summary', headers=basic('logout'))
    assert response.status_code == 401


# ─── client address ─────────────────────────────────────────────────────────────

def address(pack, environ, forwarded=None):
    headers = {} if forwarded is None else {'X-Forwarded-For': forwarded}
    with pack.app.test_request_context('/api/summary', headers=headers, environ_base=environ):
        return pack.webui_auth.client_address()


def test_address_behind_apache_is_the_last_forwarded_entry(pack):
    assert address(pack, APACHE, '1.2.3.4, 192.0.2.10') == '192.0.2.10'
    assert address(pack, {'REMOTE_ADDR': '::1'}, '192.0.2.11') == '192.0.2.11'


def test_forwarded_header_ignored_when_not_from_loopback(pack):
    assert address(pack, {'REMOTE_ADDR': '198.51.100.7'}, '1.2.3.4') == '198.51.100.7'


def test_direct_local_request_without_header(pack):
    assert address(pack, APACHE) == '127.0.0.1'


def test_tracked_addresses_are_capped(pack, webui_users, monkeypatch, clock):
    webui_users(pack.webui_auth, {'adm': 'admin'})
    monkeypatch.setattr(pack.webui_auth, 'MAX_TRACKED_ADDRESSES', 3)
    settings = pack.webui_auth.login_settings()
    for number in range(5):
        pack.webui_auth.record_failure('192.0.2.{}'.format(number), 'adm', settings)
    assert list(pack.webui_auth.failures) == ['192.0.2.2', '192.0.2.3', '192.0.2.4']


# ─── throttling ─────────────────────────────────────────────────────────────────

def test_throttled_after_max_failures_without_password_check(pack, client, monkeypatch):
    fail(client, 3)
    checked = []
    monkeypatch.setattr(pack.webui_auth, 'check_password_hash', lambda *args: checked.append(args) or True)
    response = get(client, 'adm')
    assert response.status_code == 429
    assert response.headers['Retry-After'] == '60'
    assert checked == []


def test_spoofed_forwarded_entry_does_not_escape(client):
    fail(client, 3)
    # Apache appends the real address after whatever the client wrote
    assert get(client, 'adm', client_ip='203.0.113.99, 192.0.2.10').status_code == 429


def test_window_expires(client, clock):
    fail(client, 3)
    clock['now'] += 30
    response = get(client, 'adm')
    assert response.status_code == 429
    assert response.headers['Retry-After'] == '30'
    clock['now'] += 30
    assert get(client, 'adm').status_code == 200


def test_old_failures_do_not_count(client, clock):
    fail(client, 2)
    clock['now'] += 61
    fail(client, 2)
    assert get(client, 'adm').status_code == 200


def test_other_addresses_unaffected(client):
    fail(client, 3, client_ip='192.0.2.10')
    assert get(client, 'adm', client_ip='192.0.2.20').status_code == 200


def test_no_user_lockout(client):
    """Many addresses failing for adm never lock adm itself."""
    for number in range(20):
        fail(client, 3, client_ip='198.51.100.{}'.format(number))
    assert get(client, 'adm', client_ip='192.0.2.30').status_code == 200


def test_success_does_not_reset_failures(client):
    fail(client, 2)
    assert get(client, 'adm').status_code == 200
    fail(client, 1)
    assert get(client, 'adm').status_code == 429


def test_request_without_credentials_is_not_a_failure(client):
    for _ in range(10):
        response = client.get('/api/summary', headers={'X-Forwarded-For': '192.0.2.10'}, environ_base=APACHE)
        assert response.status_code == 401
    assert get(client, 'adm').status_code == 200


def test_throttle_logged_once(client, caplog):
    with caplog.at_level(logging.WARNING):
        fail(client, 3, user='adm')
        fail_once_more = get(client, 'view', 'wrong')
    assert fail_once_more.status_code == 429
    throttle_lines = [record.getMessage() for record in caplog.records if 'throttled' in record.getMessage()]
    assert len(throttle_lines) == 1
    assert '192.0.2.10' in throttle_lines[0] and "'adm'" in throttle_lines[0]
    failure_lines = [record.getMessage() for record in caplog.records if 'Authentication failed' in record.getMessage()]
    assert len(failure_lines) == 3 and all('192.0.2.10' in line for line in failure_lines)


# ─── logout ─────────────────────────────────────────────────────────────────────

def test_logout_button_answer(client):
    """200, so the browser keeps the logout credentials instead of the real ones. No data."""
    response = get(client, 'logout', 'any', **{'X-BlueBanquise-Logout': '1'})
    assert response.status_code == 200
    assert response.get_json() == {'message': 'Logged out'}
    assert 'WWW-Authenticate' not in response.headers


def test_next_page_after_logout_asks_for_login(client):
    response = get(client, 'logout', 'logout')
    assert response.status_code == 401
    assert response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_logouts_are_not_failures(client):
    for _ in range(20):
        get(client, 'logout', 'logout', **{'X-BlueBanquise-Logout': '1'})
        get(client, 'logout', 'logout')
    assert get(client, 'adm').status_code == 200


def test_logout_even_when_throttled(client):
    fail(client, 3)
    response = get(client, 'logout', 'logout', **{'X-BlueBanquise-Logout': '1'})
    assert response.status_code == 200
