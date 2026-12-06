#!/usr/bin/env python3
"""
webui_demo.py: a local demo of the BlueBanquise WebUI, to evaluate it in a browser. Never on a
real cluster: the users and passwords below are public.

It runs the four real pack daemons of collections/management (federator, supervision, operation,
slurm) from this repository, on one address as Apache does on a management host, with demo
data written to a folder: about ten hosts in various states (maintenance, SSH error, BMC error,
drained and down nodes, events, console logs). No worker or probe daemon runs: jobs asked from the
pages stay "running". The demo keeps the times its data was read current, as workers do, so pages
never show it as old data; --frozen writes the data once and never updates it.

Run from the root of the repository, with the packages of tests/requirements.txt:
  python3 resources/workflow/webui_demo.py [--port 8180] [--bind 127.0.0.1] [--data <folder>] [--frozen]
                                            [--peer <WebUI URL of another demo>] [--bluebanquise-version X.Y.Z]
                                            [--sockets <folder>] [--auth local|oidc]
then open http://127.0.0.1:8180/ and log in with one of:
  admin   / admin-pw    (admin)
  op      / op-pw       (operator: every page and action)
  view    / view-pw     (viewer: cluster overview and API explorer only)
  gpu     / gpu-pw      (group gpu-team: drain and resume the GPU nodes only)
  vendor  / vendor-pw   (group hw-vendor: power, boot and consoles of c[001-004], for 30 days)
  auditor / auditor-pw  (group auditors: cluster overview and the Access page)
Two demos started with --peer pointing at each other show each other as an other cluster (see
"Several clusters" in the federator README). --sockets serves each pack on <folder>/<pack>.sock instead,
as on a cluster, for an Apache in front (the OIDC lab, resources/workflow/oidc_lab/), and --auth oidc
makes the packs trust the identity Apache sends. Stop it with Ctrl+C. Without --data, the data goes to a temporary folder, removed at exit; with
--data, the folder is kept, and its data is created again at each start.
"""

import argparse
import hashlib
import importlib.machinery
import importlib.util
import os
import shutil
import signal
import sys
import tempfile
import threading
import time
import urllib.parse

# Never leave bytecode in the roles
sys.dont_write_bytecode = True

import yaml  # noqa: E402
from waitress import serve  # noqa: E402
from werkzeug.middleware.dispatcher import DispatcherMiddleware  # noqa: E402
from werkzeug.security import generate_password_hash  # noqa: E402
from werkzeug.utils import redirect  # noqa: E402

ROLES = 'collections/management/roles'

# (role, daemon, URL prefix under /webui/)
PACKS = [
    ('bluebanquise_federator', 'bluebanquise-federator', 'cluster'),
    ('bluebanquise_supervision', 'bluebanquise-supervision-api', 'supervision'),
    ('bluebanquise_slurm', 'bluebanquise-slurm-api', 'slurm'),
    ('bluebanquise_operation', 'bluebanquise-operation-api', 'operation'),
]
# In the recommended order: the overview, then supervision, operation and Slurm
MENU = [{'name': 'cluster', 'label': 'Cluster overview'}, {'name': 'supervision', 'label': 'Supervision'},
        {'name': 'operation', 'label': 'Operation'}, {'name': 'slurm', 'label': 'Slurm'}]
# (name, built-in role or None, groups): the password of each is <name>-pw
USERS = [('admin', 'admin', []), ('op', 'operator', []), ('view', 'viewer', []),
         ('gpu', None, ['gpu-team']), ('vendor', None, ['hw-vendor']), ('auditor', None, ['auditors'])]

# Custom roles and bindings (bluebanquise_webui_roles, bluebanquise_webui_bindings, as rendered in
# access.yml). hpc-ops has no demo user here: its members come from an identity provider (the OIDC
# lab). The vendor binding ends in 30 days, the old contractor one is over.
ACCESS_ROLES = {
    'slurm-operator': ['cluster.read', 'hosts.read', 'slurm.drain'],
    'hardware': ['cluster.read', 'hosts.read', 'operation.console', 'operation.power', 'operation.boot'],
    'auditor': ['cluster.read', 'access.read'],
}

