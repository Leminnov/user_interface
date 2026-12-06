"""
Shared fixtures of the unit tests of the bluebanquise.management WebUI packs.

The pack daemons are scripts without a .py extension, installed in /usr/lib/bluebanquise/<pack>/
on a cluster. They add that folder to sys.path and run "import common" and "import webui_auth".
Every pack has its own module named "common", so each daemon is loaded in isolation:
load_pack() puts the lib folder of its role first on sys.path, and forgets the shared module
names before and after loading it. Each loaded daemon keeps references to its own common and
webui_auth modules.

Every pack daemon loaded by load_pack() gets a test client that validates each answer of its
REST API (/api/) against the pack's OpenAPI description (roles/<pack>/files/openapi.yaml), with
openapi-core (Python 3.10 or later, tests/requirements-openapi.txt; plain client otherwise). A run
of the whole suite then fails if a described operation never got a validated answer.

Nothing here needs root, network, Slurm or a BMC.
"""

import base64
import importlib.machinery
import importlib.util
import os
import sys

import pytest
import yaml
from flask.testing import FlaskClient
from werkzeug.exceptions import MethodNotAllowed, NotFound
from werkzeug.security import generate_password_hash

try:
    from openapi_core import Config, OpenAPI
    from openapi_core.contrib.werkzeug import WerkzeugOpenAPIRequest, WerkzeugOpenAPIResponse
except ImportError:
    OpenAPI = None

# Never leave a __pycache__ folder in the roles
sys.dont_write_bytecode = True

REPOSITORY = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROLES = os.path.join(REPOSITORY, 'collections', 'management', 'roles')

# Module names that exist in more than one role: forgotten around each load
SHARED_MODULES = ('common', 'webui_auth', 'drift')

# Fast hash for tests (the default scrypt takes about 80 ms per check)
HASH_METHOD = 'pbkdf2:sha256:1000'


def role_path(role, *parts):
    return os.path.join(ROLES, role, *parts)


def forget_shared_modules():
    for name in SHARED_MODULES:
        sys.modules.pop(name, None)


