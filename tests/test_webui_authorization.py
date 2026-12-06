"""
Permissions, roles, scoped bindings and the access views (specs/webui-authorization,
specs/webui-access-page, specs/pack-input-validation).

webui_auth.py is identical in every pack (resources/workflow/check_duplicated_files.py): the rules
are tested through the pack whose routes show them best, with their real before_request chain.
"""

import datetime
import logging
import os

import pytest
import yaml

from conftest import audit_lines, basic, load_pack, role_path, user_entry

PACKS = [
    ('bluebanquise_federator', 'bluebanquise-federator'),
    ('bluebanquise_operation', 'bluebanquise-operation-api'),
    ('bluebanquise_slurm', 'bluebanquise-slurm-api'),
    ('bluebanquise_supervision', 'bluebanquise-supervision-api'),
]

NODES = ['c001', 'c002', 'c003', 'c004', 'login1']

# The level each route needed before permissions (ROUTE_LEVELS): the built-in roles must give
# exactly the same answers
OLD_VIEWER_ROUTES = {
    'bluebanquise_federator': {'get_openapi', 'get_hosts', 'get_about', 'get_packs', 'index_page',
                               'packs_page', 'api_docs_page', 'static_file'},
    'bluebanquise_operation': {'get_openapi', 'get_summary', 'static_file'},
    'bluebanquise_slurm': {'get_openapi', 'get_summary', 'static_file'},
    'bluebanquise_supervision': {'get_openapi', 'get_summary', 'static_file'},
}

# Routes added with permissions (no level before)
NEW_ROUTES = {'get_me', 'get_access', 'get_access_who', 'access_page'}

SLURM_OPERATOR = ['cluster.read', 'hosts.read', 'slurm.drain']


# ─── packs ──────────────────────────────────────────────────────────────────────

@pytest.fixture
def slurm(tmp_path, webui_users):
    tmp_path = tmp_path / 'slurm'
    tmp_path.mkdir()
    module = load_pack('bluebanquise_slurm', 'bluebanquise-slurm-api')
    for folder in ('jobs', 'requests'):
        (tmp_path / folder).mkdir()
    nodes = {name: {'state': 'idle', 'reason': '', 'reason_time': '', 'partitions': ['all']} for name in NODES}
    (tmp_path / 'state.yml').write_text(yaml.safe_dump({
        'as_of': 1794746670, 'error': None, 'nodes': nodes,
        'cpus': {'allocated': 0, 'idle': 8, 'other': 0, 'total': 8}, 'jobs': {'running': 0, 'pending': 0},
    }))
    module.settings = {
        'state_file': str(tmp_path / 'state.yml'), 'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'), 'refresh_interval': 30, 'version': 'test',
        'webui_path': role_path('bluebanquise_slurm', 'files', 'webui'),
        'webui_packs': [{'name': 'cluster', 'label': 'Cluster overview'}, {'name': 'slurm', 'label': 'Slurm'}],
    }
    module.hosts = {}
    module.webui_auth.pack = 'slurm'
    module.tmp_path = tmp_path
    return module


@pytest.fixture
def operation(tmp_path, webui_users):
    tmp_path = tmp_path / 'operation'
    tmp_path.mkdir()
    module = load_pack('bluebanquise_operation', 'bluebanquise-operation-api')
    for folder in ('jobs', 'requests', 'consoles'):
        (tmp_path / folder).mkdir()
    (tmp_path / 'power.yml').write_text(yaml.safe_dump({}))
    module.settings = {
        'jobs_path': str(tmp_path / 'jobs'), 'requests_path': str(tmp_path / 'requests'),
        'power_file': str(tmp_path / 'power.yml'), 'console_path': str(tmp_path / 'consoles'),
        'status_interval': 60, 'version': 'test',
    }
    module.hosts = {name: {'group': 'fn_compute', 'bmc': name + '-bmc', 'protocol': 'IPMI'} for name in NODES}
    module.webui_auth.pack = 'operation'
    return module


