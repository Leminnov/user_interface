#!/usr/lib/bluebanquise/venv/bin/python3
# DUPLICATED FILE: any change made to this file must be made identically in every copy below.
# Copies:
#   collections/management/roles/bluebanquise_federator/files/lib/webui_auth.py
#   collections/management/roles/bluebanquise_operation/files/lib/webui_auth.py
#   collections/management/roles/bluebanquise_slurm/files/lib/webui_auth.py
#   collections/management/roles/bluebanquise_supervision/files/lib/webui_auth.py
"""
webui_auth.py: users, permissions and audit lines, shared by every BlueBanquise WebUI pack.

Users
  Read from /etc/bluebanquise/webui/users.yml (inventory variable bluebanquise_webui_users,
  templated by every pack role), then from /etc/bluebanquise/webui/users.d/*.yml (service
  accounts, each file dropped by the role owning the account). Same format in both files:

    users:
      "jdoe": {"password_hash": "scrypt:32768:8:1$...", "role": "operator"}
      "gpu1": {"password_hash": "scrypt:32768:8:1$...", "groups": ["gpu-team"]}

  A user needs a built-in role (viewer, operator, admin: that role on every host), or groups, or
  both. The files are checked at every request, and read again as soon as one of them changes:
  users.yml is shared by every pack, and the role of one pack can change it without restarting
  the daemons of the other packs. The user name "logout" is reserved (see Logout below).

API tokens (local mode, users.yml, bluebanquise_webui_api_tokens): scripts send
  Authorization: Bearer bbt_<name>_<secret> to /api/ routes only. Only the sha256 of each token is
  stored, with its groups and an optional last day (UTC):

    tokens:
      "backup": {"token_hash": "sha256:<hex>", "groups": ["readers"], "until": "2027-06-30"}

  The user is then token:<name>, its client <name>. A wrong, unknown or expired token gets 401
  (WWW-Authenticate: Bearer) and counts as a failed login of the address. A new token and its hash:
  /usr/lib/bluebanquise/venv/bin/python3 webui_auth.py token <name>

Access (/etc/bluebanquise/webui/access.yml, bluebanquise_webui_roles and
bluebanquise_webui_bindings, templated by every pack role, read again when it changes):

    roles:                                  # custom roles: permissions (PERMISSIONS below)
      slurm-operator: ["cluster.read", "hosts.read", "slurm.drain"]
    bindings:                               # a group gets a role on a scope, until a day (UTC)
      - {"group": "hpc-ops", "role": "operator", "scope": "all", "until": null}
      - {"group": "gpu-team", "role": "slurm-operator",
         "scope": {"groups": ["mg_gpu"], "nodesets": ["gpu[01-04]"]}, "until": "2027-01-31"}
      - {"client": "nightly-drain", "role": "slurm-operator", "scope": "all", "until": null}
    inventory_groups:                       # hosts of the inventory groups the scopes name
      mg_gpu: ["c001", "c002"]

  A user's permissions are those of the bindings of their groups (and of their built-in role),
  each on the union of the scopes giving it; cluster.read and access.read are about the whole
  cluster, whatever the scope. A binding names a group, or a client: an identity provider client
  or a local token, matched only for requests made with a token, never for a person. An invalid role or binding is ignored, with an error
  in the journal: it never gives anything.

Failed logins (users.yml only, bluebanquise_webui_login_* variables):

    login:
      max_failures: 10      # failed logins of one client address...
      failure_window: 300   # ...within these seconds: the address then gets 429 for a while

  Counted per daemon, in memory, per client address: the last X-Forwarded-For entry when the
  request comes from Apache (127.0.0.1), as only this entry is written by Apache. A throttled
  address gets 429 and Retry-After without any password check. A user name is never locked:
  anyone could then lock out admin.

Logout
  A browser keeps Basic credentials until it is closed. The Log out button of the pages sends a
  request with the reserved user "logout" (any password) and the X-BlueBanquise-Logout header: it
  gets 200, so the browser keeps these credentials instead of the real ones. It gets no data and
  no user. The next page sends them: any other request with the user "logout" gets 401 and the
  login window. Neither counts as a failed login.

Authentication modes (bluebanquise_webui_auth, the auth setting of the pack, given to start()):
  local  HTTP Basic, the users above (as described here).
  oidc   Apache logs users in with the site's identity provider (mod_auth_openidc) and sends the
         identity in headers it sets itself, any copy from the client removed:
           X-BlueBanquise-Auth: oidc     the normal address: X-BlueBanquise-User (name) and
                                         X-BlueBanquise-Groups (groups, comma separated) are used,
                                         no password is read
           X-BlueBanquise-Auth: local    the emergency listener (127.0.0.1 only, reached through
                                         SSH): HTTP Basic with the local users, as in local mode,
                                         each user's use logged as a warning
           X-BlueBanquise-Auth: token    an identity provider access token checked by Apache
                                         (/api/ routes only): X-BlueBanquise-User (often none for
                                         a machine), X-BlueBanquise-Client (the client id) and
                                         X-BlueBanquise-Groups
         Anything else gets 401. The packs listen on a Unix socket only Apache can open: nobody
         else can send these headers.

Cross-origin reads (several clusters on one overview, bluebanquise_webui_allowed_origins)
  Packs answer to their own address only, except for the origins (scheme://host[:port]) the
  administrator lists: these may read the routes of CROSS_ORIGIN_ROUTES (read-only summaries),
  with the user's own login and level here. Only GET; never a write (a JSON write needs a
  preflight, never granted). Such a read without login gets 401 without the login challenge, so
  the browser opens no login window on the other cluster's page, unless the read asks for one
  with ?login=1 (the Connect button of the cluster's card). Browsers send a login they keep for
  this address only after a challenge.

Built-in roles: viewer (cluster.read), operator (every permission but access.read), admin (every
permission).

In a pack:

  import webui_auth

  # Who can do what: the permission of each route, by the name of its function, or 'login' for a
  # route any logged in user may use. A route missing here is refused to everyone.
  ROUTE_PERMISSIONS = {
      'get_hosts': 'hosts.read',
      ...
  }

  @app.before_request
  def check_user():
      return webui_auth.check_request(ROUTE_PERMISSIONS)

  # A route with a <hostname> argument is checked against the scope of its permission before it
  # runs. A route acting on a nodeset checks it before acting: None, or the 403 answer to return.
  refused = webui_auth.check_hosts(nodes)

  # Lists: webui_auth.in_scope(hostname), webui_auth.covers(nodeset text)

  @app.after_request
  def cross_origin(response):
      return webui_auth.cross_origin(response)

  # In a write route, once the action is done ('ok') or refused by the pack ('failed'):
  webui_auth.audit('maintenance.start', hostname, 'ok', message)

  # In main(), before serving (allowed_origins: bluebanquise_webui_allowed_origins, auth: the mode):
  webui_auth.start('supervision', settings.get('allowed_origins'), settings.get('auth', 'local'))

  # The logged in user, in any route: g.user['name'], g.user['groups']; pages get
  # webui_auth.role_names(), webui_auth.page_permissions(host) and webui_auth.request_mode()

Print the hash of a password, for bluebanquise_webui_users, or a new API token and its hash:
  /usr/lib/bluebanquise/venv/bin/python3 webui_auth.py
  /usr/lib/bluebanquise/venv/bin/python3 webui_auth.py token <name>
"""

