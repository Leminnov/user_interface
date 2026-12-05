"""resources/workflow/webui_demo.py: the local demo builds, every pack answers with its demo data."""

import base64
import importlib.util
import os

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


@pytest.mark.parametrize('user, expected', [('admin', 202), ('op', 202), ('view', 403)])
def test_users_and_levels(demo, user, expected):
    response = demo.post('/webui/slurm/api/drain', json={'hosts': 'c001', 'reason': 'demo'}, headers=auth(user))
    assert response.status_code == expected