@pytest.fixture
def supervision(tmp_path, webui_users):
    tmp_path = tmp_path / 'supervision'
    tmp_path.mkdir()
    module = load_pack('bluebanquise_supervision', 'bluebanquise-supervision-api')
    for folder in ('hosts', 'jobs', 'requests'):
        (tmp_path / folder).mkdir()
    module.settings = {
        'hosts_data_path': str(tmp_path / 'hosts'), 'jobs_path': str(tmp_path / 'jobs'),
        'requests_path': str(tmp_path / 'requests'), 'loop_interval': 1800, 'version': 'test',
    }
    module.hosts = {name: {'group': 'fn_compute'} for name in NODES}
    module.webui_auth.pack = 'supervision'
    return module


@pytest.fixture
def federator(webui_users):
    module = load_pack('bluebanquise_federator', 'bluebanquise-federator')
    module.settings = {'version': 'test', 'webui_packs': [{'name': 'cluster', 'label': 'Cluster overview'}],
                       'webui_path': role_path('bluebanquise_federator', 'files', 'webui')}
    module.hosts = {name: {'group': 'fn_compute', 'groups': ['fn_compute'], 'network_interfaces': []} for name in NODES}
    module.app.template_folder = role_path('bluebanquise_federator', 'files', 'webui', 'templates')
    module.webui_auth.pack = 'cluster'
    return module


# A site: hpc-ops operators everywhere, gpu-team drains c[003-004] (inventory group mg_gpu), a
# vendor operates rack_r1 until the end of 2027-01-31
ROLES = {'slurm-operator': SLURM_OPERATOR}
GROUPS = {'mg_gpu': ['c003', 'c004'], 'rack_r1': ['c001', 'c002']}
BINDINGS = [
    {'group': 'hpc-ops', 'role': 'operator', 'scope': 'all', 'until': None},
    {'group': 'gpu-team', 'role': 'slurm-operator', 'scope': {'groups': ['mg_gpu'], 'nodesets': []}, 'until': None},
    {'group': 'hw-vendor', 'role': 'operator', 'scope': {'groups': ['rack_r1'], 'nodesets': []}, 'until': '2027-01-31'},
    {'group': 'auditors', 'role': 'admin', 'scope': 'all', 'until': None},
]


def site(module, webui_users, webui_access, bindings=None, roles=None):
    webui_users(module.webui_auth, {
        'view': 'viewer', 'op': 'operator', 'adm': 'admin',
        'ops1': user_entry('ops1', None, groups=['hpc-ops']),
        'gpu1': user_entry('gpu1', None, groups=['gpu-team']),
        'both': user_entry('both', None, groups=['gpu-team', 'hpc-ops']),
        'vendor': user_entry('vendor', None, groups=['hw-vendor']),
        'nobody': user_entry('nobody', None, groups=['no-binding']),
    })
    webui_access(roles=ROLES if roles is None else roles, bindings=BINDINGS if bindings is None else bindings,
                 inventory_groups=GROUPS)
    return module.app.test_client()


def drain(client, hosts, user):
    return client.post('/api/drain', json={'hosts': hosts, 'reason': 'maintenance'}, headers=basic(user))


def requests_written(slurm):
    return os.listdir(slurm.tmp_path / 'requests')


@pytest.fixture
def on_day(monkeypatch):
    """Sets the current day (UTC) of every webui_auth module loaded by the test."""
    def setup(module, day):
        monkeypatch.setattr(module.webui_auth, 'today', lambda: day)
    return setup


# ─── every route needs one permission ───────────────────────────────────────────

@pytest.mark.parametrize('role, script', PACKS)
def test_every_route_has_a_valid_permission(role, script):
    module = load_pack(role, script)
    allowed = set(module.webui_auth.PERMISSIONS) | {module.webui_auth.LOGIN_ONLY}
    for rule in module.app.url_map.iter_rules():
        assert module.ROUTE_PERMISSIONS.get(rule.endpoint) in allowed, rule.rule