import collections
import getpass
import glob
import json
import logging
import math
import os
import re
import sys
import threading
import time

import base64
import datetime
import hashlib
import hmac
import secrets

import yaml
from ClusterShell.NodeSet import NodeSet, NodeSetException
from flask import Response, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

USERS_FILE = '/etc/bluebanquise/webui/users.yml'
USERS_FOLDER = '/etc/bluebanquise/webui/users.d'
ACCESS_FILE = '/etc/bluebanquise/webui/access.yml'

# Name shown by the browser in its login window. The same in every pack: after one login, the
# browser sends the same user and password to every pack (same address, same realm).
REALM = 'BlueBanquise'

# Built-in roles, also the role a user entry may have
LEVELS = ['viewer', 'operator', 'admin']

# Every permission a route can need (specs webui-authorization)
PERMISSIONS = (
    'cluster.read',             # cluster overview, summaries, API descriptions
    'hosts.read',               # pack pages, hosts, jobs, events
    'supervision.annotate',     # notes, acknowledgements
    'supervision.maintenance',  # maintenance start and stop, probes
    'slurm.drain',              # drain and resume
    'operation.console',        # console logs
    'operation.power',          # power on, off, reset
    'operation.boot',           # next boot, reinstall
    'access.read',              # the Access page
)

# Route marker: any logged in user (static files, My access)
LOGIN_ONLY = 'login'

# Permissions about the whole cluster, not about hosts: a binding giving them gives them on the whole
# cluster, whatever its hosts (the summaries carry every host's state, for the overview map)
CLUSTER_PERMISSIONS = ('cluster.read', 'access.read')

BUILTIN_ROLES = {
    'viewer': frozenset(['cluster.read']),
    'operator': frozenset(p for p in PERMISSIONS if p != 'access.read'),
    'admin': frozenset(PERMISSIONS),
}

# Format of an end date of a binding
DATE_FORMAT = re.compile(r'^[0-9]{4}-[0-9]{2}-[0-9]{2}$')

WRITE_METHODS = ('POST', 'PUT', 'PATCH', 'DELETE')

# An audit line longer than this is cut: journald splits longer lines (48K bytes by default), and
# the second part would be a line of its own. Values are ASCII (JSON escapes the others).
MAX_AUDIT_LINE = 8000

# Checked when the user name is unknown, so that the answer takes as long as for a known user
# (about 80 ms): the response time does not tell which user names exist.
UNKNOWN_USER_HASH = generate_password_hash('unknown user')

# Name of the pack using this module, for audit lines. Set by start().
pack = None

# Authentication mode of the packs, set by start(): local or oidc (see Authentication modes)
AUTH_MODES = ('local', 'oidc')
auth_mode = 'local'

# Headers set by Apache in oidc mode (never trusted in local mode)
AUTH_HEADER = 'X-BlueBanquise-Auth'
USER_HEADER = 'X-BlueBanquise-User'
GROUPS_HEADER = 'X-BlueBanquise-Groups'
CLIENT_HEADER = 'X-BlueBanquise-Client'

# Local API tokens: bbt_<name>_<secret>, secret 32 random bytes in base64url; stored as sha256
TOKEN_PREFIX = 'bbt_'
TOKEN_NAME = re.compile(r'^[A-Za-z0-9.-]{1,64}$')
TOKEN_FORMAT = re.compile(r'^bbt_([A-Za-z0-9.-]{1,64})_([A-Za-z0-9_-]{43})$')
TOKEN_HASH_FORMAT = re.compile(r'^sha256:[0-9a-f]{64}$')
# A client of a binding: an identity provider client id (Entra ids are GUIDs) or a token name
CLIENT_FORMAT = re.compile(r'^[^\s,]{1,256}$')

# Emergency logins (oidc mode, emergency listener): one warning per user every this many seconds
EMERGENCY_WARNING_INTERVAL = 600
emergency_warnings = {}
emergency_lock = threading.Lock()

# Last users, login settings and access read, and the state of the files they were read from:
# (files state, users, login settings, access)
users_cache = (None, {}, None, None)

