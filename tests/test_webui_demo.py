"""resources/workflow/webui_demo.py: the local demo builds, every pack answers with its demo data."""

import base64
import datetime
import importlib.util
import os
import time

import pytest
from werkzeug.test import Client

from conftest import REPOSITORY

spec = importlib.util.spec_from_file_location('webui_demo', os.path.join(REPOSITORY, 'resources', 'workflow', 'webui_demo.py'))
webui_demo = importlib.util.module_from_spec(spec)
spec.loader.exec_module(webui_demo)


def auth(user):
    return {'Authorization': 'Basic ' + base64.b64encode('{0}:{0}-pw'.format(user).encode()).decode()}


@pytest.fixture
def demo(tmp_path, monkeypatch):
    monkeypatch.chdir(REPOSITORY)
    return Client(webui_demo.build_app(str(tmp_path)))


def test_root_opens_the_cluster_overview(demo):
    response = demo.get('/')
    assert response.status_code == 302
    assert response.headers['Location'].endswith('/webui/cluster/')


@pytest.mark.parametrize('path', ['/webui/cluster/', '/webui/cluster/api-docs', '/webui/supervision/',
                                  '/webui/slurm/', '/webui/operation/', '/webui/operation/hosts/c001'])
def test_pages(demo, path):
    assert demo.get(path, headers=auth('op')).status_code == 200


def test_login_needed(demo):
    assert demo.get('/webui/slurm/').status_code == 401


def test_demo_data(demo):
    supervision = demo.get('/webui/supervision/api/summary', headers=auth('view')).get_json()
    assert supervision['cluster']['text'] == '8 ok, 2 error, 1 maintenance, 1 unknown'
    slurm = demo.get('/webui/slurm/api/hosts', headers=auth('op')).get_json()
    assert slurm['counts'] == {'ok': 6, 'maintenance': 2, 'error': 2, 'unknown': 0}
    operation = demo.get('/webui/operation/api/hosts', headers=auth('op')).get_json()
    assert operation['counts'] == {'on': 8, 'off': 1, 'error': 1, 'unknown': 1}
    c007 = demo.get('/webui/supervision/api/hosts/c007', headers=auth('op')).get_json()
    assert 'forget-host-key c007' in c007['probes']['ssh_error']


@pytest.mark.parametrize('user, expected', [('admin', 202), ('op', 202), ('view', 403), ('gpu', 403), ('vendor', 403)])
def test_users_and_levels(demo, user, expected):
    response = demo.post('/webui/slurm/api/drain', json={'hosts': 'c001', 'reason': 'demo'}, headers=auth(user))
    assert response.status_code == expected


# (user, method, path, body, expected status): inside and outside each demo user's scope
SCOPED = [
    ('gpu', 'post', '/webui/slurm/api/drain', {'hosts': 'gpu[01-02]', 'reason': 'demo'}, 202),
    ('gpu', 'get', '/webui/slurm/api/hosts/c001', None, 403),
    ('gpu', 'post', '/webui/operation/api/power', {'hosts': 'gpu01', 'action': 'reset'}, 403),
    ('vendor', 'post', '/webui/operation/api/power', {'hosts': 'c[001-004]', 'action': 'reset'}, 202),
    ('vendor', 'post', '/webui/operation/api/power', {'hosts': 'c[004-005]', 'action': 'reset'}, 403),
    ('vendor', 'get', '/webui/operation/api/hosts/c001/console', None, 200),
    ('vendor', 'get', '/webui/operation/api/hosts/gpu01/console', None, 403),
    ('vendor', 'get', '/webui/supervision/hosts/c002', None, 200),
    ('vendor', 'post', '/webui/supervision/api/hosts/c002/notes', {'text': 'demo'}, 403),
    ('auditor', 'get', '/webui/cluster/api/access', None, 200),
    ('auditor', 'get', '/webui/slurm/', None, 403),
    ('op', 'get', '/webui/cluster/api/access', None, 403),
]


@pytest.mark.parametrize('user, method, path, body, expected', SCOPED)
def test_demo_users_in_and_out_of_their_scope(demo, user, method, path, body, expected):
    kwargs = {'headers': auth(user)}
    if body is not None:
        kwargs['json'] = body
    assert getattr(demo, method)(path, **kwargs).status_code == expected


def test_demo_access_page_marks_the_expired_binding(demo):
    bindings = demo.get('/webui/cluster/api/access', headers=auth('admin')).get_json()['bindings']
    assert [(b['group'] or 'client ' + b['client'], b['expired']) for b in bindings] == [
        ('hpc-ops', False), ('gpu-team', False), ('hw-vendor', False), ('auditors', False), ('old-contractor', True),
        ('client nightly-drain', False)]


