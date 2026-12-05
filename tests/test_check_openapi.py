"""resources/workflow/check_openapi.py: one small daemon and description per failure kind."""

import copy
import importlib.util
import os
import textwrap

import pytest
import yaml

pytest.importorskip('openapi_spec_validator')

from conftest import REPOSITORY  # noqa: E402

spec = importlib.util.spec_from_file_location(
    'check_openapi', os.path.join(REPOSITORY, 'resources', 'workflow', 'check_openapi.py'))
check_openapi = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_openapi)

DAEMON = '''
from flask import Flask
app = Flask(__name__)
ROUTE_LEVELS = {
    'get_summary': 'viewer',
    'get_host': 'operator',
    'post_drain': 'operator',
    'index_page': 'operator',
}

@app.route('/api/summary', methods=['GET'])
def get_summary():
    pass

@app.route('/api/hosts/<hostname>', methods=['GET'])
def get_host(hostname):
    pass

@app.route('/api/drain', methods=['POST'])
def post_drain():
    pass

@app.route('/', methods=['GET'])
def index_page():
    pass
'''

FEDERATOR_SCHEMAS = {
    'FederatorSummary': {'type': 'object', 'required': ['contract'], 'properties': {'contract': {'type': 'integer'}}},
    'FederatorHost': {'type': 'object', 'properties': {'state': {'type': 'string'}}},
    'FederatorHostSummary': {'type': 'object', 'properties': {'state': {'type': 'string'}}},
}


def operation(operation_id, level):
    return {'operationId': operation_id, 'x-bluebanquise-level': level,
            'responses': {'200': {'description': 'OK'}}}


SPEC = {
    'openapi': '3.1.0',
    'info': {'title': 'test', 'version': '1.0.0', 'x-bluebanquise-contract': 1},
    'paths': {
        '/api/summary': {'get': operation('get_summary', 'viewer')},
        '/api/hosts/{hostname}': {
            'parameters': [{'name': 'hostname', 'in': 'path', 'required': True, 'schema': {'type': 'string'}}],
            'get': operation('get_host', 'operator'),
        },
        '/api/drain': {'post': operation('post_drain', 'operator')},
    },
    'components': {'schemas': copy.deepcopy(FEDERATOR_SCHEMAS)},
}


@pytest.fixture
def pack(tmp_path):
    """Returns check(daemon_source, description) -> (problems, description)."""
    def check(source=DAEMON, description=None):
        daemon = tmp_path / 'daemon'
        daemon.write_text(textwrap.dedent(source))
        spec_path = tmp_path / 'openapi.yaml'
        if description is not None:
            spec_path.write_text(yaml.safe_dump(description))
        return check_openapi.check_pack('test', str(daemon), str(spec_path))
    return check


def test_matching_pack_passes(pack):
    problems, description = pack(description=SPEC)
    assert problems == []
    assert check_openapi.check_shared({'a': description, 'b': copy.deepcopy(description)}) == []


def test_missing_description(pack):
    problems, _ = pack()
    assert len(problems) == 1 and 'no openapi.yaml' in problems[0]


def test_invalid_openapi(pack):
    description = copy.deepcopy(SPEC)
    description['paths']['/api/drain']['post']['responses'] = 'everything'
    problems, _ = pack(description=description)
    assert any('invalid OpenAPI' in problem for problem in problems)


def test_route_not_described(pack):
    description = copy.deepcopy(SPEC)
    del description['paths']['/api/drain']
    problems, _ = pack(description=description)
    assert problems == ['test: POST /api/drain: served by the daemon (post_drain), not described']


def test_route_not_served(pack):
    description = copy.deepcopy(SPEC)
    description['paths']['/api/resume'] = {'post': operation('post_resume', 'operator')}
    problems, _ = pack(description=description)
    assert problems == ['test: POST /api/resume: described, not served by the daemon']


def test_method_not_served(pack):
    description = copy.deepcopy(SPEC)
    description['paths']['/api/drain']['delete'] = operation('delete_drain', 'operator')
    problems, _ = pack(description=description)
    assert problems == ['test: DELETE /api/drain: described, not served by the daemon']


def test_wrong_level(pack):
    description = copy.deepcopy(SPEC)
    description['paths']['/api/drain']['post']['x-bluebanquise-level'] = 'viewer'
    problems, _ = pack(description=description)
    assert problems == ['test: POST /api/drain: x-bluebanquise-level viewer, the daemon says operator']


def test_missing_level(pack):
    description = copy.deepcopy(SPEC)
    del description['paths']['/api/summary']['get']['x-bluebanquise-level']
    problems, _ = pack(description=description)
    assert len(problems) == 1 and 'x-bluebanquise-level None missing' in problems[0]