# Reserved user name of the Log out button
LOGOUT_USER = 'logout'

# Failed logins: default settings, when users.yml has none (or wrong ones)
LOGIN_DEFAULTS = {'max_failures': 10, 'failure_window': 300}

# Client addresses followed at most: the oldest one is forgotten first, so many addresses can
# not make the daemon use more and more memory
MAX_TRACKED_ADDRESSES = 10000

# Cross-origin reads: the only routes (function names) another listed origin may read, and the
# origins listed (set by start(), from bluebanquise_webui_allowed_origins)
CROSS_ORIGIN_ROUTES = ('get_summary', 'get_packs')
ORIGIN_FORMAT = re.compile(r'^https?://[a-z0-9.-]+(:[0-9]+)?$')
allowed_origins = frozenset()

# Failed logins: {address: deque of (time, user name)}, oldest address first. Guarded by
# failures_lock: waitress serves requests from several threads.
failures = collections.OrderedDict()
failures_lock = threading.Lock()


def start(pack_name, origins=None, auth='local'):
    """Called once by the pack, in main(), before serving. origins: the addresses allowed to read
    the cross-origin routes (bluebanquise_webui_allowed_origins); auth: the authentication mode
    (bluebanquise_webui_auth). An unknown mode is an error: local is used, which asks for a
    password Apache never sends in oidc mode, so nothing is opened by mistake."""
    global pack, allowed_origins, auth_mode
    pack = pack_name
    if auth not in AUTH_MODES:
        logging.error('Authentication mode %r is not one of %s: local used', auth, ', '.join(AUTH_MODES))
        auth = 'local'
    auth_mode = auth
    logging.info('Authentication mode: %s', auth_mode)
    allowed_origins = read_origins(origins)
    if allowed_origins:
        logging.info('Cross-origin reads allowed from: %s', ', '.join(sorted(allowed_origins)))
    users = load_users()
    logging.info('%d WebUI user(s) in %s and %s', len(users), USERS_FILE, USERS_FOLDER)
    if len(users) == 0:
        logging.warning('No WebUI user: nobody can log in (see bluebanquise_webui_users)')


def read_origins(origins):
    """The valid origins of a list (scheme://host[:port], no path), lowercase, without a final
    /. A wrong entry is left out, with an error in the journal: it must never widen the access."""
    valid = set()
    for origin in origins or []:
        text = str(origin).strip().lower().rstrip('/')
        if ORIGIN_FORMAT.match(text):
            valid.add(text)
        else:
            logging.error('Allowed origin %r is not scheme://host[:port]: ignored', origin)
    return frozenset(valid)


# ─── users ──────────────────────────────────────────────────────────────────────

def read_users_file(path):
    """Content of one users file, a mapping, or {} when unreadable."""
    try:
        with open(path, 'r') as f:
            data = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as error:
        logging.error('Can not read WebUI users file %s: %s', path, error)
        return {}
    if not isinstance(data, dict):
        return {}
    return data


def file_users(path, data):
    """Users of one file, {name: {'password_hash': ..., 'role': ...}}."""
    if data.get('users') is None:
        return {}
    if not isinstance(data['users'], dict):
        logging.error('WebUI users file %s: "users" must be a mapping of user names', path)
        return {}
    return data['users']


def file_login_settings(path, data):
    """Failed logins settings of users.yml: the defaults for a missing or wrong value."""
    settings = dict(LOGIN_DEFAULTS)
    login = data.get('login')
    if login is None:
        return settings
    if not isinstance(login, dict):
        logging.error('WebUI users file %s: "login" must be a mapping, defaults used', path)
        return settings
    for key in LOGIN_DEFAULTS:
        if key not in login:
            continue
        value = login[key]
        if isinstance(value, bool) or not isinstance(value, int) or value < 1:
            logging.error('WebUI users file %s: login %s must be a positive integer, %d used',
                          path, key, LOGIN_DEFAULTS[key])
            continue
        settings[key] = value
    return settings


def users_files_state(paths):
    """Modification time and size of each file: they change when a file is written."""
    state = []
    for path in paths:
        try:
            stat = os.stat(path)
            state.append((path, stat.st_mtime_ns, stat.st_size))
        except OSError:
            state.append((path, None, None))
    return state


def valid_user(path, name, user):
    """The entry of a user as used here, {'password_hash', 'role' (None when none), 'groups'
    (tuple)}, or None when it can not log in (logged)."""
    if not isinstance(user, dict) or not user.get('password_hash'):
        logging.error('WebUI users file %s: user %s needs a password_hash, ignored', path, name)
        return None
    groups = user.get('groups', [])
    if not isinstance(groups, list) or not all(isinstance(group, str) and group != '' for group in groups):
        logging.error('WebUI users file %s: user %s: groups must be a list of group names, ignored', path, name)
        return None
    role = user.get('role')
    if role is not None and role not in LEVELS:
        logging.error('WebUI users file %s: user %s: role %r is not %s, role ignored',
                      path, name, role, ', '.join(LEVELS))
        role = None
    if role is None and len(groups) == 0:
        logging.error('WebUI users file %s: user %s needs a role (%s) or groups, ignored',
                      path, name, ', '.join(LEVELS))
        return None
    return {'password_hash': user['password_hash'], 'role': role, 'groups': tuple(groups)}


