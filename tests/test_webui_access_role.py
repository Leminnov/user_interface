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