COMPUTE = ['c{:03d}'.format(number) for number in range(1, 9)]
GPU = ['gpu01', 'gpu02']
ALL = COMPUTE + GPU + ['login1', 'mgt1']
GROUP = dict([(host, 'fn_compute') for host in COMPUTE] + [(host, 'fn_gpu') for host in GPU]
             + [('login1', 'fn_login'), ('mgt1', 'fn_management')])


# ─── loading the packs ──────────────────────────────────────────────────────────

def load_pack(role, daemon):
    """A pack daemon loaded as a module, with the lib folder of its role. Every role has its own
    "common" module: the shared module names are forgotten around each load."""
    lib = os.path.join(ROLES, role, 'files', 'lib')
    for name in ('common', 'webui_auth', 'drift'):
        sys.modules.pop(name, None)
    sys.path.insert(0, os.path.abspath(lib))
    try:
        name = 'demo_' + daemon.replace('-', '_')
        loader = importlib.machinery.SourceFileLoader(name, os.path.join(ROLES, role, 'files', daemon))
        module = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
        loader.exec_module(module)
    finally:
        sys.path.remove(os.path.abspath(lib))
        for name in ('common', 'webui_auth', 'drift'):
            sys.modules.pop(name, None)
    return module


# ─── demo data ──────────────────────────────────────────────────────────────────

class Data:
    def __init__(self, folder):
        self.folder = folder
        self.now = int(time.time())

    def path(self, *parts):
        full = os.path.join(self.folder, *parts)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        return full

    def folder_path(self, *parts):
        full = os.path.join(self.folder, *parts)
        os.makedirs(full, exist_ok=True)
        return full

    def write(self, name, data):
        with open(self.path(name), 'w') as f:
            yaml.safe_dump(data, f, sort_keys=False)

    def stamp(self, seconds_ago):
        """Local time with UTC offset, as supervision writes it."""
        moment = time.localtime(self.now - seconds_ago)
        offset = time.strftime('%z', moment)
        return time.strftime('%Y-%m-%dT%H:%M:%S', moment) + offset[:3] + ':' + offset[3:]


def user_entry(name, role, groups):
    entry = {'password_hash': generate_password_hash(name + '-pw')}
    if role is not None:
        entry['role'] = role
    if groups:
        entry['groups'] = groups
    return entry


# A local API token of the demo (public: demo only), in group auditors: reads the summaries and the
# Access page. curl -H "Authorization: Bearer <DEMO_TOKEN>" http://127.0.0.1:8180/webui/cluster/api/me
DEMO_TOKEN = 'bbt_demo-reader_' + 'D' * 43


def write_users(data):
    data.write('webui/users.yml', {
        'login': {'max_failures': 10, 'failure_window': 300},
        'users': {name: user_entry(name, role, groups) for name, role, groups in USERS},
        'tokens': {'demo-reader': {'token_hash': 'sha256:' + hashlib.sha256(DEMO_TOKEN.encode()).hexdigest(),
                                   'groups': ['auditors']}},
    })
    data.folder_path('webui', 'users.d')
    in_30_days = time.strftime('%Y-%m-%d', time.gmtime(time.time() + 30 * 86400))
    data.write('webui/access.yml', {
        'roles': ACCESS_ROLES,
        'bindings': [
            {'group': 'hpc-ops', 'role': 'operator', 'scope': 'all', 'until': None},
            {'group': 'gpu-team', 'role': 'slurm-operator', 'scope': {'groups': ['fn_gpu'], 'nodesets': []}, 'until': None},
            {'group': 'hw-vendor', 'role': 'hardware', 'scope': {'groups': [], 'nodesets': ['c[001-004]']}, 'until': in_30_days},
            {'group': 'auditors', 'role': 'auditor', 'scope': 'all', 'until': None},
            {'group': 'old-contractor', 'role': 'operator', 'scope': 'all', 'until': '2026-01-31'},
            {'client': 'nightly-drain', 'role': 'slurm-operator', 'scope': {'groups': ['fn_gpu'], 'nodesets': []}, 'until': None},
        ],
        'inventory_groups': {'fn_gpu': GPU},
    })


