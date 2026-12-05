"""Cross-origin reads (specs/webui-multi-cluster): only the listed origins, only the read-only
summary routes, with the user's own login; the 401 of such a read has no login challenge unless
the read asks for it (?login=1), so the browser opens no login window unasked. Writes, preflights
and other routes never get a permission."""

import pytest
from werkzeug.test import Client

from conftest import basic, load_pack

LISTED = 'https://mgmt2.example.com'


@pytest.fixture
def pack(tmp_path):
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
    module.settings = {'state_file': str(tmp_path / 'state.yml'), 'jobs_path': str(tmp_path / 'jobs'),
                       'requests_path': str(tmp_path / 'requests'), 'refresh_interval': 30, 'version': 'test'}
    module.hosts = {}
    module.webui_auth.pack = 'slurm'
    module.webui_auth.allowed_origins = module.webui_auth.read_origins([LISTED])
    yield module
    module.webui_auth.allowed_origins = frozenset()


@pytest.fixture
def client(pack, webui_users):
    webui_users(pack.webui_auth, {'view': 'viewer', 'op': 'operator'})
    return pack.app.test_client()


def granted(response, origin=LISTED):
    return (response.headers.get('Access-Control-Allow-Origin') == origin
            and response.headers.get('Access-Control-Allow-Credentials') == 'true')


def test_listed_origin_reads_the_summary(client):
    response = client.get('/api/summary', headers=dict(basic('view'), Origin=LISTED))
    assert response.status_code == 200 and response.get_json()['pack'] == 'slurm'
    assert granted(response) and 'Origin' in response.headers['Vary']


def test_listed_origin_without_login_gets_no_challenge(client):
    response = client.get('/api/summary', headers={'Origin': LISTED})
    assert response.status_code == 401 and granted(response)
    assert 'WWW-Authenticate' not in response.headers


def test_connect_asks_for_a_login(client):
    response = client.get('/api/summary?login=1', headers={'Origin': LISTED})
    assert response.status_code == 401 and granted(response)
    assert response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_wrong_password_from_listed_origin_gets_no_challenge(client):
    response = client.get('/api/summary', headers=dict(basic('view', 'wrong'), Origin=LISTED))
    assert response.status_code == 401 and granted(response) and 'WWW-Authenticate' not in response.headers


@pytest.mark.parametrize('origin', ['https://evil.example.com', 'null', 'https://mgmt2.example.com.evil.net', 'http://mgmt2.example.com'])
def test_unlisted_origin(client, origin):
    response = client.get('/api/summary', headers=dict(basic('view'), Origin=origin))
    assert 'Access-Control-Allow-Origin' not in response.headers
    # Without login: the usual challenge, as for any request of this pack
    assert client.get('/api/summary', headers={'Origin': origin}).headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_other_routes_are_not_shared(client):
    response = client.get('/api/hosts', headers=dict(basic('op'), Origin=LISTED))
    assert 'Access-Control-Allow-Origin' not in response.headers
    response = client.get('/api/hosts', headers={'Origin': LISTED})
    assert response.status_code == 401 and response.headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_writes_are_never_shared(client):
    response = client.post('/api/drain', json={'hosts': 'c001', 'reason': 'test'}, headers=dict(basic('op'), Origin=LISTED))
    assert 'Access-Control-Allow-Origin' not in response.headers


def test_preflight_is_never_granted(client, pack):
    # OPTIONS is not an operation of the packs (not in their OpenAPI descriptions): plain client
    client = Client(pack.app)
    response = client.options('/api/summary', headers={
        'Origin': LISTED, 'Access-Control-Request-Method': 'GET', 'Access-Control-Request-Headers': 'content-type'})
    assert 'Access-Control-Allow-Origin' not in response.headers
    response = client.options('/api/drain', headers={'Origin': LISTED, 'Access-Control-Request-Method': 'POST'})
    assert 'Access-Control-Allow-Origin' not in response.headers