def load_files():
    """Users, failed logins settings and access, read again only when a file changed, so a
    mistake in a file is logged once, not at every request. Returns (users, login settings,
    access)."""
    global users_cache
    paths = [USERS_FILE, ACCESS_FILE] + sorted(glob.glob(os.path.join(USERS_FOLDER, '*.yml')))
    state = users_files_state(paths)
    if state == users_cache[0]:
        return users_cache[1], users_cache[2], users_cache[3]

    users = {}
    login = dict(LOGIN_DEFAULTS)
    for path in paths:
        if path == ACCESS_FILE:
            continue
        data = read_users_file(path)
        # Only users.yml sets the failed logins settings: they are shared by every pack
        if path == USERS_FILE:
            login = file_login_settings(path, data)
        for name, user in file_users(path, data).items():
            if name in users:
                logging.error('WebUI users file %s: user %s already defined, ignored', path, name)
                continue
            if name == LOGOUT_USER:
                logging.error('WebUI users file %s: user name %s is reserved, ignored', path, name)
                continue
            entry = valid_user(path, name, user)
            if entry is not None:
                users[name] = entry
    access = load_access(ACCESS_FILE)
    access['tokens'] = file_tokens(USERS_FILE, read_users_file(USERS_FILE) if os.path.exists(USERS_FILE) else {})

    # One assignment: other threads see the old or the new files, never a mix
    users_cache = (state, users, login, access)
    return users, login, access


def load_users():
    """All users: users.yml first, then users.d/*.yml in alphabetical order. A user already
    defined in a previous file is ignored: a file of users.d can not replace a user of users.yml."""
    return load_files()[0]


def login_settings():
    """Failed logins settings of users.yml: {'max_failures': ..., 'failure_window': ...}."""
    return load_files()[1]


def file_tokens(path, data):
    """Local API tokens of users.yml: {name: {'token_hash', 'groups', 'until'}}; invalid entries
    are left out (logged): a token never works by mistake."""
    tokens = {}
    entries = data.get('tokens') or {}
    if not isinstance(entries, dict):
        logging.error('WebUI users file %s: "tokens" must be a mapping of token names, ignored', path)
        return tokens
    for name, entry in entries.items():
        try:
            if not isinstance(name, str) or not TOKEN_NAME.match(name):
                raise ValueError('the name must be letters, digits, . and -')
            if not isinstance(entry, dict) or not TOKEN_HASH_FORMAT.match(str(entry.get('token_hash', ''))):
                raise ValueError('token_hash must be sha256:<64 hex digits> (webui_auth.py token <name>)')
            groups = entry.get('groups', [])
            if not isinstance(groups, list) or not all(isinstance(g, str) and g != '' for g in groups):
                raise ValueError('groups must be a list of group names')
            until = binding_until(entry.get('until'))
        except ValueError as error:
            logging.error('WebUI users file %s: token %r ignored: %s', path, name, error)
            continue
        tokens[name] = {'token_hash': entry['token_hash'], 'groups': tuple(groups), 'until': until}
    return tokens


def token_hash(token):
    return 'sha256:' + hashlib.sha256(token.encode('utf-8')).hexdigest()


def load_access_now():
    """Roles and bindings of access.yml (see load_access)."""
    return load_files()[2]


# ─── access: roles, bindings, scopes ────────────────────────────────────────────

def file_roles(path, data):
    """{name: frozenset of permissions}: the built-in roles, then the valid custom roles."""
    roles = dict(BUILTIN_ROLES)
    custom = data.get('roles') or {}
    if not isinstance(custom, dict):
        logging.error('WebUI access file %s: "roles" must be a mapping of role names, ignored', path)
        return roles
    for name, permissions in custom.items():
        if name in BUILTIN_ROLES:
            logging.error('WebUI access file %s: role %s is a built-in role, ignored', path, name)
            continue
        if not isinstance(permissions, list) or len(permissions) == 0:
            logging.error('WebUI access file %s: role %s needs a list of permissions, ignored', path, name)
            continue
        unknown = [p for p in permissions if p not in PERMISSIONS]
        if unknown:
            logging.error('WebUI access file %s: role %s: unknown permission(s) %s, role ignored',
                          path, name, ', '.join(repr(p) for p in unknown))
            continue
        roles[str(name)] = frozenset(permissions)
    return roles


def binding_scope(scope, inventory_groups):
    """(None for every host or a NodeSet, the scope as written) of a binding. Raises ValueError
    with the reason when the scope is invalid."""
    if scope == 'all':
        return None, 'all'
    if not isinstance(scope, dict) or set(scope) - {'groups', 'nodesets'}:
        raise ValueError('scope must be "all" or {"groups": [...], "nodesets": [...]}')
    nodes = NodeSet()
    groups = scope.get('groups') or []
    nodesets = scope.get('nodesets') or []
    if not isinstance(groups, list) or not isinstance(nodesets, list) or len(groups) + len(nodesets) == 0:
        raise ValueError('scope needs a list of groups or of nodesets')
    for group in groups:
        hosts = inventory_groups.get(group) if isinstance(group, str) else None
        if not isinstance(hosts, list):
            raise ValueError('inventory group {!r} has no hosts in inventory_groups'.format(group))
        for host in hosts:
            nodes.update(NodeSet(str(host)))
    for text in nodesets:
        try:
            nodes.update(NodeSet(str(text)))
        except NodeSetException as error:
            raise ValueError('invalid nodeset {!r}: {}'.format(text, error))
    return nodes, {'groups': list(groups), 'nodesets': [str(text) for text in nodesets]}


def binding_until(until):
    """The last day (datetime.date) of a binding, None when none. Raises ValueError."""
    if until is None:
        return None
    if isinstance(until, datetime.date):
        return until
    if not isinstance(until, str) or not DATE_FORMAT.match(until):
        raise ValueError('until must be a date, YYYY-MM-DD')
    return datetime.datetime.strptime(until, '%Y-%m-%d').date()


