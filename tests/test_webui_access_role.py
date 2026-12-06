"""
The inventory checks and templates of WebUI users and access (tasks/webui_access_checks.yml,
templates/webui_users.yml.j2 and webui_access.yml.j2, identical in every pack role), run by
ansible-playbook on localhost (specs/webui-authorization: Access configuration is checked).

Skipped when ansible-playbook is not installed (tests/requirements.txt installs ansible-core).
"""

import json
import os
import re
import shutil
import subprocess
import sys

import pytest
import yaml

from conftest import load_module, role_path

ROLE = 'bluebanquise_slurm'
CHECKS = role_path(ROLE, 'tasks', 'webui_access_checks.yml')
TEMPLATES = role_path(ROLE, 'templates')


def ansible_playbook():
    beside = os.path.join(os.path.dirname(sys.executable), 'ansible-playbook')
    if os.path.exists(beside):
        return beside
    return shutil.which('ansible-playbook')


pytestmark = pytest.mark.skipif(ansible_playbook() is None, reason='ansible-playbook is not installed')

INVENTORY = '''[mg_gpu]
c003
c004

[rack_r1]
c001
c002

[rack_r12]
c120
'''

PLAYBOOK = '''- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Checks
      ansible.builtin.import_tasks: {checks}
    - name: Users file
      ansible.builtin.copy:
        content: "{{{{ lookup('ansible.builtin.template', '{templates}/webui_users.yml.j2') }}}}"
        dest: {out}/users.yml
        mode: '0600'
    - name: Access file
      ansible.builtin.copy:
        content: "{{{{ lookup('ansible.builtin.template', '{templates}/webui_access.yml.j2') }}}}"
        dest: {out}/access.yml
        mode: '0600'
    - name: Apache login file
      ansible.builtin.copy:
        content: "{{{{ lookup('ansible.builtin.template', '{templates}/webui_access.conf.j2') }}}}"
        dest: {out}/access.conf
        mode: '0600'
'''

USERS = [
    {'name': 'op', 'password_hash': 'scrypt:x', 'role': 'operator'},
    {'name': 'gpu1', 'password_hash': 'scrypt:x', 'groups': ['gpu-team']},
]

ROLES = {'slurm-operator': ['cluster.read', 'hosts.read', 'slurm.drain']}

BINDINGS = [
    {'group': 'hpc-ops', 'role': 'operator'},
    {'group': 'gpu-team', 'role': 'slurm-operator', 'hosts': ['@mg_gpu', 'gpu[01-04]']},
    {'group': 'hw-vendor', 'role': 'operator', 'hosts': ['@rack_r1'], 'until': '2027-01-31'},
]


def run(tmp_path, variables):
    """Runs the checks and renders both files. Returns (completed process, rendered files or
    None when the play failed)."""
    out = tmp_path / 'out'
    out.mkdir(exist_ok=True)
    (tmp_path / 'inventory.ini').write_text(INVENTORY)
    (tmp_path / 'vars.json').write_text(json.dumps(variables))
    (tmp_path / 'playbook.yml').write_text(PLAYBOOK.format(checks=CHECKS, templates=TEMPLATES, out=out))
    env = dict(os.environ, ANSIBLE_NOCOLOR='1', ANSIBLE_LOCALHOST_WARNING='0', ANSIBLE_RETRY_FILES_ENABLED='0',
               ANSIBLE_PYTHON_INTERPRETER=sys.executable, ANSIBLE_HOME=str(tmp_path / 'ansible'))
    process = subprocess.run(
        [ansible_playbook(), '-i', str(tmp_path / 'inventory.ini'), str(tmp_path / 'playbook.yml'),
         '-e', '@' + str(tmp_path / 'vars.json')],
        capture_output=True, text=True, env=env, cwd=str(tmp_path), timeout=300)
    if process.returncode != 0:
        return process, None
    files = {name: yaml.safe_load((out / name).read_text()) for name in ('users.yml', 'access.yml')}
    files['access.conf'] = (out / 'access.conf').read_text()
    return process, files


def site(**changes):
    variables = {'bluebanquise_webui_users': USERS, 'bluebanquise_webui_roles': ROLES,
                 'bluebanquise_webui_bindings': BINDINGS}
    variables.update(changes)
    return variables