@pytest.mark.parametrize('role, script', PACKS)
def test_builtin_roles_keep_the_old_levels(role, script):
    """A route a viewer could use is still a cluster.read (or login only) route; any other needed
    operator before and still does: operator has every permission but access.read."""
    module = load_pack(role, script)
    builtin = module.webui_auth.BUILTIN_ROLES
    assert builtin['viewer'] == {'cluster.read'}
    assert builtin['operator'] == set(module.webui_auth.PERMISSIONS) - {'access.read'}
    assert builtin['admin'] == set(module.webui_auth.PERMISSIONS)
    for endpoint, permission in module.ROUTE_PERMISSIONS.items():
        if endpoint in NEW_ROUTES:
            continue
        was_viewer = endpoint in OLD_VIEWER_ROUTES[role]
        assert was_viewer == (permission in ('cluster.read', 'login')), endpoint
        assert permission != 'access.read', endpoint


def test_login_only_routes_without_any_permission(federator, webui_users, webui_access):
    client = site(federator, webui_users, webui_access)
    assert client.get('/static/bluebanquise-webui.css', headers=basic('nobody')).status_code == 200
    me = client.get('/api/me', headers=basic('nobody'))
    assert me.status_code == 200 and me.get_json()['permissions'] == []
    assert client.get('/api/hosts', headers=basic('nobody')).status_code == 403
    assert client.get('/', headers=basic('nobody')).status_code == 403


def test_viewer_drain_is_refused_and_audited(slurm, webui_users, webui_access, capsys):
    client = site(slurm, webui_users, webui_access)
    response = drain(client, 'c001', 'view')
    assert response.status_code == 403
    assert response.get_json()['error'] == 'slurm.drain permission needed, view does not have it'
    line = audit_lines(capsys.readouterr().out)[0]
    assert 'user="view"' in line and 'permission="slurm.drain"' in line and 'result="refused"' in line


def test_existing_inventory_keeps_its_rights(slurm, webui_users):
    """Users with a role only, no access file at all (an inventory written before this change)."""
    webui_users(slurm.webui_auth, {'view': 'viewer', 'op': 'operator'})
    client = slurm.app.test_client()
    assert drain(client, 'c[001-004],login1', 'op').status_code == 202
    assert client.get('/api/hosts', headers=basic('op')).get_json()['counts']['ok'] + 0 >= 0
    assert len(client.get('/api/hosts', headers=basic('op')).get_json()['hosts']) == len(NODES)
    assert client.get('/api/summary', headers=basic('view')).status_code == 200
    assert client.get('/api/hosts', headers=basic('view')).status_code == 403


# ─── roles and bindings ─────────────────────────────────────────────────────────

def test_custom_role_gives_only_its_permissions(slurm, operation, supervision, webui_users, webui_access):
    bindings = [{'group': 'gpu-team', 'role': 'slurm-operator', 'scope': 'all', 'until': None}]
    assert drain(site(slurm, webui_users, webui_access, bindings), 'c001', 'gpu1').status_code == 202
    client = site(operation, webui_users, webui_access, bindings)
    power = client.post('/api/power', json={'hosts': 'c001', 'action': 'off'}, headers=basic('gpu1'))
    assert power.status_code == 403 and 'operation.power permission needed' in power.get_json()['error']
    client = site(supervision, webui_users, webui_access, bindings)
    maintenance = client.post('/api/hosts/c001/maintenance', json={'reason': 'x'}, headers=basic('gpu1'))
    assert maintenance.status_code == 403


