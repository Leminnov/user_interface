#!/usr/bin/env python3
"""
check_openapi.py: check that the OpenAPI description of every WebUI pack matches its daemon.

Each pack of the bluebanquise.management collection ships files/openapi.yaml, the description of
its REST API (the /api/ routes of its daemon). The daemons are not run here: their source code is
read with the Python ast module (nothing is imported). The check fails when:
  - the description is missing, is not valid OpenAPI 3.1, or has a $ref to another document (it
    must be one self-contained file),
  - a route or method of the daemon under /api/ is not described, or the description has a route
    or method the daemon does not serve,
  - the x-bluebanquise-permission of an operation is missing, not a permission, or not the
    permission the daemon gives the route in ROUTE_PERMISSIONS,
  - an operationId is missing, not snake_case, used twice, or not the name of the function of the
    route (the Flask endpoint); a function serving several methods gives <endpoint>_<method>
    (host_maintenance_post, host_maintenance_delete),
  - the description does not accept Basic and Bearer authentication (security: basicAuth or
    bearerAuth, http basic and bearer schemes), or an operation overrides it,
  - a pack serving the federator contract (GET /api/summary) has no x-bluebanquise-contract in
    info, or misses one of the shared schemas (SHARED_SCHEMAS), or its shared schemas differ from
    those of the other packs,
  - the daemon source can not be read: routes must be written @app.route('/api/...',
    methods=[...]) and ROUTE_PERMISSIONS a dict of literal strings. Anything else is an error, never
    skipped, so the check can not pass by not seeing a route.

Run from the root of the repository (needs PyYAML and openapi-spec-validator, see
tests/requirements-openapi.txt):
  python3 resources/workflow/check_openapi.py
Exit code 0 when everything is fine, 1 otherwise (each problem is printed as
<pack>: <METHOD> <path>: <problem>, or <pack>: <problem>).
"""

import ast
import json
import os
import re
import sys

import yaml
from openapi_spec_validator import OpenAPIV31SpecValidator

ROLES_FOLDER = 'collections/management/roles'

# Pack name: (role, daemon serving its REST API, relative to the files/ folder of the role)
PACKS = {
    'federator': ('bluebanquise_federator', 'bluebanquise-federator'),
    'operation': ('bluebanquise_operation', 'bluebanquise-operation-api'),
    'slurm': ('bluebanquise_slurm', 'bluebanquise-slurm-api'),
    'supervision': ('bluebanquise_supervision', 'bluebanquise-supervision-api'),
}

# Schemas of the federator contract: identical in every pack serving GET /api/summary
SHARED_SCHEMAS = ['FederatorSummary', 'FederatorHost', 'FederatorHostSummary']
CONTRACT_PATH = '/api/summary'

# The permissions of webui_auth.py (PERMISSIONS), and 'login' for a route any logged in user may use
PERMISSIONS = ['cluster.read', 'hosts.read', 'supervision.annotate', 'supervision.maintenance', 'slurm.drain',
               'operation.console', 'operation.power', 'operation.boot', 'access.read', 'login']
HTTP_METHODS = ['get', 'put', 'post', 'delete', 'patch', 'head', 'options', 'trace']
SNAKE_CASE = re.compile(r'^[a-z][a-z0-9]*(_[a-z0-9]+)*$')
# Flask route variable (<name> or <converter:name>)
FLASK_VARIABLE = re.compile(r'<(?:[a-z_]+:)?([A-Za-z_][A-Za-z0-9_]*)>')


class SourceError(Exception):
    """The daemon source is written in a way this check can not read."""


# ─── daemon source ──────────────────────────────────────────────────────────────

def literal_string(node, what):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    raise SourceError('{} is not a literal string (line {})'.format(what, node.lineno))


def route_decorator(decorator):
    """The (path, methods) of an @app.route(...) decorator, None for any other decorator."""
    if not (isinstance(decorator, ast.Call) and isinstance(decorator.func, ast.Attribute)
            and decorator.func.attr == 'route' and isinstance(decorator.func.value, ast.Name)
            and decorator.func.value.id == 'app'):
        return None
    if len(decorator.args) != 1:
        raise SourceError('@app.route without exactly one path argument (line {})'.format(decorator.lineno))
    path = literal_string(decorator.args[0], 'route path')
    methods = None
    for keyword in decorator.keywords:
        if keyword.arg == 'methods':
            if not isinstance(keyword.value, ast.List):
                raise SourceError('methods of route {} is not a literal list (line {})'.format(path, decorator.lineno))
            methods = [literal_string(item, 'method of route ' + path) for item in keyword.value.elts]
    if methods is None:
        raise SourceError('route {} has no methods=[...] (line {})'.format(path, decorator.lineno))
    return path, methods