def load_access(path):
    """{'roles': {name: permissions}, 'custom': [custom role names], 'bindings': [{'group',
    'role', 'scope' (None or NodeSet), 'written' (scope as written), 'until' (date or None)}]}.
    No file: the built-in roles and no binding (users then have the access of their role only)."""
    access = {'roles': dict(BUILTIN_ROLES), 'custom': [], 'bindings': []}
    if not os.path.exists(path):
        return access
    data = read_users_file(path)
    roles = file_roles(path, data)
    access['roles'] = roles
    access['custom'] = sorted(name for name in roles if name not in BUILTIN_ROLES)
    inventory_groups = data.get('inventory_groups') or {}
    if not isinstance(inventory_groups, dict):
        logging.error('WebUI access file %s: "inventory_groups" must be a mapping, ignored', path)
        inventory_groups = {}
    bindings = data.get('bindings') or []
    if not isinstance(bindings, list):
        logging.error('WebUI access file %s: "bindings" must be a list, ignored', path)
        bindings = []
    for number, binding in enumerate(bindings, start=1):
        try:
            if not isinstance(binding, dict):
                raise ValueError('not a mapping')
            group = binding.get('group')
            client = binding.get('client')
            if (group is None) == (client is None):
                raise ValueError('a binding names a group or a client, not both')
            if group is not None and (not isinstance(group, str) or group == ''):
                raise ValueError('group must be a group name')
            if client is not None and (not isinstance(client, str) or not CLIENT_FORMAT.match(client)):
                raise ValueError('client must be a client id or a token name')
            role = binding.get('role')
            if role not in roles:
                raise ValueError('unknown role {!r}'.format(role))
            scope, written = binding_scope(binding.get('scope', 'all'), inventory_groups)
            until = binding_until(binding.get('until'))
        except ValueError as error:
            logging.error('WebUI access file %s: binding %d ignored: %s', path, number, error)
            continue
        access['bindings'].append({'group': group, 'client': client, 'role': role, 'scope': scope,
                                   'written': written, 'until': until})
    return access


def today():
    """The current day in UTC: a binding gives its role until the end of its last day (UTC)."""
    return datetime.datetime.now(datetime.timezone.utc).date()


def user_bindings(name, user, access):
    """Bindings of a user that are not over: those of their groups, then their built-in role on
    every host (a binding of their own, group None)."""
    day = today()
    client = user.get('client')
    found = [b for b in access['bindings']
             if (b['until'] is None or day <= b['until'])
             and ((b['group'] is not None and b['group'] in user['groups'])
                  or (b['client'] is not None and client is not None and b['client'] == client))]
    if user.get('role') is not None:
        found.append({'group': None, 'client': None, 'role': user['role'], 'scope': None, 'written': 'all', 'until': None})
    return found


def merge_scopes(bindings, access):
    """{permission: None (every host) or NodeSet} given by these bindings."""
    scopes = {}
    for binding in bindings:
        for permission in access['roles'][binding['role']]:
            if permission in scopes and scopes[permission] is None:
                continue
            if binding['scope'] is None or permission in CLUSTER_PERMISSIONS:
                scopes[permission] = None
            else:
                merged = scopes.get(permission) or NodeSet()
                merged = NodeSet(merged)
                merged.update(binding['scope'])
                scopes[permission] = merged
    return scopes


def scope_text(scope):
    """'all', or the nodeset of a scope."""
    return 'all' if scope is None else str(scope)


# ─── scopes of the current request ──────────────────────────────────────────────

def in_scope(hostname, permission=None):
    """True when the permission of the route (or the one given) covers this host."""
    if permission is None:
        permission = g.permission
    if permission not in g.access:
        return False
    scope = g.access[permission]
    if scope is None:
        return True
    try:
        return hostname in scope
    except NodeSetException:
        return False


def as_nodeset(nodes):
    """A NodeSet from a NodeSet, the text of a nodeset, or a list of host names."""
    if isinstance(nodes, (str, NodeSet)):
        return NodeSet(str(nodes))
    return NodeSet.fromlist([str(node) for node in nodes])


def outside_scope(nodes, permission=None):
    """NodeSet of the hosts of nodes (a NodeSet, its text or a list of host names) the permission
    of the route (or the one given) does not cover: empty when it covers all of them."""
    if permission is None:
        permission = g.permission
    nodes = as_nodeset(nodes)
    if permission not in g.access:
        return nodes
    scope = g.access[permission]
    if scope is None:
        return NodeSet()
    return nodes.difference(scope)


def covers(nodes):
    """True when the permission of the route covers every host of nodes (a NodeSet, its text or a
    list of host names)."""
    try:
        return len(outside_scope(nodes)) == 0
    except NodeSetException:
        return False


def refuse_scope(outside):
    """403 for hosts the permission of the route does not cover, naming them."""
    message = '{} permission does not cover {}'.format(g.permission, outside)
    logging.warning('%s %s refused to %s: %s', request.method, request.path, g.user['name'], message)
    return refuse(403, message, hosts=str(outside), outside=str(outside))


def check_hosts(nodes):
    """None when the permission of the route covers every host of nodes (a NodeSet, its text or a
    list of host names), else the 403 answer naming those outside: a request on several hosts is
    all or nothing. Also for a job: its page and answer need every host of the job."""
    try:
        outside = outside_scope(nodes)
    except NodeSetException:
        # Not a nodeset: refused whole, named as written
        return refuse_scope(nodes if isinstance(nodes, str) else ','.join(str(node) for node in nodes))
    if len(outside) > 0:
        return refuse_scope(outside)
    return None


def role_names():
    """Names of the roles the logged in user has now, built-in role first."""
    names = []
    for binding in g.bindings:
        if binding['role'] not in names:
            names.append(binding['role'])
    order = {name: index for index, name in enumerate(LEVELS)}
    return sorted(names, key=lambda name: (order.get(name, len(LEVELS)), name))