def test_bindings_add_up(slurm, webui_users, webui_access):
    """both: operator on every host (hpc-ops) and slurm-operator on mg_gpu (gpu-team)"""
    client = site(slurm, webui_users, webui_access)
    assert drain(client, 'c[001-004],login1', 'both').status_code == 202
    with slurm.app.test_request_context('/api/hosts', headers=basic('both')):
        slurm.webui_auth.check_request(slurm.ROUTE_PERMISSIONS)
        assert slurm.webui_auth.role_names() == ['operator', 'slurm-operator']
        assert slurm.webui_auth.g.access['slurm.drain'] is None


def test_binding_ends_after_its_last_day(slurm, webui_users, webui_access, on_day):
    client = site(slurm, webui_users, webui_access)
    on_day(slurm, datetime.date(2027, 1, 31))
    assert drain(client, 'c001', 'vendor').status_code == 202
    on_day(slurm, datetime.date(2027, 2, 1))
    response = drain(client, 'c002', 'vendor')
    assert response.status_code == 403 and 'slurm.drain permission needed' in response.get_json()['error']


def test_local_user_gets_the_access_of_its_groups(federator, webui_users, webui_access):
    client = site(federator, webui_users, webui_access)
    me = client.get('/api/me', headers=basic('gpu1')).get_json()
    assert me == {
        'user': 'gpu1', 'groups': ['gpu-team'], 'roles': ['slurm-operator'],
        # cluster.read is about the whole cluster: the scope limits only the host permissions
        'permissions': [{'permission': 'cluster.read', 'hosts': 'all'}, {'permission': 'hosts.read', 'hosts': 'c[003-004]'},
                        {'permission': 'slurm.drain', 'hosts': 'c[003-004]'}],
        'bindings': [{'group': 'gpu-team', 'client': None, 'role': 'slurm-operator',
                      'scope': {'groups': ['mg_gpu'], 'nodesets': []}, 'until': None}],
    }
    me = client.get('/api/me', headers=basic('op')).get_json()
    assert me['roles'] == ['operator'] and me['bindings'] == [{'group': None, 'client': None, 'role': 'operator', 'scope': 'all', 'until': None}]


# ─── scopes ─────────────────────────────────────────────────────────────────────

def test_host_routes_follow_the_scope(slurm, supervision, webui_users, webui_access, capsys):
    client = site(slurm, webui_users, webui_access)
    assert client.get('/api/hosts/c003', headers=basic('gpu1')).status_code == 200
    refused = client.get('/api/hosts/c001', headers=basic('gpu1'))
    assert refused.status_code == 403 and refused.get_json()['error'] == 'hosts.read permission does not cover c001'
    assert client.get('/hosts/c001', headers=basic('gpu1')).status_code == 403
    # A write about one host: refused before it runs, audited with the host outside
    bindings = [{'group': 'gpu-team', 'role': 'operator', 'scope': {'groups': ['mg_gpu'], 'nodesets': []}, 'until': None}]
    client = site(supervision, webui_users, webui_access, bindings)
    capsys.readouterr()
    response = client.post('/api/hosts/c001/notes', json={'text': 'hello'}, headers=basic('gpu1'))
    assert response.status_code == 403
    line = audit_lines(capsys.readouterr().out)[0]
    assert 'permission="supervision.annotate"' in line and 'outside="c001"' in line and 'result="refused"' in line
    assert client.post('/api/hosts/c003/notes', json={'text': 'hello'}, headers=basic('gpu1')).status_code == 200


def test_request_on_several_hosts_is_all_or_nothing(slurm, webui_users, webui_access, capsys):
    client = site(slurm, webui_users, webui_access)
    capsys.readouterr()
    response = drain(client, 'c[002-004]', 'gpu1')
    assert response.status_code == 403
    assert response.get_json()['error'] == 'slurm.drain permission does not cover c002'
    assert requests_written(slurm) == []
    line = audit_lines(capsys.readouterr().out)[0]
    assert 'permission="slurm.drain"' in line and 'outside="c002"' in line and 'result="refused"' in line
    assert drain(client, 'c[003-004]', 'gpu1').status_code == 202