def federator_hosts():
    hosts = {}
    for index, host in enumerate(ALL, 1):
        hosts[host] = {
            'group': GROUP[host], 'groups': sorted([GROUP[host], 'os_el9', 'equipment_typeC']),
            'network_interfaces': [{'interface': 'eno1', 'ip4': '10.10.3.{}'.format(index), 'network': 'net-admin'},
                                   {'interface': 'ib0', 'ip4': '10.20.3.{}'.format(index), 'network': 'net-ib'}],
        }
    return hosts, {}


def operation_data(data):
    hosts = {host: {'group': GROUP[host], 'bmc': host + '-bmc', 'protocol': 'Redfish' if host in GPU else 'IPMI'}
             for host in ALL if host != 'mgt1'}
    power = {host: {'ok': True, 'detail': 'on', 'as_of': data.now - 40} for host in hosts if host != 'login1'}
    power['c005'] = {'ok': True, 'detail': 'off', 'as_of': data.now - 40}
    power['gpu02'] = {'ok': False, 'detail': 'could not get node power status (timeout)', 'as_of': data.now - 40}
    data.write('operation/power.yml', power)
    with open(data.path('operation', 'consoles', 'c001.log'), 'w') as f:
        f.write('Rocky Linux 9.4 (Blue Onyx)\nKernel 5.14.0-427.el9.x86_64 on an x86_64\n\nc001 login: \n'
                '[  OK  ] Started slurmd.service - Slurm node daemon.\n')
    with open(data.path('operation', 'consoles', 'gpu01.log'), 'w') as f:
        f.write('NVRM: loading NVIDIA UNIX x86_64 Kernel Module\ngpu01 login: \n')
    job = '3f0b6c9e-8f53-4c1b-9d0e-2a7d2c6b1e11'
    data.write('operation/jobs/{}.yml'.format(job), {
        'job': job, 'action': 'power', 'parameter': 'reset', 'hosts': 'c[003-004]', 'by': 'op',
        'state': 'success', 'message': 'Done on 2 hosts', 'started': data.now - 3600, 'ended': data.now - 3590,
        'command': 'bluebanquise-power c[003-004] reset --json',
        'results': {'c003': {'ok': True, 'detail': 'reset'}, 'c004': {'ok': True, 'detail': 'reset'}}})
    return hosts, {
        'jobs_path': data.folder_path('operation', 'jobs'), 'requests_path': data.folder_path('operation', 'requests'),
        'power_file': data.path('operation', 'power.yml'), 'console_path': data.folder_path('operation', 'consoles'),
        'status_interval': 60,
    }


def slurm_data(data):
    states = {'c001': 'mixed', 'c002': 'allocated', 'c003': 'idle', 'c004': 'drained', 'c005': 'down*',
              'c006': 'draining', 'c007': 'idle*', 'c008': 'allocated', 'gpu01': 'mixed', 'gpu02': 'idle'}
    reasons = {'c004': ('[op] DIMM replacement', '2026-12-05T09:12:00'), 'c005': ('Not responding', '2026-12-05T08:40:00'),
               'c006': ('[admin] kernel update', '2026-12-05T10:02:00'), 'c007': ('Not responding', '2026-12-05T10:20:00')}
    nodes = {}
    for host, state in states.items():
        reason, when = reasons.get(host, ('', ''))
        nodes[host] = {'state': state, 'reason': reason, 'reason_time': when,
                       'partitions': ['all', 'gpu'] if host in GPU else ['all']}
    data.write('slurm/state.yml', {'as_of': data.now - 20, 'error': None, 'nodes': nodes,
                                   'cpus': {'allocated': 240, 'idle': 104, 'other': 128, 'total': 472},
                                   'jobs': {'running': 17, 'pending': 5}})
    return {host: {'group': GROUP[host]} for host in states}, {
        'state_file': data.path('slurm', 'state.yml'), 'jobs_path': data.folder_path('slurm', 'jobs'),
        'requests_path': data.folder_path('slurm', 'requests'), 'refresh_interval': 30,
    }