def test_demo_api_token(demo):
    token = {'Authorization': 'Bearer ' + webui_demo.DEMO_TOKEN}
    me = demo.get('/webui/cluster/api/me', headers=token).get_json()
    assert me['user'] == 'token:demo-reader' and me['roles'] == ['auditor']
    assert demo.get('/webui/cluster/api/access', headers=token).status_code == 200
    assert demo.post('/webui/slurm/api/drain', json={'hosts': 'c001', 'reason': 'demo'}, headers=token).status_code == 403
    assert demo.get('/webui/cluster/', headers=token).status_code == 401


# ─── data kept current ──────────────────────────────────────────────────────────

@pytest.fixture
def demo_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(REPOSITORY)
    app = Client(webui_demo.build_app(str(tmp_path)))
    return app, str(tmp_path)


def test_refresh_updates_read_times_only(demo_folder):
    demo, folder = demo_folder
    before_hosts = demo.get('/webui/slurm/api/hosts', headers=auth('op')).get_json()
    before_power = demo.get('/webui/operation/api/hosts', headers=auth('op')).get_json()
    later = time.time() + 3600
    webui_demo.refresh_data(folder, later)
    after_hosts = demo.get('/webui/slurm/api/hosts', headers=auth('op')).get_json()
    after_power = demo.get('/webui/operation/api/hosts', headers=auth('op')).get_json()
    assert after_hosts['as_of'] == int(later)
    assert [(h['host'], h['slurm_state'], h['state']) for h in after_hosts['hosts']] == \
        [(h['host'], h['slurm_state'], h['state']) for h in before_hosts['hosts']]
    assert {h['host']: h['as_of'] for h in after_power['hosts'] if h['as_of'] is not None} == \
        {h['host']: int(later) for h in before_power['hosts'] if h['as_of'] is not None}
    assert [(h['host'], h['power'], h['state']) for h in after_power['hosts']] == \
        [(h['host'], h['power'], h['state']) for h in before_power['hosts']]


def test_refresh_moves_probe_passes(demo_folder):
    demo, folder = demo_folder
    later = time.time() + 7200
    webui_demo.refresh_data(folder, later)
    probes = demo.get('/webui/supervision/api/hosts/c007', headers=auth('op')).get_json()['probes']
    finished = datetime.datetime.fromisoformat(probes['finished']).timestamp()
    assert abs(finished - (later - 10)) < 2
    assert probes['failed'][0] == 'ssh'
    summary = demo.get('/webui/supervision/api/summary', headers=auth('view')).get_json()
    assert summary['cluster']['text'] == '8 ok, 2 error, 1 maintenance, 1 unknown'


def test_refresh_keeps_user_actions(demo_folder):
    demo, folder = demo_folder
    assert demo.post('/webui/supervision/api/hosts/c001/maintenance', json={'reason': 'demo'}, headers=auth('op')).status_code == 200
    assert demo.post('/webui/supervision/api/hosts/c002/notes', json={'text': 'demo note'}, headers=auth('op')).status_code == 200
    job = demo.post('/webui/slurm/api/drain', json={'hosts': 'c003', 'reason': 'demo'}, headers=auth('op')).get_json()['job']
    webui_demo.refresh_data(folder, time.time() + 600)
    assert demo.get('/webui/supervision/api/hosts/c001', headers=auth('op')).get_json()['maintenance']['active'] is True
    events = demo.get('/webui/supervision/api/hosts/c002/events', headers=auth('op')).get_json()['events']
    assert events[-1]['message'] == 'demo note'
    assert demo.get('/webui/slurm/api/jobs/' + job, headers=auth('op')).get_json()['state'] == 'running'


def test_refresh_without_probes(demo_folder):
    demo, folder = demo_folder
    before = demo.get('/webui/supervision/api/hosts/c001', headers=auth('op')).get_json()['probes']['finished']
    webui_demo.refresh_data(folder, time.time() + 600, probes=False)
    assert demo.get('/webui/supervision/api/hosts/c001', headers=auth('op')).get_json()['probes']['finished'] == before


def test_logged_out_page(demo):
    """specs/webui-user-menu: the logged-out page needs no login, holds no cluster data, and its
    Log in link goes back to the cluster overview"""
    response = demo.get('/webui/logged-out')
    assert response.status_code == 200 and response.mimetype == 'text/html'
    page = response.get_data(as_text=True)
    assert 'You are logged out' in page and 'href="cluster/"' in page
    for host in ('c001', 'c007', 'gpu02', 'login1'):
        assert host not in page