def test_power_on_several_hosts_is_all_or_nothing(operation, webui_users, webui_access):
    bindings = [{'group': 'hw-vendor', 'role': 'operator', 'scope': {'groups': ['rack_r1'], 'nodesets': ['login1']}, 'until': None}]
    client = site(operation, webui_users, webui_access, bindings)
    response = client.post('/api/power', json={'hosts': 'c[001-004]', 'action': 'off'}, headers=basic('vendor'))
    assert response.status_code == 403 and response.get_json()['error'] == 'operation.power permission does not cover c[003-004]'
    assert os.listdir(operation.settings['requests_path']) == []
    assert client.post('/api/power', json={'hosts': 'c[001-002],login1', 'action': 'off'}, headers=basic('vendor')).status_code == 202


def test_lists_follow_the_scope(slurm, webui_users, webui_access):
    client = site(slurm, webui_users, webui_access)
    job_all = drain(client, 'c[001-004]', 'op').get_json()['job']
    hosts = client.get('/api/hosts', headers=basic('gpu1')).get_json()
    assert [host['host'] for host in hosts['hosts']] == ['c003', 'c004']
    assert sum(hosts['counts'].values()) == 2
    # The job of c[001-004] is not shown to gpu1, nor readable by id
    assert client.get('/api/jobs', headers=basic('gpu1')).get_json()['jobs'] == []
    assert client.get('/api/jobs/' + job_all, headers=basic('gpu1')).status_code == 403
    assert client.get('/jobs/' + job_all, headers=basic('gpu1')).status_code == 403
    assert [job['job'] for job in client.get('/api/jobs', headers=basic('op')).get_json()['jobs']] == [job_all]


def test_summary_stays_whole(slurm, webui_users, webui_access):
    """The overview map: every host's state, for anyone with cluster.read"""
    client = site(slurm, webui_users, webui_access)
    summary = client.get('/api/summary', headers=basic('gpu1')).get_json()
    assert sorted(summary['hosts']) == NODES


def test_federator_map_links_only_readable_hosts(federator, webui_users, webui_access):
    client = site(federator, webui_users, webui_access)
    hosts = client.get('/api/hosts', headers=basic('gpu1')).get_json()['hosts']
    assert {host['host']: host['readable'] for host in hosts} == {
        'c001': False, 'c002': False, 'c003': True, 'c004': True, 'login1': False}


def test_page_permissions(slurm, webui_users, webui_access):
    site(slurm, webui_users, webui_access)
    with slurm.app.test_request_context('/hosts/c003', headers=basic('gpu1')):
        assert slurm.webui_auth.check_request(slurm.ROUTE_PERMISSIONS) is None
        on_c003 = slurm.webui_auth.page_permissions('c003')
        assert {p for p, ok in on_c003.items() if ok} == set(SLURM_OPERATOR)
        # Outside the scope only cluster.read, about the whole cluster
        assert {p for p, ok in slurm.webui_auth.page_permissions('c001').items() if ok} == {'cluster.read'}
        assert {p for p, ok in slurm.webui_auth.page_permissions().items() if ok} == set(SLURM_OPERATOR)