def probe_results(data, host, failed=(), ssh=True, ssh_error=None):
    probes = {}
    for name in ('check_bmc', 'ssh_check_fs_usage', 'ssh_check_services', 'ssh_check_dmesg_errors'):
        bad = name in failed
        probes[name] = {'args': None, 'exit_code': 2 if bad else 0, 'error': bad, 'duration': 1.4,
                        'stdout': ('CRITICAL: ' if bad else 'OK: ') + name.replace('_', ' '), 'stderr': ''}
    return {'host': host, 'started': data.stamp(300), 'finished': data.stamp(290), 'request_id': None,
            'ssh': ssh, 'ssh_error': ssh_error, 'failed': list(failed), 'probes': probes}


def supervision_data(data):
    for host in ALL:
        if host == 'login1':
            continue  # never probed
        if host == 'c007':
            results = probe_results(data, host, ssh=False,
                                    failed=('ssh', 'ssh_check_fs_usage', 'ssh_check_services', 'ssh_check_dmesg_errors'),
                                    ssh_error='Host key verification failed. (host key changed: if the host was '
                                              'reinstalled, run "bluebanquise-supervision forget-host-key c007")')
            for name in ('ssh_check_fs_usage', 'ssh_check_services', 'ssh_check_dmesg_errors'):
                results['probes'][name].update(exit_code=None, stdout='', stderr='Skipped: SSH connection to the host failed')
        elif host == 'gpu02':
            results = probe_results(data, host, failed=('check_bmc',))
            results['probes']['check_bmc']['stdout'] = ('CRITICAL: 1 issue(s) found on BMC gpu02-bmc\n'
                                                        '  - Could not read Systems collection: timeout')
        else:
            results = probe_results(data, host)
        data.write('supervision/hosts/{}/probes.yml'.format(host), results)
    data.write('supervision/hosts/c007/events.yml', [
        {'number': 1, 'kind': 'Error', 'time': data.stamp(290),
         'message': 'Failed: ssh, ssh_check_fs_usage, ssh_check_services, ssh_check_dmesg_errors'}])
    data.write('supervision/hosts/gpu02/events.yml', [
        {'number': 1, 'kind': 'Error', 'time': data.stamp(7200), 'message': 'Failed: check_bmc'},
        {'number': 2, 'kind': 'Action', 'time': data.stamp(7190), 'message': 'on_fail exited with code 0: gpu02 drained'},
        {'number': 3, 'kind': 'Note', 'time': data.stamp(3600), 'by': 'op', 'message': 'BMC firmware update planned'}])
    data.write('supervision/hosts/c004/maintenance.yml',
               {'active': True, 'since': data.stamp(5400), 'by': 'op', 'reason': 'DIMM replacement'})
    data.write('supervision/hosts/c004/events.yml', [
        {'number': 1, 'kind': 'MaintenanceStart', 'time': data.stamp(5400), 'by': 'op', 'message': 'DIMM replacement'}])
    return {host: {'group': GROUP[host]} for host in ALL}, {
        'hosts_data_path': data.folder_path('supervision', 'hosts'), 'jobs_path': data.folder_path('supervision', 'jobs'),
        'requests_path': data.folder_path('supervision', 'requests'), 'loop_interval': 1800,
    }


# ─── keeping the data current ──────────────────────────────────────────────────
# Pages show data older than three refresh periods as old data (Slurm: 90 s, operation: 180 s,
# supervision: 90 min). The demo has no worker: it updates the read times itself. Only these
# timestamps change, in files no demo daemon writes (the daemons write requests, jobs, events,
# maintenance): states and what users do through the pages are never touched.