def read_daemon(path):
    """({(METHOD, openapi path): endpoint} of every /api/ route, ROUTE_PERMISSIONS). Raises
    SourceError when the source can not be read."""
    with open(path, 'r') as f:
        tree = ast.parse(f.read(), filename=path)
    routes = {}
    levels = None
    for node in tree.body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'ROUTE_PERMISSIONS' for t in node.targets):
            if not isinstance(node.value, ast.Dict):
                raise SourceError('ROUTE_PERMISSIONS is not a literal dict (line {})'.format(node.lineno))
            levels = {}
            for key, value in zip(node.value.keys, node.value.values):
                if key is None:
                    raise SourceError('ROUTE_PERMISSIONS uses ** (line {})'.format(node.lineno))
                levels[literal_string(key, 'ROUTE_PERMISSIONS key')] = literal_string(value, 'ROUTE_PERMISSIONS value')
        if isinstance(node, ast.FunctionDef):
            for decorator in node.decorator_list:
                route = route_decorator(decorator)
                if route is None or not route[0].startswith('/api/'):
                    continue
                openapi_path = FLASK_VARIABLE.sub(r'{\1}', route[0])
                for method in route[1]:
                    routes[(method.upper(), openapi_path)] = node.name
    if levels is None:
        raise SourceError('no ROUTE_PERMISSIONS dict')
    return routes, levels


# ─── description ────────────────────────────────────────────────────────────────

def external_refs(value, where='#'):
    """Every $ref not pointing inside the document."""
    found = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key == '$ref' and isinstance(item, str) and not item.startswith('#'):
                found.append((where, item))
            else:
                found.extend(external_refs(item, where + '/' + str(key)))
    elif isinstance(value, list):
        for index, item in enumerate(value):
            found.extend(external_refs(item, '{}/{}'.format(where, index)))
    return found


def operations(spec):
    """{(METHOD, path): operation} of the description."""
    result = {}
    for path, item in (spec.get('paths') or {}).items():
        if not isinstance(item, dict):
            continue
        for method in HTTP_METHODS:
            if isinstance(item.get(method), dict):
                result[(method.upper(), path)] = item[method]
    return result


# Either authentication: Basic (a user's password) or Bearer (a token of a script)
SECURITY = [{'basicAuth': []}, {'bearerAuth': []}]
SECURITY_SCHEMES = {'basicAuth': ('http', 'basic'), 'bearerAuth': ('http', 'bearer')}


def check_security(name, spec):
    """Problems of the authentication of a description: Basic or Bearer for every operation."""
    problems = []
    if spec.get('security') != SECURITY:
        problems.append('{}: security must be {} (Basic or Bearer)'.format(name, SECURITY))
    schemes = (spec.get('components') or {}).get('securitySchemes') or {}
    for scheme, (kind, method) in SECURITY_SCHEMES.items():
        value = schemes.get(scheme) or {}
        if value.get('type') != kind or str(value.get('scheme', '')).lower() != method:
            problems.append('{}: components.securitySchemes.{} must be type {}, scheme {}'.format(name, scheme, kind, method))
    for (method, path), operation in sorted(operations(spec).items()):
        if 'security' in operation:
            problems.append('{}: {} {}: overrides security (every operation takes Basic or Bearer)'.format(name, method, path))
    return problems