def load_module(role, relative_path, module_name):
    """Load a Python file of a role (with or without .py extension) as a fresh module, with the
    lib folder of this role first on sys.path."""
    lib = role_path(role, 'files', 'lib')
    forget_shared_modules()
    sys.path.insert(0, lib)
    try:
        path = role_path(role, relative_path)
        loader = importlib.machinery.SourceFileLoader(module_name, path)
        spec = importlib.util.spec_from_loader(module_name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
    finally:
        sys.path.remove(lib)
        forget_shared_modules()
    return module


def load_pack(role, script):
    """A pack daemon (files/<script>), freshly loaded: module state is never shared between
    tests. Its test clients validate the answers of its REST API against its description."""
    module = load_module(role, os.path.join('files', script), 'pack_' + script.replace('-', '_'))
    if OpenAPI is not None and hasattr(module, 'app') and os.path.exists(role_path(role, 'files', 'openapi.yaml')):
        module.app.test_client_class = validating_client(role)
    return module


# ─── OpenAPI response validation ────────────────────────────────────────────────

# {role: OpenAPI}, loaded once
openapi_cache = {}

# (role, operationId) of every operation that got a validated answer during the run
validated_operations = set()


def openapi_description(role):
    """The description of a pack, with its relative server URL replaced by the address of the
    Flask test client (the paths of the description are the paths the daemon sees)."""
    if role not in openapi_cache:
        with open(role_path(role, 'files', 'openapi.yaml'), 'r') as f:
            description = yaml.safe_load(f)
        description['servers'] = [{'url': 'http://localhost/'}]
        # openapi-core gives non-JSON bodies as bytes: decoded, they validate against
        # {type: string} as any client sees them (the YAML description, the 401 page)
        text = {'application/yaml': decode_text, 'text/html': decode_text}
        openapi_cache[role] = OpenAPI.from_dict(description, config=Config(extra_media_type_deserializers=text))
    return openapi_cache[role]


described_cache = {}


def decode_text(value):
    return value.decode('utf-8') if isinstance(value, bytes) else value


def described_operations(role):
    """{operationId} of a pack description."""
    if role in described_cache:
        return described_cache[role]
    with open(role_path(role, 'files', 'openapi.yaml'), 'r') as f:
        description = yaml.safe_load(f)
    found = set()
    for item in description['paths'].values():
        for method, operation in item.items():
            if isinstance(operation, dict) and 'operationId' in operation:
                found.add(operation['operationId'])
    described_cache[role] = found
    return found


def operation_id(app, path, method):
    """operationId of a request, as resources/workflow/check_openapi.py gives it, or None when no
    route of the daemon matches (Flask answers 404 or 405 itself: not an operation)."""
    adapter = app.url_map.bind('localhost')
    try:
        endpoint, _ = adapter.match(path, method=method)
    except (NotFound, MethodNotAllowed):
        return None
    methods = [m for rule in app.url_map.iter_rules(endpoint) for m in rule.methods if m not in ('HEAD', 'OPTIONS')]
    if len(methods) > 1:
        return endpoint + '_' + method.lower()
    return endpoint


def validating_client(role):
    class ValidatingClient(FlaskClient):
        """Flask test client checking every /api/ answer against the pack description."""

        def open(self, *args, **kwargs):
            response = super().open(*args, **kwargs)
            request = response.request
            if not request.path.startswith('/api/'):
                return response
            # Dot segments (/api/jobs/..) are resolved by Apache before reaching a daemon
            if any(segment in ('.', '..') for segment in request.path.split('/')):
                return response
            # The Log out button request is answered the same by every route: not an operation
            authorization = request.authorization
            if authorization is not None and authorization.username == 'logout':
                return response
            operation = operation_id(self.application, request.path, request.method)
            # No route matched, or a route the description does not have (a test may add one):
            # resources/workflow/check_openapi.py checks that every real route is described
            if operation is None or operation not in described_operations(role):
                return response
            openapi_description(role).validate_response(
                WerkzeugOpenAPIRequest(request), WerkzeugOpenAPIResponse(response))
            validated_operations.add((role, operation))
            return response

    return ValidatingClient


def pytest_sessionfinish(session, exitstatus):
    """A run of the whole suite fails when a described operation never got a validated answer:
    a description must not describe more than the tests check."""
    if OpenAPI is None or exitstatus != 0:
        return
    config = session.config
    if config.args_source != config.ArgsSource.TESTPATHS or config.getoption('keyword') or config.getoption('markexpr'):
        return
    missing = []
    for role in sorted(name for name in os.listdir(ROLES) if os.path.exists(role_path(name, 'files', 'openapi.yaml'))):
        for operation in sorted(described_operations(role)):
            if (role, operation) not in validated_operations:
                missing.append('{} {}'.format(role, operation))
    if missing:
        reporter = config.pluginmanager.get_plugin('terminalreporter')
        reporter.write_line('')
        reporter.write_line('OpenAPI: described operations without any validated answer in the tests:', red=True)
        for line in missing:
            reporter.write_line('  ' + line, red=True)
        session.exitstatus = 1


def basic(user, password=None):
    """Authorization header of a user. The password of a test user is <user>-pw."""
    if password is None:
        password = user + '-pw'
    token = base64.b64encode('{}:{}'.format(user, password).encode()).decode()
    return {'Authorization': 'Basic ' + token}


def user_entry(name, role, password=None, groups=None):
    """A users.yml entry: role None for none, groups a list of groups (none when None)."""
    if password is None:
        password = name + '-pw'
    entry = {'password_hash': generate_password_hash(password, method=HASH_METHOD)}
    if role is not None:
        entry['role'] = role
    if groups is not None:
        entry['groups'] = groups
    return entry


@pytest.fixture
def webui_users(tmp_path, monkeypatch):
    """Returns setup(auth_module, users, users_d=None, login=None, extra_d=None): writes users.yml
    (and users.d/*.yml) in tmp_path and points the webui_auth module of a pack at them.
      users    {name: role}, or {name: entry} for a raw entry
      users_d  {filename: {name: role or raw entry}}
      login    the "login" mapping of users.yml (failed logins settings), none when None
      extra_d  {filename: raw content} more users.d files
      tokens   the "tokens" mapping of users.yml (local API tokens), none when None"""

    def entries(users):
        result = {}
        for name, value in users.items():
            result[name] = user_entry(name, value) if isinstance(value, str) else value
        return result

    def setup(auth, users, users_d=None, login=None, extra_d=None, tokens=None):
        users_file = tmp_path / 'users.yml'
        users_folder = tmp_path / 'users.d'
        users_folder.mkdir(exist_ok=True)
        content = {'users': entries(users)}
        if login is not None:
            content['login'] = login
        if tokens is not None:
            content['tokens'] = tokens
        users_file.write_text(yaml.safe_dump(content))
        for filename, file_users in (users_d or {}).items():
            (users_folder / filename).write_text(yaml.safe_dump({'users': entries(file_users)}))
        for filename, raw in (extra_d or {}).items():
            (users_folder / filename).write_text(yaml.safe_dump(raw))
        monkeypatch.setattr(auth, 'USERS_FILE', str(users_file))
        monkeypatch.setattr(auth, 'USERS_FOLDER', str(users_folder))
        # No access file unless a test writes one (webui_access): built-in roles only
        monkeypatch.setattr(auth, 'ACCESS_FILE', str(tmp_path / 'access.yml'))
        monkeypatch.setattr(auth, 'users_cache', (None, {}, None, None))
        return users_file

    return setup


@pytest.fixture
def webui_access(tmp_path):
    """Returns setup(roles=None, bindings=None, inventory_groups=None, raw=None): writes access.yml
    where webui_users points the packs (call webui_users first), as the role renders it.
      roles             {name: [permissions]}
      bindings          [{"group", "role", "scope" ("all" or {"groups", "nodesets"}), "until"}]
      inventory_groups  {group: [hosts]}
      raw               the whole file content instead"""

    def setup(roles=None, bindings=None, inventory_groups=None, raw=None):
        content = raw if raw is not None else {
            'roles': roles or {}, 'bindings': bindings or [], 'inventory_groups': inventory_groups or {}}
        path = tmp_path / 'access.yml'
        path.write_text(yaml.safe_dump(content))
        return path

    return setup


def audit_lines(text):
    return [line for line in text.splitlines() if line.startswith('AUDIT ')]