def test_route_without_level_in_daemon(pack):
    problems, _ = pack(source=DAEMON.replace("    'post_drain': 'operator',\n", ''), description=SPEC)
    assert problems == ['test: POST /api/drain: the daemon gives no valid level to post_drain in ROUTE_LEVELS']


@pytest.mark.parametrize('operation_id, message', [
    ('postDrain', 'not snake_case'),
    ('drain_nodes', 'is not post_drain (the endpoint)'),
    ('get_summary', 'also used by'),
])
def test_bad_operation_id(pack, operation_id, message):
    description = copy.deepcopy(SPEC)
    description['paths']['/api/drain']['post']['operationId'] = operation_id
    problems, _ = pack(description=description)
    assert any(message in problem for problem in problems), problems


def test_external_ref(pack):
    description = copy.deepcopy(SPEC)
    description['paths']['/api/drain']['post']['responses']['200'] = {'$ref': 'common.yaml#/components/responses/OK'}
    problems, _ = pack(description=description)
    assert any('points to another document (common.yaml' in problem for problem in problems)


@pytest.mark.parametrize('source, message', [
    (DAEMON.replace("ROUTE_LEVELS = {", "ROUTE_LEVELS = dict(**{").replace("    'index_page': 'operator',\n}", "    'index_page': 'operator',\n})"), 'ROUTE_LEVELS is not a literal dict'),
    (DAEMON.replace("ROUTE_LEVELS", "LEVELS"), 'no ROUTE_LEVELS dict'),
    (DAEMON.replace("methods=['POST']", "methods=METHODS"), 'methods of route /api/drain is not a literal list'),
    (DAEMON.replace("@app.route('/api/drain', methods=['POST'])", "@app.route('/api/drain')"), 'route /api/drain has no methods'),
    (DAEMON.replace("@app.route('/api/drain', methods=['POST'])", "@app.route(PREFIX + '/drain', methods=['POST'])"), 'route path is not a literal string'),
])
def test_unreadable_daemon_is_an_error(pack, source, message):
    problems, _ = pack(source=source, description=SPEC)
    assert any(message in problem for problem in problems), problems


def test_flask_converters_become_openapi_parameters(tmp_path):
    daemon = tmp_path / 'daemon'
    daemon.write_text("ROUTE_LEVELS = {}\n@app.route('/api/jobs/<path:job_id>/log', methods=['GET'])\ndef get_job_log(job_id):\n    pass\n")
    routes, _ = check_openapi.read_daemon(str(daemon))
    assert routes == {('GET', '/api/jobs/{job_id}/log'): 'get_job_log'}


def test_shared_schema_differs():
    other = copy.deepcopy(SPEC)
    other['components']['schemas']['FederatorHost']['properties']['extra'] = {'type': 'string'}
    problems = check_openapi.check_shared({'slurm': SPEC, 'supervision': other})
    assert problems == ['federator contract: components/schemas/FederatorHost differs between packs (slurm / supervision)']


def test_shared_schema_missing():
    other = copy.deepcopy(SPEC)
    del other['components']['schemas']['FederatorSummary']
    problems = check_openapi.check_shared({'slurm': SPEC, 'operation': other})
    assert problems == ['operation: serves /api/summary but has no components/schemas/FederatorSummary']


def test_contract_version_required_and_identical():
    missing = copy.deepcopy(SPEC)
    del missing['info']['x-bluebanquise-contract']
    assert check_openapi.check_shared({'slurm': missing}) == ['slurm: serves /api/summary but info has no x-bluebanquise-contract']
    newer = copy.deepcopy(SPEC)
    newer['info']['x-bluebanquise-contract'] = 2
    assert check_openapi.check_shared({'slurm': SPEC, 'operation': newer}) == ['federator contract: x-bluebanquise-contract differs between packs (1, 2)']


def test_pack_without_contract_is_not_compared():
    no_contract = copy.deepcopy(SPEC)
    del no_contract['paths']['/api/summary']
    del no_contract['components']['schemas']
    assert check_openapi.check_shared({'federator': no_contract, 'slurm': SPEC}) == []


def test_endpoint_with_several_methods(pack):
    source = DAEMON.replace("@app.route('/api/drain', methods=['POST'])", "@app.route('/api/drain', methods=['POST', 'DELETE'])")
    description = copy.deepcopy(SPEC)
    description['paths']['/api/drain'] = {'post': operation('post_drain_post', 'operator'),
                                          'delete': operation('post_drain_delete', 'operator')}
    problems, _ = pack(source=source, description=description)
    assert problems == []
    description['paths']['/api/drain']['delete']['operationId'] = 'post_drain'
    problems, _ = pack(source=source, description=description)
    assert problems == ['test: DELETE /api/drain: operationId post_drain is not post_drain_delete (the endpoint and the method)']