# ─── access file ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize('roles, binding, message', [
    ({}, {'group': 'g', 'role': 'unknown', 'scope': 'all'}, "unknown role 'unknown'"),
    ({'bad': ['slurm.reboot']}, {'group': 'g', 'role': 'bad', 'scope': 'all'}, "unknown role 'bad'"),
    ({}, {'group': 'g', 'role': 'operator', 'scope': {'groups': ['mg_none'], 'nodesets': []}}, "inventory group 'mg_none'"),
    ({}, {'group': 'g', 'role': 'operator', 'scope': {'groups': [], 'nodesets': ['c[1-']}}, "invalid nodeset 'c[1-'"),
    ({}, {'group': 'g', 'role': 'operator', 'scope': {'groups': [], 'nodesets': []}}, 'needs a list of groups or of nodesets'),
    ({}, {'group': 'g', 'role': 'operator', 'scope': 'everything'}, 'scope must be "all"'),
    ({}, {'group': 'g', 'role': 'operator', 'scope': 'all', 'until': 'tomorrow'}, 'until must be a date'),
    ({}, {'group': '', 'role': 'operator', 'scope': 'all'}, 'group must be a group name'),
])
def test_invalid_binding_is_ignored_others_kept(slurm, webui_users, webui_access, caplog, roles, binding, message):
    good = {'group': 'g', 'role': 'viewer', 'scope': 'all', 'until': None}
    webui_users(slurm.webui_auth, {'u': user_entry('u', None, groups=['g'])})
    webui_access(roles=roles, bindings=[binding, good], inventory_groups=GROUPS)
    client = slurm.app.test_client()
    with caplog.at_level(logging.ERROR):
        assert client.get('/api/summary', headers=basic('u')).status_code == 200
        assert client.get('/api/hosts', headers=basic('u')).status_code == 403
    assert any(message in record.getMessage() and 'binding 1 ignored' in record.getMessage() for record in caplog.records), caplog.text


@pytest.mark.parametrize('roles, message', [
    ({'operator': ['access.read']}, 'role operator is a built-in role'),
    ({'bad': ['slurm.reboot']}, "unknown permission(s) 'slurm.reboot'"),
    ({'bad': []}, 'role bad needs a list of permissions'),
])
def test_invalid_role_is_ignored(slurm, webui_users, webui_access, caplog, roles, message):
    webui_users(slurm.webui_auth, {'u': 'viewer'})
    webui_access(roles=roles)
    with caplog.at_level(logging.ERROR):
        access = slurm.webui_auth.load_access_now()
    assert access['roles']['operator'] == slurm.webui_auth.BUILTIN_ROLES['operator']
    assert 'bad' not in access['roles']
    assert any(message in record.getMessage() for record in caplog.records), caplog.text


def test_access_change_applies_without_restart(slurm, webui_users, webui_access):
    client = site(slurm, webui_users, webui_access)
    assert drain(client, 'c003', 'gpu1').status_code == 202
    webui_access(roles=ROLES, bindings=[b for b in BINDINGS if b['group'] != 'gpu-team'], inventory_groups=GROUPS)
    assert drain(client, 'c004', 'gpu1').status_code == 403


# ─── users with groups (pack-input-validation) ──────────────────────────────────

def test_user_with_groups_and_no_role_logs_in(slurm, webui_users, webui_access):
    client = site(slurm, webui_users, webui_access)
    assert client.get('/api/hosts/c003', headers=basic('gpu1')).status_code == 200


def test_unknown_role_with_groups_keeps_the_groups(slurm, webui_users, webui_access):
    webui_users(slurm.webui_auth, {'x': user_entry('x', 'root', groups=['gpu-team']), 'y': user_entry('y', 'root')})
    webui_access(roles=ROLES, bindings=BINDINGS, inventory_groups=GROUPS)
    client = slurm.app.test_client()
    assert client.get('/api/hosts/c003', headers=basic('x')).status_code == 200
    assert client.get('/api/hosts/c001', headers=basic('x')).status_code == 403
    assert client.get('/api/summary', headers=basic('y')).status_code == 401


@pytest.mark.parametrize('groups', ['gpu-team', [''], [3]])
def test_invalid_groups_can_not_log_in(slurm, webui_users, groups):
    webui_users(slurm.webui_auth, {'x': user_entry('x', 'operator', groups=groups)})
    assert slurm.app.test_client().get('/api/summary', headers=basic('x')).status_code == 401


# ─── access views (webui-access-page) ───────────────────────────────────────────