def check_pack(name, daemon_path, spec_path):
    """Problems of one pack, and its description (None when it can not be read)."""
    problems = []
    if not os.path.isfile(spec_path):
        return ['{}: no openapi.yaml ({})'.format(name, spec_path)], None
    try:
        with open(spec_path, 'r') as f:
            spec = yaml.safe_load(f)
    except yaml.YAMLError as error:
        return ['{}: {} is not valid YAML: {}'.format(name, spec_path, error)], None
    if not isinstance(spec, dict) or not str(spec.get('openapi', '')).startswith('3.1'):
        return ['{}: {} is not an OpenAPI 3.1 document'.format(name, spec_path)], None

    refs = external_refs(spec)
    for where, ref in refs:
        problems.append('{}: {} points to another document ({}): the description must be one file'.format(name, where, ref))
    # The validator would try to fetch an external document: only validate a self-contained one.
    # It raises on some malformed documents instead of reporting them: that is a problem too.
    if not refs:
        try:
            for error in OpenAPIV31SpecValidator(spec).iter_errors():
                location = '/'.join(str(part) for part in error.path) or '(root)'
                problems.append('{}: invalid OpenAPI at {}: {}'.format(name, location, error.message))
        except Exception as error:
            problems.append('{}: invalid OpenAPI: {}: {}'.format(name, type(error).__name__, error))

    problems.extend(check_security(name, spec))

    try:
        routes, levels = read_daemon(daemon_path)
    except SourceError as error:
        problems.append('{}: can not read {}: {}'.format(name, daemon_path, error))
        return problems, spec

    described = operations(spec)
    methods_per_endpoint = {}
    for endpoint in routes.values():
        methods_per_endpoint[endpoint] = methods_per_endpoint.get(endpoint, 0) + 1
    seen_ids = {}
    for key in sorted(set(routes) | set(described)):
        method, path = key
        prefix = '{}: {} {}: '.format(name, method, path)
        if key not in described:
            problems.append(prefix + 'served by the daemon ({}), not described'.format(routes[key]))
            continue
        if key not in routes:
            problems.append(prefix + 'described, not served by the daemon')
            continue
        operation = described[key]
        endpoint = routes[key]
        expected_id = endpoint
        if methods_per_endpoint[endpoint] > 1:
            expected_id = endpoint + '_' + method.lower()
        operation_id = operation.get('operationId')
        if not isinstance(operation_id, str) or not SNAKE_CASE.match(operation_id):
            problems.append(prefix + 'operationId {!r} missing or not snake_case'.format(operation_id))
        elif operation_id != expected_id:
            problems.append(prefix + 'operationId {} is not {} (the endpoint{})'.format(
                operation_id, expected_id, '' if expected_id == endpoint else ' and the method'))
        if isinstance(operation_id, str):
            if operation_id in seen_ids:
                problems.append(prefix + 'operationId {} also used by {}'.format(operation_id, seen_ids[operation_id]))
            seen_ids[operation_id] = '{} {}'.format(method, path)
        permission = operation.get('x-bluebanquise-permission')
        expected = levels.get(endpoint)
        if permission not in PERMISSIONS:
            problems.append(prefix + 'x-bluebanquise-permission {!r} missing or not one of {}'.format(permission, ', '.join(PERMISSIONS)))
        elif expected not in PERMISSIONS:
            problems.append(prefix + 'the daemon gives no valid permission to {} in ROUTE_PERMISSIONS'.format(endpoint))
        elif permission != expected:
            problems.append(prefix + 'x-bluebanquise-permission {}, the daemon says {}'.format(permission, expected))
    return problems, spec


def check_shared(specs):
    """Problems of the federator contract across packs: {pack: description}."""
    problems = []
    serving = {}
    for name, spec in sorted(specs.items()):
        if spec is None or ('GET', CONTRACT_PATH) not in operations(spec):
            continue
        if 'x-bluebanquise-contract' not in (spec.get('info') or {}):
            problems.append('{}: serves {} but info has no x-bluebanquise-contract'.format(name, CONTRACT_PATH))
        schemas = (spec.get('components') or {}).get('schemas') or {}
        serving[name] = {}
        for schema in SHARED_SCHEMAS:
            if schema not in schemas:
                problems.append('{}: serves {} but has no components/schemas/{}'.format(name, CONTRACT_PATH, schema))
            else:
                serving[name][schema] = json.dumps(schemas[schema], sort_keys=True)
    names = sorted(serving)
    for schema in SHARED_SCHEMAS:
        versions = {}
        for name in names:
            if schema in serving[name]:
                versions.setdefault(serving[name][schema], []).append(name)
        if len(versions) > 1:
            groups = ' / '.join(', '.join(group) for group in versions.values())
            problems.append('federator contract: components/schemas/{} differs between packs ({})'.format(schema, groups))
    contracts = set(str((specs[name].get('info') or {}).get('x-bluebanquise-contract')) for name in names)
    if len(contracts) > 1:
        problems.append('federator contract: x-bluebanquise-contract differs between packs ({})'.format(', '.join(sorted(contracts))))
    return problems


def main():
    if not os.path.isdir(ROLES_FOLDER):
        print('Error: run this script from the root of the repository (no {} folder here)'.format(ROLES_FOLDER))
        sys.exit(1)
    problems = []
    specs = {}
    for name, (role, daemon) in sorted(PACKS.items()):
        daemon_path = os.path.join(ROLES_FOLDER, role, 'files', daemon)
        spec_path = os.path.join(ROLES_FOLDER, role, 'files', 'openapi.yaml')
        print('Checking {} ({} against {})'.format(name, spec_path, daemon_path))
        pack_problems, specs[name] = check_pack(name, daemon_path, spec_path)
        problems.extend(pack_problems)
    problems.extend(check_shared(specs))
    print('')
    if problems:
        for problem in problems:
            print('ERROR ' + problem)
        print('{} problem(s). Each OpenAPI description must describe exactly what its daemon serves.'.format(len(problems)))
        sys.exit(1)
    print('OK: {} packs, every description matches its daemon'.format(len(PACKS)))


if __name__ == '__main__':
    main()