def test_files_as_the_packs_read_them(tmp_path):
    process, files = run(tmp_path, site())
    assert files is not None, process.stdout
    assert files['users.yml']['users'] == {
        'op': {'password_hash': 'scrypt:x', 'role': 'operator'},
        'gpu1': {'password_hash': 'scrypt:x', 'groups': ['gpu-team']},
    }
    assert files['access.yml'] == {
        'roles': ROLES,
        'bindings': [
            {'group': 'hpc-ops', 'role': 'operator', 'scope': 'all', 'until': None},
            {'group': 'gpu-team', 'role': 'slurm-operator', 'scope': {'groups': ['mg_gpu'], 'nodesets': ['gpu[01-04]']}, 'until': None},
            {'group': 'hw-vendor', 'role': 'operator', 'scope': {'groups': ['rack_r1'], 'nodesets': []}, 'until': '2027-01-31'},
        ],
        'inventory_groups': {'mg_gpu': ['c003', 'c004'], 'rack_r1': ['c001', 'c002']},
    }
    # The warning of a custom role without cluster.read is not printed
    assert 'has no cluster.read' not in process.stdout


def test_inventory_without_access_variables(tmp_path):
    """An inventory written before roles and bindings: users with a role only."""
    process, files = run(tmp_path, {'bluebanquise_webui_users': [USERS[0]]})
    assert files is not None, process.stdout
    assert files['access.yml'] == {'roles': {}, 'bindings': [], 'inventory_groups': {}}


def test_access_file_read_by_a_pack(tmp_path, webui_users, monkeypatch):
    """The rendered file gives the scopes the bindings say, in the daemon."""
    process, files = run(tmp_path, site())
    assert files is not None, process.stdout
    auth = load_module(ROLE, 'files/lib/webui_auth.py', 'webui_auth_rendered')
    access = auth.load_access(str(tmp_path / 'out' / 'access.yml'))
    assert [str(b['scope']) if b['scope'] is not None else 'all' for b in access['bindings']] == [
        'all', 'c[003-004],gpu[01-04]', 'c[001-002]']


@pytest.mark.parametrize('changes, message', [
    ({'bluebanquise_webui_roles': {'bad': ['slurm.reboot']}}, "role bad"),
    ({'bluebanquise_webui_roles': {'operator': ['access.read']}}, 'role operator'),
    ({'bluebanquise_webui_bindings': [{'group': 'g', 'role': 'chief'}]}, "'group': 'g', 'role': 'chief'"),
    ({'bluebanquise_webui_bindings': [{'group': 'g', 'role': 'viewer', 'hosts': ['@mg_none']}]}, 'unknown inventory group(s) mg_none'),
    ({'bluebanquise_webui_bindings': [{'group': 'g', 'role': 'viewer', 'hosts': ['c*']}]}, 'invalid nodeset(s) c*'),
    ({'bluebanquise_webui_bindings': [{'group': 'g', 'role': 'viewer', 'until': '31/01/2027'}]}, 'until 31/01/2027 is not a date'),
    ({'bluebanquise_webui_bindings': [{'group': 'g', 'role': 'viewer', 'hosts': 'c001'}]}, 'and hosts absent'),
    ({'bluebanquise_webui_users': [{'name': 'x', 'password_hash': 'scrypt:x'}]}, 'user x needs'),
    ({'bluebanquise_webui_users': [{'name': 'x', 'password_hash': 'scrypt:x', 'groups': 'gpu-team'}]}, 'user x needs'),
])
def test_role_fails_naming_the_faulty_entry(tmp_path, changes, message):
    process, files = run(tmp_path, site(**changes))
    assert files is None
    assert message in process.stdout, process.stdout


def test_role_without_cluster_read_is_warned(tmp_path):
    process, files = run(tmp_path, site(bluebanquise_webui_roles={'drainer': ['hosts.read', 'slurm.drain']},
                                        bluebanquise_webui_bindings=[]))
    assert files is not None, process.stdout
    assert 'role drainer has no cluster.read' in process.stdout