def test_access_overview_needs_access_read(federator, webui_users, webui_access, on_day):
    client = site(federator, webui_users, webui_access)
    on_day(federator, datetime.date(2027, 2, 1))
    assert client.get('/api/access', headers=basic('op')).status_code == 403
    assert client.get('/access', headers=basic('op')).status_code == 403
    overview = client.get('/api/access', headers=basic('adm')).get_json()
    assert [role['name'] for role in overview['roles']] == ['viewer', 'operator', 'admin', 'slurm-operator']
    assert overview['roles'][3] == {'name': 'slurm-operator', 'builtin': False, 'permissions': SLURM_OPERATOR}
    vendor = [b for b in overview['bindings'] if b['group'] == 'hw-vendor'][0]
    assert vendor['expired'] is True and vendor['until'] == '2027-01-31'
    assert vendor['scope'] == {'groups': ['rack_r1'], 'nodesets': []}
    assert 'operation.power' in vendor['permissions']
    # A group member with access.read (auditors: admin) may read it too
    webui_users(federator.webui_auth, {'aud': user_entry('aud', None, groups=['auditors'])})
    assert client.get('/api/access', headers=basic('aud')).status_code == 200
    assert client.get('/access', headers=basic('aud')).status_code == 200


def test_who_can_power_a_host(federator, webui_users, webui_access, on_day):
    client = site(federator, webui_users, webui_access)
    on_day(federator, datetime.date(2027, 1, 1))
    who = client.get('/api/access/who?permission=operation.power&host=c001', headers=basic('adm')).get_json()
    assert who == {'permission': 'operation.power', 'host': 'c001',
                   'groups': ['auditors', 'hpc-ops', 'hw-vendor'], 'clients': [],
                   'users': ['adm', 'both', 'op', 'ops1', 'vendor'], 'tokens': []}
    who = client.get('/api/access/who?permission=slurm.drain&host=c003', headers=basic('adm')).get_json()
    assert who['groups'] == ['auditors', 'gpu-team', 'hpc-ops'] and 'gpu1' in who['users'] and 'vendor' not in who['users']
    on_day(federator, datetime.date(2027, 2, 1))
    who = client.get('/api/access/who?permission=operation.power&host=c001', headers=basic('adm')).get_json()
    assert 'hw-vendor' not in who['groups'] and 'vendor' not in who['users']


@pytest.mark.parametrize('query', ['permission=slurm.reboot&host=c001', 'permission=slurm.drain&host=c[001-002]',
                                   'permission=slurm.drain&host='])
def test_who_can_checks_its_input(federator, webui_users, webui_access, query):
    client = site(federator, webui_users, webui_access)
    assert client.get('/api/access/who?' + query, headers=basic('adm')).status_code == 400


def test_access_menu_entry_only_with_access_read(federator, webui_users, webui_access):
    client = site(federator, webui_users, webui_access)
    assert b'href="access"' in client.get('/', headers=basic('adm')).data
    assert b'href="access"' not in client.get('/', headers=basic('op')).data


def test_operation_and_supervision_lists_follow_the_scope(operation, supervision, webui_users, webui_access):
    for module in (operation, supervision):
        client = site(module, webui_users, webui_access)
        hosts = client.get('/api/hosts', headers=basic('gpu1')).get_json()
        assert [host['host'] for host in hosts['hosts']] == ['c003', 'c004'], module.webui_auth.pack
        assert sum(hosts['counts'].values()) == 2
    client = site(operation, webui_users, webui_access)
    job = client.post('/api/boot', json={'hosts': 'c[001-003]', 'device': 'pxe'}, headers=basic('op')).get_json()['job']
    assert client.get('/api/jobs', headers=basic('gpu1')).get_json()['jobs'] == []
    assert client.get('/api/jobs/{}/log'.format(job), headers=basic('gpu1')).status_code == 403
    assert client.get('/api/hosts/c001/console', headers=basic('gpu1')).status_code == 403
