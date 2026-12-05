"""GET /api/openapi.yaml of every pack (specs/pack-openapi-contracts): the installed description,
as YAML, to any logged in user."""

import pytest
import yaml

from conftest import basic, load_pack, role_path

PACKS = [
    ('bluebanquise_federator', 'bluebanquise-federator'),
    ('bluebanquise_operation', 'bluebanquise-operation-api'),
    ('bluebanquise_slurm', 'bluebanquise-slurm-api'),
    ('bluebanquise_supervision', 'bluebanquise-supervision-api'),
]


@pytest.fixture(params=PACKS, ids=[pack[0] for pack in PACKS])
def pack(request, webui_users):
    role, script = request.param
    module = load_pack(role, script)
    module.settings = {'openapi_file': role_path(role, 'files', 'openapi.yaml'), 'version': 'test'}
    module.hosts = {}
    module.webui_auth.pack = role
    webui_users(module.webui_auth, {'view': 'viewer'})
    module.role = role
    return module


def test_viewer_gets_the_description(pack):
    response = pack.app.test_client().get('/api/openapi.yaml', headers=basic('view'))
    assert response.status_code == 200
    assert response.mimetype == 'application/yaml'
    description = yaml.safe_load(response.get_data(as_text=True))
    assert description['openapi'].startswith('3.1')
    assert response.get_data() == open(role_path(pack.role, 'files', 'openapi.yaml'), 'rb').read()


def test_relative_server_url(pack):
    description = yaml.safe_load(pack.app.test_client().get('/api/openapi.yaml', headers=basic('view')).get_data(as_text=True))
    # Relative to <prefix>/api/openapi.yaml: the pack prefix, whatever it is
    assert description['servers'] == [{'url': '..'}]


def test_login_needed(pack):
    response = pack.app.test_client().get('/api/openapi.yaml')
    assert response.status_code == 401


def test_read_at_each_request(pack, tmp_path):
    copy = tmp_path / 'openapi.yaml'
    copy.write_text('openapi: 3.1.0\ninfo: {title: old, version: "1"}\npaths: {}\n')
    pack.settings['openapi_file'] = str(copy)
    client = pack.app.test_client()
    assert b'title: old' in client.get('/api/openapi.yaml', headers=basic('view')).get_data()
    copy.write_text('openapi: 3.1.0\ninfo: {title: new, version: "2"}\npaths: {}\n')
    assert b'title: new' in client.get('/api/openapi.yaml', headers=basic('view')).get_data()


def test_not_installed(pack, tmp_path):
    pack.settings['openapi_file'] = str(tmp_path / 'missing.yaml')
    response = pack.app.test_client().get('/api/openapi.yaml', headers=basic('view'))
    assert response.status_code == 404
    assert 'No OpenAPI description' in response.get_json()['error']


def test_settings_of_an_older_role(pack):
    """Settings without openapi_file: the installed path of the pack."""
    del pack.settings['openapi_file']
    response = pack.app.test_client().get('/api/openapi.yaml', headers=basic('view'))
    assert response.status_code in (200, 404)
    if response.status_code == 404:
        assert '/usr/lib/bluebanquise/bluebanquise-' in response.get_json()['error']