def test_checks_know_every_permission():
    """The permissions listed by the checks are those of webui_auth.py."""
    auth = load_module(ROLE, 'files/lib/webui_auth.py', 'webui_auth_permissions')
    text = open(CHECKS).read()
    block = re.search(r"difference\((\[.*?\])\)", text, re.S).group(1)
    assert yaml.safe_load(block) == list(auth.PERMISSIONS)


def test_readme_example_passes_the_checks(tmp_path):
    """The access example of the federator README (Access, Bindings and scopes) is valid."""
    text = open(role_path('bluebanquise_federator', 'README.md')).read()
    example = re.search(r'<!-- access-example[^>]*-->\n```yaml\n(.*?)```', text, re.S).group(1)
    process, files = run(tmp_path, yaml.safe_load(example))
    assert files is not None, process.stdout
    assert files['access.yml']['inventory_groups'] == {'mg_gpu': ['c003', 'c004'], 'rack_r12': ['c120']}


# ─── login mode (specs/webui-oidc-login, specs/webui-emergency-access) ──────────

OIDC = {
    'bluebanquise_webui_auth': 'oidc',
    'bluebanquise_webui_https_only': True,
    'bluebanquise_webui_oidc_issuer': 'https://idp.example.com/realms/hpc/',
    'bluebanquise_webui_oidc_client_id': 'bluebanquise-webui',
    'bluebanquise_webui_oidc_client_secret': 's3cret-value',
    'bluebanquise_webui_oidc_crypto_passphrase': 'a-long-random-passphrase',
}


def directives(text):
    """Apache directives of a rendered file, comments and blank lines left out."""
    return [line.strip() for line in text.splitlines() if line.strip() and not line.strip().startswith('#')]


def test_local_mode_apache_file_only_removes_identity_headers(tmp_path):
    process, files = run(tmp_path, site())
    assert files is not None, process.stdout
    assert directives(files['access.conf']) == [
        'RequestHeader unset X-BlueBanquise-Auth early',
        'RequestHeader unset X-BlueBanquise-User early',
        'RequestHeader unset X-BlueBanquise-Groups early',
        'RequestHeader unset X-BlueBanquise-Client early',
    ]


def test_oidc_mode_apache_file(tmp_path):
    process, files = run(tmp_path, site(**OIDC))
    assert files is not None, process.stdout
    lines = directives(files['access.conf'])
    for expected in (
        'OIDCProviderMetadataURL https://idp.example.com/realms/hpc/.well-known/openid-configuration',
        'OIDCClientID "bluebanquise-webui"',
        'OIDCClientSecret "s3cret-value"',
        'OIDCRedirectURI "/webui/oidc-callback"',
        'OIDCScope "openid profile email groups"',
        'OIDCRemoteUserClaim preferred_username',
        'OIDCPassClaimsAs environment',
        'OIDCSessionInactivityTimeout 3600',
        'OIDCSessionMaxDuration 28800',
        '<Location "/webui/">',
        'AuthType openid-connect',
        'RequestHeader set X-BlueBanquise-Auth "oidc"',
        'RequestHeader set X-BlueBanquise-Groups "expr=%{reqenv:OIDC_CLAIM_groups}"',
        'OIDCUnAuthAction 401',
        '<Location "/webui/logged-out">',
    ):
        assert expected in lines, expected
    assert not any(line.startswith('Listen') for line in lines)


def test_emergency_listener_on_loopback_only(tmp_path):
    process, files = run(tmp_path, site(bluebanquise_webui_emergency_port=8443, bluebanquise_webui_oidc_groups_claim='roles', **OIDC))
    assert files is not None, process.stdout
    lines = directives(files['access.conf'])
    assert 'Listen 127.0.0.1:8443' in lines and '<VirtualHost 127.0.0.1:8443>' in lines
    assert 'RequestHeader set X-BlueBanquise-Auth "local"' in lines
    assert 'RequestHeader set X-BlueBanquise-Groups "expr=%{reqenv:OIDC_CLAIM_roles}"' in lines


def test_emergency_port_in_local_mode_is_warned(tmp_path):
    process, files = run(tmp_path, site(bluebanquise_webui_emergency_port=8443))
    assert files is not None, process.stdout
    assert 'no emergency listener is added' in process.stdout
    assert not any(line.startswith('Listen') for line in directives(files['access.conf']))