def page_permissions(hostname=None):
    """{permission: True or False} for a page: whether the user has it, on this host for a host
    page. Pages show only the actions allowed here (packs still check every request)."""
    if hostname is None:
        return {p: p in g.access for p in PERMISSIONS}
    return {p: in_scope(hostname, p) for p in PERMISSIONS}


def my_access():
    """The logged in user's own access, for My access: groups, roles, permissions and scopes."""
    return {
        'user': g.user['name'],
        'groups': list(g.user['groups']),
        'roles': role_names(),
        'permissions': [{'permission': p, 'hosts': scope_text(g.access[p])} for p in PERMISSIONS if p in g.access],
        'bindings': [{'group': b['group'], 'client': b['client'], 'role': b['role'], 'scope': b['written'],
                      'until': None if b['until'] is None else b['until'].isoformat()}
                     for b in g.bindings],
    }


def access_overview():
    """Every role and binding, for the Access page (expired bindings marked)."""
    users, settings, access = load_files()
    day = today()
    return {
        'roles': [{'name': name, 'builtin': name in BUILTIN_ROLES,
                   'permissions': [p for p in PERMISSIONS if p in access['roles'][name]]}
                  for name in LEVELS + access['custom']],
        'bindings': [{'group': b['group'], 'client': b['client'], 'role': b['role'],
                      'permissions': [p for p in PERMISSIONS if p in access['roles'][b['role']]],
                      'scope': b['written'],
                      'until': None if b['until'] is None else b['until'].isoformat(),
                      'expired': b['until'] is not None and day > b['until']}
                     for b in access['bindings']],
    }


def who_can(permission, hostname):
    """Groups and clients having the permission on this host now, and the local users and local API
    tokens having it (through those groups and clients, or their built-in role)."""
    users, settings, access = load_files()
    day = today()
    groups = set()
    clients = set()
    for b in access['bindings']:
        if permission in access['roles'][b['role']] and (b['until'] is None or day <= b['until']):
            try:
                covered = b['scope'] is None or hostname in b['scope']
            except NodeSetException:
                covered = False
            if covered and b['group'] is not None:
                groups.add(b['group'])
            if covered and b['client'] is not None:
                clients.add(b['client'])
    local = []
    for name, user in users.items():
        if groups.intersection(user['groups']) or (user['role'] is not None and permission in BUILTIN_ROLES[user['role']]):
            local.append(name)
    tokens = [name for name, token in access['tokens'].items()
              if (groups.intersection(token['groups']) or name in clients)
              and (token['until'] is None or day <= token['until'])]
    return {'permission': permission, 'host': hostname, 'groups': sorted(groups), 'clients': sorted(clients),
            'users': sorted(local), 'tokens': sorted(tokens)}


# ─── failed logins ──────────────────────────────────────────────────────────────

def client_address():
    """Address of the client. Behind Apache (the request comes from a loopback address, or through
    the Unix socket, which waitress reports as localhost), the last X-Forwarded-For entry, the only
    one written by Apache: the entries before it come from the client, which can write anything
    there."""
    address = request.remote_addr or ''
    if address in ('127.0.0.1', '::1', 'localhost') or address.startswith('127.'):
        forwarded = request.headers.get('X-Forwarded-For', '')
        last = forwarded.split(',')[-1].strip()
        if last != '':
            return last
    return address


def recent_failures(address, now, window):
    """Failures of an address within the window, the older ones forgotten. Call with the lock."""
    entries = failures.get(address)
    if entries is None:
        return None
    while len(entries) > 0 and entries[0][0] <= now - window:
        entries.popleft()
    if len(entries) == 0:
        del failures[address]
        return None
    return entries


def throttled(address, settings):
    """Seconds this address must wait before its next try, or 0."""
    now = time.monotonic()
    with failures_lock:
        entries = recent_failures(address, now, settings['failure_window'])
        if entries is None or len(entries) < settings['max_failures']:
            return 0
        # Free again when enough failures leave the window
        oldest = entries[len(entries) - settings['max_failures']][0]
        return max(1, math.ceil(oldest + settings['failure_window'] - now))


def record_failure(address, name, settings):
    """Count a failed login. Logs one warning when the address becomes throttled."""
    now = time.monotonic()
    with failures_lock:
        entries = recent_failures(address, now, settings['failure_window'])
        if entries is None:
            entries = collections.deque()
            failures[address] = entries
            while len(failures) > MAX_TRACKED_ADDRESSES:
                failures.popitem(last=False)
        entries.append((now, name))
        # Only the last max_failures entries matter
        while len(entries) > settings['max_failures']:
            entries.popleft()
        count = len(entries)
        names = sorted(set(entry[1] for entry in entries))
    logging.warning('Authentication failed for user %r from %s', name, address)
    if count == settings['max_failures']:
        logging.warning('Failed logins: %s throttled for %ds after %d failures in %ds (user names: %s)',
                        address, settings['failure_window'], count, settings['failure_window'],
                        ', '.join(repr(name) for name in names))


def password_ok(user, password):
    try:
        return check_password_hash(str(user['password_hash']), password)
    except ValueError:
        # Not a hash made by generate_password_hash
        logging.error('WebUI user has an invalid password_hash, see bluebanquise_webui_users')
        return False


# ─── checks of every request ────────────────────────────────────────────────────

def login_required():
    """Answer asking for a user and password: the browser shows its login window. A cross-origin
    read gets no challenge unless it asks for it (?login=1): no login window unasked."""
    if cross_origin_read() and request.args.get('login') != '1':
        return Response('Authentication required\n', 401)
    return Response('Authentication required\n', 401, {'WWW-Authenticate': 'Basic realm="' + REALM + '"'})


