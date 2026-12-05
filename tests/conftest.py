"""
Shared fixtures of the unit tests of the bluebanquise.management WebUI packs.

The pack daemons are scripts without a .py extension, installed in /usr/lib/bluebanquise/<pack>/
on a cluster. They add that folder to sys.path and run "import common" and "import webui_auth".
Every pack has its own module named "common", so each daemon is loaded in isolation:
load_pack() puts the lib folder of its role first on sys.path, and forgets the shared module
names before and after loading it. Each loaded daemon keeps references to its own common and
webui_auth modules.

Nothing here needs root, network, Slurm or a BMC.
"""

import base64
import importlib.machinery
import importlib.util
import os
import sys

import pytest
import yaml
from werkzeug.security import generate_password_hash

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
    tests."""
    return load_module(role, os.path.join('files', script), 'pack_' + script.replace('-', '_'))


def basic(user, password=None):
    """Authorization header of a user. The password of a test user is <user>-pw."""
    if password is None:
        password = user + '-pw'
    token = base64.b64encode('{}:{}'.format(user, password).encode()).decode()
    return {'Authorization': 'Basic ' + token}


def user_entry(name, role, password=None):
    if password is None:
        password = name + '-pw'
    return {'password_hash': generate_password_hash(password, method=HASH_METHOD), 'role': role}


@pytest.fixture
def webui_users(tmp_path, monkeypatch):
    """Returns setup(auth_module, users, users_d=None, login=None, extra_d=None): writes users.yml
    (and users.d/*.yml) in tmp_path and points the webui_auth module of a pack at them.
      users    {name: role}, or {name: entry} for a raw entry
      users_d  {filename: {name: role or raw entry}}
      login    the "login" mapping of users.yml (failed logins settings), none when None
      extra_d  {filename: raw content} more users.d files"""

    def entries(users):
        result = {}
        for name, value in users.items():
            result[name] = user_entry(name, value) if isinstance(value, str) else value
        return result

    def setup(auth, users, users_d=None, login=None, extra_d=None):
        users_file = tmp_path / 'users.yml'
        users_folder = tmp_path / 'users.d'
        users_folder.mkdir(exist_ok=True)
        content = {'users': entries(users)}
        if login is not None:
            content['login'] = login
        users_file.write_text(yaml.safe_dump(content))
        for filename, file_users in (users_d or {}).items():
            (users_folder / filename).write_text(yaml.safe_dump({'users': entries(file_users)}))
        for filename, raw in (extra_d or {}).items():
            (users_folder / filename).write_text(yaml.safe_dump(raw))
        monkeypatch.setattr(auth, 'USERS_FILE', str(users_file))
        monkeypatch.setattr(auth, 'USERS_FOLDER', str(users_folder))
        monkeypatch.setattr(auth, 'users_cache', (None, {}, None))
        return users_file

    return setup


def audit_lines(text):
    return [line for line in text.splitlines() if line.startswith('AUDIT ')]