def test_nothing_listed_changes_nothing(client, pack):
    pack.webui_auth.allowed_origins = frozenset()
    response = client.get('/api/summary', headers=dict(basic('view'), Origin=LISTED))
    assert 'Access-Control-Allow-Origin' not in response.headers and 'Vary' not in response.headers
    assert client.get('/api/summary', headers={'Origin': LISTED}).headers['WWW-Authenticate'] == 'Basic realm="BlueBanquise"'


def test_read_origins(pack):
    origins = pack.webui_auth.read_origins(['HTTPS://Mgmt2.Example.com/', 'http://10.0.0.2:8080', '*', 'null',
                                            'https://a.example.com/webui/', 'mgmt3.example.com', ''])
    assert origins == frozenset({'https://mgmt2.example.com', 'http://10.0.0.2:8080'})
    assert pack.webui_auth.read_origins(None) == frozenset()


def test_federator_packs_shared_with_listed_origin(webui_users):
    """The federator's pack list follows the same rule as the summaries"""
    module = load_pack('bluebanquise_federator', 'bluebanquise-federator')
    module.settings = {'version': '1.0.0', 'webui_packs': [{'name': 'cluster', 'label': 'Cluster overview'}]}
    module.hosts = {}
    module.webui_auth.pack = 'federator'
    module.webui_auth.allowed_origins = module.webui_auth.read_origins([LISTED])
    try:
        webui_users(module.webui_auth, {'view': 'viewer'})
        client = module.app.test_client()
        response = client.get('/api/packs', headers=dict(basic('view'), Origin=LISTED))
        assert response.status_code == 200 and granted(response) and response.get_json()['packs'] == []
        response = client.get('/api/packs', headers={'Origin': LISTED})
        assert response.status_code == 401 and granted(response) and 'WWW-Authenticate' not in response.headers
        response = client.get('/api/hosts', headers=dict(basic('view'), Origin=LISTED))
        assert 'Access-Control-Allow-Origin' not in response.headers
    finally:
        module.webui_auth.allowed_origins = frozenset()


@pytest.fixture
def federator(webui_users):
    from conftest import role_path
    module = load_pack('bluebanquise_federator', 'bluebanquise-federator')
    module.settings = {'version': '1.0.0', 'webui_packs': [{'name': 'cluster', 'label': 'Cluster overview'}],
                       'webui_path': role_path('bluebanquise_federator', 'files', 'webui')}
    module.app.template_folder = role_path('bluebanquise_federator', 'files', 'webui', 'templates')
    module.hosts = {}
    module.webui_auth.pack = 'federator'
    webui_users(module.webui_auth, {'view': 'viewer'})
    return module


def test_overview_without_clusters(federator):
    page = federator.app.test_client().get('/', headers=basic('view')).get_data(as_text=True)
    assert 'webui-cluster-card' not in page.split('<script>')[0] and 'Other clusters' not in page


def test_overview_cluster_cards(federator):
    federator.settings['clusters'] = [{'name': 'hpc2', 'label': 'HPC 2', 'url': 'https://mgmt2.example.com/webui'},
                                      {'name': 'lab', 'label': 'Lab', 'url': 'http://10.0.0.9:8180/webui/'}]
    page = federator.app.test_client().get('/', headers=basic('view')).get_data(as_text=True)
    assert 'Other clusters' in page
    assert 'data-cluster="hpc2" data-label="HPC 2" data-url="https://mgmt2.example.com/webui/"' in page
    assert 'data-cluster="lab" data-label="Lab" data-url="http://10.0.0.9:8180/webui/"' in page


def test_demo_peer_settings():
    import importlib.util
    import os
    from conftest import REPOSITORY
    spec = importlib.util.spec_from_file_location('webui_demo', os.path.join(REPOSITORY, 'resources', 'workflow', 'webui_demo.py'))
    demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(demo)
    federator_extra, every_pack = demo.peer_settings('http://localhost:8181/webui')
    assert federator_extra == {'clusters': [{'name': 'peer', 'label': 'Peer cluster (localhost:8181)', 'url': 'http://localhost:8181/webui/'}]}
    assert every_pack == {'allowed_origins': ['http://localhost:8181']}
    assert demo.peer_settings(None) == ({}, {})