def cross_origin_read():
    """True for a read another listed origin may make: GET, a route of CROSS_ORIGIN_ROUTES."""
    return (request.method == 'GET' and request.endpoint in CROSS_ORIGIN_ROUTES
            and request.headers.get('Origin') in allowed_origins)


def cross_origin(response):
    """Run after every request of the pack (after_request): the permission headers of a
    cross-origin read, on every answer of it (a 401 included, so the page can tell "not
    connected"). The cross-origin routes vary by Origin as soon as one origin is listed."""
    if allowed_origins and request.endpoint in CROSS_ORIGIN_ROUTES:
        response.vary.add('Origin')
    if cross_origin_read():
        response.headers['Access-Control-Allow-Origin'] = request.headers['Origin']
        response.headers['Access-Control-Allow-Credentials'] = 'true'
    return response


def refuse(code, message, hosts='', outside=''):
    """Answer refusing the request of a logged in user. A refused write gets its AUDIT line."""
    if request.method in WRITE_METHODS:
        audit(request.method + ' ' + request.path, hosts, 'refused', message, outside=outside)
    return jsonify({'error': message}), code


def logged_out():
    """Answer of the Log out button: 200, so the browser keeps the logout credentials instead of
    the real ones (browsers keep the credentials of a request only when it succeeds)."""
    return jsonify({'message': 'Logged out'}), 200


def check_request(route_permissions):
    """Run before every request of the pack. Returns None when the request can go on, or the
    answer refusing it:
      200  the Log out button (see Logout above)
      401  no user, unknown user or wrong password (the browser then shows its login window),
           or the user logout
      429  too many failed logins from this client address (Retry-After: seconds to wait)
      415  a write request (POST, PUT, PATCH, DELETE) not sent as JSON
      403  the user has not the permission of the route, or not on the host of the route, or the
           route has no valid permission in route_permissions
    Every request is checked, even from 127.0.0.1: otherwise any account of the management host
    could use the API without a password. In oidc mode, the identity Apache sends replaces the
    password check on the normal address (see Authentication modes)."""
    if auth_mode == 'oidc':
        via = request.headers.get(AUTH_HEADER)
        if via == 'oidc':
            return check_identity(route_permissions)
        if via == 'token':
            return check_token_identity(route_permissions)
        if via != 'local':
            # Not from Apache: never a login window, there is no password to give here
            return Response('Authentication required\n', 401)
    auth = request.authorization
    if auth is None:
        return login_required()
    if auth.type != 'basic':
        # A Bearer token: local mode only (on the emergency listener, people log in with passwords)
        if auth_mode == 'local' and auth.type == 'bearer':
            return check_local_token(auth.token or '', route_permissions)
        return login_required()
    name = auth.username

    # Log out button, then the next page: never a failed login
    if name == LOGOUT_USER:
        if request.headers.get('X-BlueBanquise-Logout') == '1':
            return logged_out()
        return login_required()

    users, settings, access = load_files()
    address = client_address()
    wait = throttled(address, settings)
    if wait > 0:
        return jsonify({'error': 'Too many failed logins from {}, try again in {} seconds'.format(address, wait)}), 429, {'Retry-After': str(wait)}

    password = auth.password or ''
    if name in users:
        password_good = password_ok(users[name], password)
    else:
        check_password_hash(UNKNOWN_USER_HASH, password)
        password_good = False
    if not password_good:
        record_failure(address, name, settings)
        return login_required()
    if auth_mode == 'oidc':
        warn_emergency(name)
    g.auth = 'local'
    return authorize(name, users[name], access, route_permissions)


def check_identity(route_permissions):
    """oidc mode, normal address: the user and groups Apache sends (after the identity provider's
    login); no password, no throttling (the identity provider does it)."""
    name = request.headers.get(USER_HEADER, '').strip()
    if name == '' or name == '(null)':
        logging.warning('%s %s: no user name from Apache (claim missing?), refused', request.method, request.path)
        return Response('Authentication required\n', 401)
    groups = [group.strip() for group in request.headers.get(GROUPS_HEADER, '').split(',')]
    groups = tuple(group for group in groups if group not in ('', '(null)'))
    users, settings, access = load_files()
    g.auth = 'oidc'
    return authorize(name, {'role': None, 'groups': groups}, access, route_permissions)


def token_refused():
    """401 for a token: no Basic challenge, so a browser opens no login window."""
    return Response('A valid API token is needed\n', 401, {'WWW-Authenticate': 'Bearer realm="' + REALM + '"'})


def check_local_token(token, route_permissions):
    """local mode: a local API token, on /api/ routes only. The name in the token selects the
    entry; the sha256 of the whole token is compared in constant time."""
    if not request.path.startswith('/api/'):
        return token_refused()
    users, settings, access = load_files()
    address = client_address()
    wait = throttled(address, settings)
    if wait > 0:
        return jsonify({'error': 'Too many failed logins from {}, try again in {} seconds'.format(address, wait)}), 429, {'Retry-After': str(wait)}
    match = TOKEN_FORMAT.match(token)
    name = match.group(1) if match else None
    entry = access['tokens'].get(name) if name else None
    expected = entry['token_hash'] if entry else token_hash('no such token')
    good = hmac.compare_digest(token_hash(token), expected) and entry is not None
    if good and entry['until'] is not None and today() > entry['until']:
        logging.warning('API token %r is past its last day (%s), refused', name, entry['until'])
        good = False
    if not good:
        record_failure(address, 'token:' + (name or '?'), settings)
        return token_refused()
    g.auth = 'token'
    return authorize('token:' + name, {'role': None, 'groups': entry['groups'], 'client': name}, access, route_permissions)