REFRESH_SECONDS = 10
PROBES_REFRESH_SECONDS = 300


def write_atomic(path, data):
    """Temporary file in the same folder, then os.replace(): a page never reads half a file."""
    tmp_path = os.path.join(os.path.dirname(path), '.{}.demo.tmp'.format(os.path.basename(path)))
    with open(tmp_path, 'w') as f:
        yaml.safe_dump(data, f, sort_keys=False)
    os.replace(tmp_path, path)


def read_yaml(path):
    with open(path, 'r') as f:
        return yaml.safe_load(f)


def refresh_data(folder, now, probes=True):
    """Set the read times of the demo data to now: Slurm state, power states, and (with probes)
    the supervision probe passes."""
    data = Data(folder)
    data.now = int(now)
    state_file = os.path.join(folder, 'slurm', 'state.yml')
    if os.path.exists(state_file):
        state = read_yaml(state_file)
        state['as_of'] = data.now
        write_atomic(state_file, state)
    power_file = os.path.join(folder, 'operation', 'power.yml')
    if os.path.exists(power_file):
        power = read_yaml(power_file)
        for host in power:
            power[host]['as_of'] = data.now
        write_atomic(power_file, power)
    if probes:
        hosts_folder = os.path.join(folder, 'supervision', 'hosts')
        for host in sorted(os.listdir(hosts_folder)) if os.path.isdir(hosts_folder) else []:
            probes_file = os.path.join(hosts_folder, host, 'probes.yml')
            if os.path.exists(probes_file):
                results = read_yaml(probes_file)
                results['started'] = data.stamp(20)
                results['finished'] = data.stamp(10)
                write_atomic(probes_file, results)


def keep_current(folder):
    """Thread: refresh the read times every REFRESH_SECONDS, the probe passes every
    PROBES_REFRESH_SECONDS."""
    last_probes = 0
    while True:
        time.sleep(REFRESH_SECONDS)
        now = time.time()
        probes = now - last_probes >= PROBES_REFRESH_SECONDS
        try:
            refresh_data(folder, now, probes)
        except (OSError, yaml.YAMLError) as error:
            print('Warning: demo data not refreshed: {}'.format(error))
            continue
        if probes:
            last_probes = now


# ─── versions shown in About ────────────────────────────────────────────────────
# As a deployment writes them in the pack settings: the collection version (galaxy.yml), the range
# of the role defaults, and a BlueBanquise core version (a demo value: no controller here).

def read_galaxy_version():
    with open(os.path.join(ROLES, '..', 'galaxy.yml')) as f:
        return str(yaml.safe_load(f)['version'])


def read_compatible_range():
    with open(os.path.join(ROLES, 'bluebanquise_federator', 'defaults', 'main.yml')) as f:
        return yaml.safe_load(f)['bluebanquise_federator_compatible_bluebanquise']


COLLECTION_VERSION = read_galaxy_version()
COMPATIBLE_BLUEBANQUISE = read_compatible_range()
DEMO_BLUEBANQUISE_VERSION = '3.4.1'


# ─── the demo application ───────────────────────────────────────────────────────

def peer_settings(peer):
    """Settings of every pack of a demo with a peer (--peer <WebUI base URL of another demo>): the
    peer is an other cluster (overview cards, cluster list of the top bar), and its origin may read
    the summaries."""
    if not peer:
        return {}
    url = peer if peer.endswith('/') else peer + '/'
    parts = urllib.parse.urlsplit(url)
    origin = '{}://{}'.format(parts.scheme, parts.netloc)
    return {'clusters': [{'name': 'peer', 'label': 'Peer cluster ({})'.format(parts.netloc), 'url': url}], 'allowed_origins': [origin]}