@pytest.mark.parametrize('changes, message', [
    ({'bluebanquise_webui_auth': 'saml'}, 'bluebanquise_webui_auth must be local'),
    ({'bluebanquise_webui_oidc_issuer': None}, 'set bluebanquise_webui_oidc_issuer'),
    ({'bluebanquise_webui_oidc_issuer': 'http://idp.example.com'}, 'set bluebanquise_webui_oidc_issuer'),
    ({'bluebanquise_webui_oidc_client_secret': 'with"quote'}, 'set bluebanquise_webui_oidc_issuer'),
    ({'bluebanquise_webui_oidc_client_secret': 'with\\backslash'}, 'set bluebanquise_webui_oidc_issuer'),
    ({'bluebanquise_webui_oidc_crypto_passphrase': 'short'}, 'set bluebanquise_webui_oidc_issuer'),
    ({'bluebanquise_webui_oidc_scopes': 'profile email'}, 'scopes include openid'),
    ({'bluebanquise_webui_oidc_groups_claim': 'groups"; Require all granted'}, 'claims are names'),
    ({'bluebanquise_webui_https_only': False}, 'the session\ncookies would travel unencrypted'),
    ({'bluebanquise_webui_emergency_port': 'x'}, 'bluebanquise_webui_emergency_port must be a free TCP port'),
    ({'bluebanquise_webui_emergency_port': 443}, 'bluebanquise_webui_emergency_port must be a free TCP port'),
])
def test_oidc_checks_fail(tmp_path, changes, message):
    variables = dict(OIDC, **changes)
    variables = {key: value for key, value in variables.items() if value is not None}
    process, files = run(tmp_path, site(**variables))
    assert files is None
    assert ' '.join(message.split()) in ' '.join(process.stdout.split()), process.stdout


@pytest.mark.parametrize('uri, ok', [('https://hpc.example.com/webui/oidc-callback', True),
                                     ('https://hpc.example.com/webui/other', False),
                                     ('https://evil.example.com/webui/oidc-callback?x=1', False)])
def test_redirect_uri_is_the_callback_of_the_webui(tmp_path, uri, ok):
    process, files = run(tmp_path, site(bluebanquise_webui_oidc_redirect_uri=uri, **OIDC))
    assert (files is not None) == ok, process.stdout
    if ok:
        assert 'OIDCRedirectURI "{}"'.format(uri) in directives(files['access.conf'])


def test_other_webui_path(tmp_path):
    process, files = run(tmp_path, site(bluebanquise_webui_path='/hpc1/webui', **OIDC))
    assert files is not None, process.stdout
    lines = directives(files['access.conf'])
    assert '<Location "/hpc1/webui/">' in lines and 'OIDCRedirectURI "/hpc1/webui/oidc-callback"' in lines
    assert '<LocationMatch "^/hpc1/webui/[^/]+/api/">' in lines and '<Location "/hpc1/webui/logged-out">' in lines


def test_lab_may_allow_http(tmp_path):
    variables = dict(OIDC, bluebanquise_webui_https_only=False, bluebanquise_webui_oidc_issuer='http://localhost:5556/dex',
                     bluebanquise_webui_oidc_allow_http=True)
    process, files = run(tmp_path, site(**variables))
    assert files is not None, process.stdout


# ─── pack files on the Unix socket (specs/webui-transport-security) ─────────────

PACK_PLAYBOOK = '''- hosts: localhost
  connection: local
  gather_facts: false
  tasks:
    - name: Role variables
      ansible.builtin.include_vars: {role}/defaults/main.yml
    - name: Role constants
      ansible.builtin.include_vars: {role}/vars/main.yml
    - name: OS variables
      ansible.builtin.include_vars: {role}/vars/Debian.yml
    - name: Render
      ansible.builtin.copy:
        content: "{{{{ lookup('ansible.builtin.template', '{role}/templates/' + item) }}}}"
        dest: "{out}/{{{{ item }}}}"
        mode: '0600'
      loop: {templates}
'''