def check_token_identity(route_permissions):
    """oidc mode: an identity provider access token Apache checked (signature, issuer, audience,
    expiry), on /api/ routes only. A machine usually has no user name: client:<client id>."""
    if not request.path.startswith('/api/'):
        return Response('Authentication required\n', 401)
    user = request.headers.get(USER_HEADER, '').strip()
    client = request.headers.get(CLIENT_HEADER, '').strip()
    user = '' if user == '(null)' else user
    client = '' if client == '(null)' else client
    if user == '' and client == '':
        logging.warning('%s %s: token without user name or client id from Apache, refused', request.method, request.path)
        return Response('Authentication required\n', 401)
    groups = [group.strip() for group in request.headers.get(GROUPS_HEADER, '').split(',')]
    groups = tuple(group for group in groups if group not in ('', '(null)'))
    users, settings, access = load_files()
    g.auth = 'token'
    return authorize(user or 'client:' + client, {'role': None, 'groups': groups, 'client': client or None},
                     access, route_permissions)


def warn_emergency(name):
    """A local user on the emergency listener in oidc mode: a warning, once per user every
    EMERGENCY_WARNING_INTERVAL seconds."""
    now = time.monotonic()
    with emergency_lock:
        last = emergency_warnings.get(name)
        if last is not None and now - last < EMERGENCY_WARNING_INTERVAL:
            return
        emergency_warnings[name] = now
    logging.warning('Emergency login: local user %r on the emergency listener (oidc mode)', name)


def request_mode():
    """How the user of this request logged in: oidc (identity provider) or local (password)."""
    return getattr(g, 'auth', 'local')


def authorize(name, user, access, route_permissions):
    """The checks of a logged in user: JSON writes, the permission of the route, its host."""
    g.user = {'name': name, 'role': user['role'], 'groups': user['groups'], 'client': user.get('client')}
    g.bindings = user_bindings(name, user, access)
    g.access = merge_scopes(g.bindings, access)
    g.permission = route_permissions.get(request.endpoint, '')

    # A browser can not send a JSON request to another web site without its agreement (which
    # packs never give), while a simple form can be sent from anywhere: writes must be JSON, so
    # another web site can not use the credentials a browser keeps to act here.
    if request.method in WRITE_METHODS and not request.is_json:
        return refuse(415, 'POST, PUT, PATCH and DELETE requests must be sent as JSON (Content-Type: application/json)')

    # No route matched (Flask answers 404 or 405 itself)
    if request.endpoint is None:
        return None

    permission = g.permission
    if permission == LOGIN_ONLY:
        return None
    if permission not in PERMISSIONS:
        logging.error('Route %s has no valid permission in ROUTE_PERMISSIONS (%r): refused to everyone',
                      request.endpoint, permission)
        return refuse(403, 'This route has no valid permission, refused')
    if permission not in g.access:
        logging.warning('%s %s refused to %s: %s permission needed', request.method, request.path, name, permission)
        return refuse(403, '{} permission needed, {} does not have it'.format(permission, name))
    # A route about one host: refused when the permission does not cover it
    hostname = (request.view_args or {}).get('hostname')
    if hostname is not None and not in_scope(hostname):
        return refuse_scope(hostname)
    return None


# ─── audit ──────────────────────────────────────────────────────────────────────

def audit(action, hosts, result, message, outside=''):
    """One line per write request, in the journal of the pack, with the same format in every pack:

    AUDIT user="jdoe" pack="supervision" permission="supervision.maintenance" action="maintenance.start" hosts="c001" result="ok" outside="" job="" message="..."

    result: ok (done), failed (refused by the pack: not in maintenance...), refused (refused by
    check_request: permission, scope, not JSON; action is then the method and path of the request).
    permission is the permission of the route; outside, for a request refused for its scope, the
    hosts the permission does not cover.
    job is the Automation job id, sent by Automation in the X-BlueBanquise-Job header (any user
    can send this header: it says where a request comes from, it proves nothing).
    Every value is quoted as JSON: quotes, new lines and other control characters are escaped,
    so no text can write a fake second line. Printed, not logged: the log level of the pack must
    never hide an audit line."""
    line = 'AUDIT user={} pack={} permission={} action={} hosts={} result={} outside={} job={} message={}'.format(
        json.dumps(g.user['name']),
        json.dumps(pack),
        json.dumps(getattr(g, 'permission', '')),
        json.dumps(action),
        json.dumps(hosts),
        json.dumps(result),
        json.dumps(outside),
        json.dumps(request.headers.get('X-BlueBanquise-Job', '')),
        json.dumps(message),
    )
    if len(line) > MAX_AUDIT_LINE:
        line = line[:MAX_AUDIT_LINE] + '... (cut)'
    sys.stdout.write(line + '\n')
    sys.stdout.flush()


# ─── password hash, for the inventory ──────────────────────────────────────────

def new_token(name):
    """Print a new local API token and its hash, for bluebanquise_webui_api_tokens."""
    if not TOKEN_NAME.match(name):
        print('Error: a token name is letters, digits, . and - (at most 64)')
        sys.exit(1)
    secret = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode('ascii').rstrip('=')
    token = TOKEN_PREFIX + name + '_' + secret
    print('Token (give it to the script, keep it secret): ' + token)
    print('token_hash (for bluebanquise_webui_api_tokens): ' + token_hash(token))


def hash_password():
    """Ask a password twice, print its hash for bluebanquise_webui_users."""
    password = getpass.getpass('Password: ')
    if password != getpass.getpass('Password again: '):
        print('Error: passwords do not match')
        sys.exit(1)
    print(generate_password_hash(password))


if __name__ == '__main__':
    if len(sys.argv) == 3 and sys.argv[1] == 'token':
        new_token(sys.argv[2])
    else:
        hash_password()