def build_app(folder, peer=None, bluebanquise_version=None, cluster_label=None, auth='local'):
    """Write the demo data in folder, and return one WSGI application serving every pack under
    /webui/<pack>/ (/ and /webui/ open the cluster overview, and /webui/logged-out is the
    logged-out page, as the federator Apache snippet does). peer: the WebUI base URL of another
    demo, shown as an other cluster and allowed to read the summaries; bluebanquise_version: the
    BlueBanquise core version this demo reports; cluster_label: this demo's name in the cluster
    list; auth: the authentication mode of the packs (local or oidc)."""
    apps = build_packs(folder, peer, bluebanquise_version, cluster_label, auth)
    logged_out = os.path.abspath(os.path.join(ROLES, 'bluebanquise_federator', 'files', 'public', 'logged-out.html'))

    def root(environ, start_response):
        if environ.get('PATH_INFO', '/') in ('/', '/webui', '/webui/'):
            return redirect('/webui/cluster/')(environ, start_response)
        # As the federator Apache snippet: the logged-out page, static, without login
        if environ.get('PATH_INFO') == '/webui/logged-out':
            with open(logged_out, 'rb') as f:
                page = f.read()
            start_response('200 OK', [('Content-Type', 'text/html; charset=utf-8')])
            return [page]
        start_response('404 Not Found', [('Content-Type', 'text/plain')])
        return [b'Not found: the WebUI is under /webui/\n']

    return DispatcherMiddleware(root, apps)


def build_packs(folder, peer=None, bluebanquise_version=None, cluster_label=None, auth='local'):
    """Write the demo data in folder, and return the pack applications: {'/webui/<pack>': app}."""
    every_pack_extra = peer_settings(peer)
    if cluster_label:
        every_pack_extra['cluster_label'] = cluster_label
    data = Data(folder)
    write_users(data)
    pack_data = {
        'bluebanquise_federator': federator_hosts(),
        'bluebanquise_operation': operation_data(data),
        'bluebanquise_slurm': slurm_data(data),
        'bluebanquise_supervision': supervision_data(data),
    }
    apps = {}
    for role, daemon, prefix in PACKS:
        module = load_pack(role, daemon)
        module.webui_auth.USERS_FILE = data.path('webui', 'users.yml')
        module.webui_auth.USERS_FOLDER = data.folder_path('webui', 'users.d')
        module.webui_auth.ACCESS_FILE = data.path('webui', 'access.yml')
        module.webui_auth.pack = prefix
        module.webui_auth.auth_mode = auth
        hosts, settings = pack_data[role]
        files = os.path.abspath(os.path.join(ROLES, role, 'files'))
        module.settings = dict({'version': 'demo', 'webui_packs': MENU, 'webui_path': os.path.join(files, 'webui'),
                                'openapi_file': os.path.join(files, 'openapi.yaml'),
                                'collection_version': COLLECTION_VERSION,
                                'bluebanquise_version': bluebanquise_version or DEMO_BLUEBANQUISE_VERSION,
                                'compatible_bluebanquise': COMPATIBLE_BLUEBANQUISE}, **settings)
        module.settings.update(every_pack_extra)
        module.webui_auth.allowed_origins = module.webui_auth.read_origins(module.settings.get('allowed_origins'))
        module.hosts = hosts
        module.app.template_folder = os.path.join(files, 'webui', 'templates')
        apps['/webui/' + prefix] = module.app
    return apps