PACK_FILES = {
    'bluebanquise_federator': ('cluster', 'bluebanquise-webui-federator.conf.j2', 'bluebanquise-federator.service.j2', 'bluebanquise-federator.yml.j2'),
    'bluebanquise_operation': ('operation', 'bluebanquise-webui-operation.conf.j2', 'bluebanquise-operation-api.service.j2', 'bluebanquise-operation.yml.j2'),
    'bluebanquise_slurm': ('slurm', 'bluebanquise-webui-slurm.conf.j2', 'bluebanquise-slurm-api.service.j2', 'bluebanquise-slurm.yml.j2'),
    'bluebanquise_supervision': ('supervision', 'bluebanquise-webui-supervision.conf.j2', 'bluebanquise-supervision-api.service.j2', 'bluebanquise-supervision.yml.j2'),
}


@pytest.mark.parametrize('role', sorted(PACK_FILES))
def test_pack_files_use_the_unix_socket(tmp_path, role):
    name, apache, service, settings = PACK_FILES[role]
    out = tmp_path / 'out'
    out.mkdir()
    (tmp_path / 'playbook.yml').write_text(PACK_PLAYBOOK.format(role=role_path(role), out=out, templates=json.dumps([apache, service, settings])))
    env = dict(os.environ, ANSIBLE_NOCOLOR='1', ANSIBLE_LOCALHOST_WARNING='0', ANSIBLE_PYTHON_INTERPRETER=sys.executable,
               ANSIBLE_HOME=str(tmp_path / 'ansible'))
    process = subprocess.run([ansible_playbook(), '-i', 'localhost,', str(tmp_path / 'playbook.yml'),
                              '-e', json.dumps({'bluebanquise_webui_auth': 'oidc', 'bluebanquise_webui_bluebanquise_version': '3.4.1'})],
                             capture_output=True, text=True, env=env, cwd=str(tmp_path), timeout=300)
    assert process.returncode == 0, process.stdout
    socket = '/run/bluebanquise-webui/{}.sock'.format(name)
    lines = directives((out / apache).read_text())
    assert 'ProxyPass "/webui/{0}/" "unix:{1}|http://localhost/webui/{0}/"'.format(name, socket) in lines
    assert 'ProxyPassReverse "/webui/{0}/" "http://localhost/webui/{0}/"'.format(name) in lines
    assert not any('127.0.0.1' in line for line in lines)
    unit = (out / service).read_text()
    assert any(line.startswith('ReadWritePaths=') and '/run/bluebanquise-webui' in line.split('=', 1)[1].split() for line in unit.splitlines())
    values = yaml.safe_load((out / settings).read_text())
    assert values['api_socket'] == socket and values['auth'] == 'oidc'
    assert 'api_port' not in values and 'api_bind' not in values


# ─── API tokens and client bindings (specs/webui-api-tokens) ────────────────────

TOKEN_HASH = 'sha256:' + 'ab' * 32


def test_tokens_and_client_bindings_rendered(tmp_path):
    process, files = run(tmp_path, site(
        bluebanquise_webui_api_tokens=[{'name': 'backup', 'token_hash': TOKEN_HASH, 'groups': ['readers'], 'until': '2027-06-30'},
                                       {'name': 'drainer', 'token_hash': TOKEN_HASH}],
        bluebanquise_webui_bindings=BINDINGS + [{'client': 'nightly-drain', 'role': 'slurm-operator', 'hosts': ['@mg_gpu']}]))
    assert files is not None, process.stdout
    assert files['users.yml']['tokens'] == {
        'backup': {'token_hash': TOKEN_HASH, 'groups': ['readers'], 'until': '2027-06-30'},
        'drainer': {'token_hash': TOKEN_HASH, 'groups': [], 'until': None},
    }
    assert files['access.yml']['bindings'][-1] == {'client': 'nightly-drain', 'role': 'slurm-operator',
                                                   'scope': {'groups': ['mg_gpu'], 'nodesets': []}, 'until': None}


def test_tokens_file_read_by_a_pack(tmp_path):
    process, files = run(tmp_path, site(bluebanquise_webui_api_tokens=[{'name': 'backup', 'token_hash': TOKEN_HASH, 'groups': ['readers']}]))
    assert files is not None, process.stdout
    auth = load_module(ROLE, 'files/lib/webui_auth.py', 'webui_auth_tokens')
    tokens = auth.file_tokens('users.yml', yaml.safe_load((tmp_path / 'out' / 'users.yml').read_text()))
    assert tokens == {'backup': {'token_hash': TOKEN_HASH, 'groups': ('readers',), 'until': None}}


