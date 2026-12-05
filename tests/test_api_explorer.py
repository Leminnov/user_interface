"""API explorer of the federator (specs/webui-api-explorer): the page, its pack list, and nothing
loaded from outside the WebUI address."""

import re

import pytest

from conftest import basic, load_pack, role_path

PACKS = [
    {'name': 'cluster', 'label': 'Cluster overview'},
    {'name': 'supervision', 'label': 'Supervision'},
    {'name': 'slurm', 'label': 'Slurm'},
    {'name': 'operation', 'label': 'Operation'},
]

STATIC = role_path('bluebanquise_federator', 'files', 'webui', 'static')


@pytest.fixture
def federator(webui_users):
    module = load_pack('bluebanquise_federator', 'bluebanquise-federator')
    module.settings = {'version': '1.0.0', 'webui_packs': PACKS,
                       'webui_path': role_path('bluebanquise_federator', 'files', 'webui')}
    module.hosts = {}
    module.app.template_folder = role_path('bluebanquise_federator', 'files', 'webui', 'templates')
    module.webui_auth.pack = 'federator'
    webui_users(module.webui_auth, {'view': 'viewer'})
    return module.app.test_client()


def page(client):
    response = client.get('/api-docs', headers=basic('view'))
    assert response.status_code == 200
    return response.get_data(as_text=True)


def test_viewer_opens_the_explorer(federator):
    assert 'API explorer' in page(federator)


def test_login_needed(federator):
    assert federator.get('/api-docs').status_code == 401


def test_every_pack_is_listed(federator):
    options = re.findall(r'<option value="([^"]+)" data-name="([^"]+)">', page(federator))
    assert options == [
        ('api/openapi.yaml', 'cluster'),
        ('../supervision/api/openapi.yaml', 'supervision'),
        ('../slurm/api/openapi.yaml', 'slurm'),
        ('../operation/api/openapi.yaml', 'operation'),
    ]


def test_explorer_in_the_menu(federator):
    response = federator.get('/', headers=basic('view'))
    assert '<a href="api-docs">API explorer</a>' in response.get_data(as_text=True)


def test_page_loads_nothing_from_outside(federator):
    html = page(federator)
    for attribute in re.findall(r'(?:src|href)="([^"]*)"', html):
        # data: URIs are inside the page (the favicon): they load nothing
        if attribute.startswith('data:image/'):
            continue
        assert not re.match(r'^[a-z]+:', attribute) and not attribute.startswith('//'), attribute[:80]


def test_init_script_sends_nothing_outside():
    script = open(STATIC + '/bluebanquise-api-docs.js').read()
    code = '\n'.join(line for line in script.splitlines() if not line.strip().startswith('//'))
    assert 'validatorUrl: null' in code
    assert not re.search(r'https?://', code)


def test_vendored_files_are_served(federator):
    for path in ('static/swagger-ui/swagger-ui-bundle.js', 'static/swagger-ui/swagger-ui.css', 'static/bluebanquise-api-docs.js'):
        assert federator.get('/' + path, headers=basic('view')).status_code == 200, path


def test_vendored_files_match_their_checksums():
    import hashlib
    with open(STATIC + '/swagger-ui/VERSION') as f:
        lines = [line.split() for line in f if re.match(r'^[0-9a-f]{64}  ', line)]
    assert len(lines) == 5
    for checksum, name in lines:
        with open(STATIC + '/swagger-ui/' + name, 'rb') as f:
            assert hashlib.sha256(f.read()).hexdigest() == checksum, name