def serve_sockets(apps, sockets):
    """Serve each pack on <sockets>/<pack>.sock (mode 0660), as on a cluster: Apache in front
    proxies /webui/<pack>/ to it and the pack removes the prefix. Returns when one server stops."""
    threads = []
    for prefix, app in apps.items():
        path = os.path.join(sockets, prefix.rsplit('/', 1)[1] + '.sock')
        thread = threading.Thread(target=serve, args=(app,), daemon=True,
                                  kwargs={'unix_socket': path, 'unix_socket_perms': '660', 'url_prefix': prefix, 'threads': 4})
        thread.start()
        threads.append(thread)
    while all(thread.is_alive() for thread in threads):
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description='Local demo of the BlueBanquise WebUI packs, with demo data')
    parser.add_argument('--port', type=int, default=8180, help='Port (default 8180)')
    parser.add_argument('--bind', default='127.0.0.1', help='Address to listen on (default 127.0.0.1)')
    parser.add_argument('--data', default=None, help='Folder for the demo data (default: a temporary folder, removed at exit)')
    parser.add_argument('--frozen', action='store_true',
                        help='Write the demo data once and never update its read times (pages then show old data)')
    parser.add_argument('--peer', default=None,
                        help='WebUI base URL of another demo (http://localhost:8181/webui/): shown as an other cluster, '
                             'allowed to read the summaries (run the other demo with --peer pointing here)')
    parser.add_argument('--bluebanquise-version', default=None,
                        help='BlueBanquise core version this demo reports (default {})'.format(DEMO_BLUEBANQUISE_VERSION))
    parser.add_argument('--sockets', default=None,
                        help='Serve each pack on <folder>/<pack>.sock for an Apache in front, instead of --port')
    parser.add_argument('--auth', default='local', choices=['local', 'oidc'],
                        help='Authentication mode of the packs (oidc: the identity Apache sends, needs --sockets)')
    args = parser.parse_args()
    if args.auth == 'oidc' and not args.sockets:
        parser.error('--auth oidc needs --sockets: only an Apache in front can send the identity')

    if not os.path.isdir(ROLES):
        print('Error: run this script from the root of the repository (no {} folder here)'.format(ROLES))
        sys.exit(1)
    if args.bind not in ('127.0.0.1', 'localhost', '::1'):
        print('Warning: listening on {}: the demo users and passwords are public, keep it off shared networks'.format(args.bind))
    # kill (SIGTERM) stops the demo as Ctrl+C does: the temporary data is removed
    signal.signal(signal.SIGTERM, lambda signum, frame: sys.exit(0))
    folder = args.data or tempfile.mkdtemp(prefix='bluebanquise-webui-demo-')
    if args.data:
        os.makedirs(folder, exist_ok=True)
    try:
        cluster_label = 'Demo cluster ({}:{})'.format('localhost' if args.bind == '127.0.0.1' else args.bind, args.port) if args.peer else None
        if args.sockets:
            apps = build_packs(folder, peer=args.peer, bluebanquise_version=args.bluebanquise_version,
                               cluster_label=cluster_label, auth=args.auth)
            if not args.frozen:
                threading.Thread(target=keep_current, args=(folder,), daemon=True).start()
            print('BlueBanquise WebUI demo: packs on {}/<pack>.sock, authentication {}'.format(args.sockets, args.auth))
            print('Data: {}'.format(folder))
            print('API token (local mode, demo only): ' + DEMO_TOKEN)
            sys.stdout.flush()
            serve_sockets(apps, args.sockets)
            return
        app = build_app(folder, peer=args.peer, bluebanquise_version=args.bluebanquise_version, cluster_label=cluster_label)
        if not args.frozen:
            threading.Thread(target=keep_current, args=(folder,), daemon=True).start()
        print('BlueBanquise WebUI demo: http://{}:{}/'.format('127.0.0.1' if args.bind == '127.0.0.1' else args.bind, args.port))
        print('Users: ' + ', '.join('{} / {}-pw ({})'.format(name, name, role or 'groups ' + ', '.join(groups))
                                    for name, role, groups in USERS))
        print('API token: ' + DEMO_TOKEN)
        print('Data: {}{}{}'.format(folder, '' if args.data else ' (removed at exit)',
                                    ', frozen' if args.frozen else ', read times kept current'))
        print('Stop with Ctrl+C')
        sys.stdout.flush()
        serve(app, host=args.bind, port=args.port, threads=8)
    except KeyboardInterrupt:
        pass
    finally:
        if not args.data:
            shutil.rmtree(folder, ignore_errors=True)


if __name__ == '__main__':
    main()