@pytest.mark.parametrize('changes, message', [
    ({'bluebanquise_webui_api_tokens': [{'name': 'with space', 'token_hash': TOKEN_HASH}]}, 'with space needs a name'),
    ({'bluebanquise_webui_api_tokens': [{'name': 'backup', 'token_hash': 'plain-secret'}]}, 'backup needs a name'),
    ({'bluebanquise_webui_api_tokens': [{'name': 'backup', 'token_hash': TOKEN_HASH, 'until': 'never'}]}, 'backup needs a name'),
    ({'bluebanquise_webui_api_tokens': [{'name': 'a', 'token_hash': TOKEN_HASH}, {'name': 'a', 'token_hash': TOKEN_HASH}]}, 'a token name is used twice'),
    ({'bluebanquise_webui_bindings': [{'group': 'g', 'client': 'c', 'role': 'viewer'}]}, 'needs a group or a client'),
    ({'bluebanquise_webui_bindings': [{'client': 'a b', 'role': 'viewer'}]}, 'needs a group or a client'),
    ({'bluebanquise_webui_bindings': [{'role': 'viewer'}]}, 'needs a group or a client'),
])
def test_token_and_client_checks_fail(tmp_path, changes, message):
    process, files = run(tmp_path, site(**changes))
    assert files is None
    assert message in ' '.join(process.stdout.split()), process.stdout


TOKENS = dict(OIDC, bluebanquise_webui_oidc_api_tokens=True,
              bluebanquise_webui_oidc_jwks_uri='https://idp.example.com/realms/hpc/protocol/openid-connect/certs')


def test_identity_provider_tokens_in_the_apache_file(tmp_path):
    process, files = run(tmp_path, site(**TOKENS))
    assert files is not None, process.stdout
    lines = directives(files['access.conf'])
    for expected in (
        'OIDCOAuthVerifyJwksUri https://idp.example.com/realms/hpc/protocol/openid-connect/certs',
        'OIDCOAuthRemoteUserClaim sub',
        'Require claim "iss:https://idp.example.com/realms/hpc/"',
        'Require claim "aud:bluebanquise-webui"',
        'AuthType auth-openidc',
        'RequestHeader set X-BlueBanquise-Auth "token" "expr=%{AUTH_TYPE} == \'oauth20\'"',
        'RequestHeader set X-BlueBanquise-Client "expr=%{reqenv:OIDC_CLAIM_azp}" "expr=%{AUTH_TYPE} == \'oauth20\'"',
        'RequestHeader unset X-BlueBanquise-Client early',
    ):
        assert expected in lines, expected
    # Pages keep the session only
    assert lines.index('AuthType openid-connect') < lines.index('AuthType auth-openidc')


def test_no_token_settings_without_tokens(tmp_path):
    process, files = run(tmp_path, site(**OIDC))
    assert files is not None, process.stdout
    assert not any(line.startswith('OIDCOAuth') or line == 'AuthType auth-openidc' for line in directives(files['access.conf']))


@pytest.mark.parametrize('changes', [
    {'bluebanquise_webui_oidc_jwks_uri': None},
    {'bluebanquise_webui_oidc_jwks_uri': 'http://idp.example.com/keys'},
    {'bluebanquise_webui_oidc_client_claim': 'azp"x'},
])
def test_identity_provider_token_checks_fail(tmp_path, changes):
    variables = {key: value for key, value in dict(TOKENS, **changes).items() if value is not None}
    process, files = run(tmp_path, site(**variables))
    assert files is None
    assert 'bluebanquise_webui_oidc_api_tokens is true' in ' '.join(process.stdout.split()), process.stdout


def test_local_tokens_in_oidc_mode_are_warned(tmp_path):
    process, files = run(tmp_path, site(bluebanquise_webui_api_tokens=[{'name': 'backup', 'token_hash': TOKEN_HASH}], **OIDC))
    assert files is not None, process.stdout
    assert 'local API tokens are refused' in ' '.join(process.stdout.split())
