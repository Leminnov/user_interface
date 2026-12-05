#!/usr/lib/bluebanquise/venv/bin/python3
# DUPLICATED FILE: any change made to this file must be made identically in every copy below.
# Copies:
#   collections/management/roles/bluebanquise_federator/files/lib/webui_auth.py
#   collections/management/roles/bluebanquise_operation/files/lib/webui_auth.py
#   collections/management/roles/bluebanquise_slurm/files/lib/webui_auth.py
#   collections/management/roles/bluebanquise_supervision/files/lib/webui_auth.py
"""
webui_auth.py: users, levels and audit lines, shared by every BlueBanquise WebUI pack.

Users
  Read from /etc/bluebanquise/webui/users.yml (inventory variable bluebanquise_webui_users,
  templated by every pack role), then from /etc/bluebanquise/webui/users.d/*.yml (service
  accounts, each file dropped by the role owning the account). Same format in both files:

    users:
      "jdoe": {"password_hash": "scrypt:32768:8:1$...", "role": "operator"}

  The files are checked at every request, and read again as soon as one of them changes:
  users.yml is shared by every pack, and the role of one pack can change it without restarting
  the daemons of the other packs. The user name "logout" is reserved (see Logout below).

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

Cross-origin reads (several clusters on one overview, bluebanquise_webui_allowed_origins)
  Packs answer to their own address only, except for the origins (scheme://host[:port]) the
  administrator lists: these may read the routes of CROSS_ORIGIN_ROUTES (read-only summaries),
  with the user's own login and level here. Only GET; never a write (a JSON write needs a
  preflight, never granted). Such a read without login gets 401 without the login challenge, so
  the browser opens no login window on the other cluster's page, unless the read asks for one
  with ?login=1 (the Connect button of the cluster's card). Browsers send a login they keep for
  this address only after a challenge.

Levels, each one can do everything the previous one can:
  viewer    cluster overview, and the summary of every pack
  operator  everything about hosts: pack pages, actions
  admin     inventory editing, and anything marked admin later

In a pack:

  import webui_auth

  # Who can do what: minimum level of each route, by the name of its function.
  # A route missing here is refused to everyone.
  ROUTE_LEVELS = {
      'get_hosts': 'operator',
      ...
  }

  @app.before_request
  def check_user():
      return webui_auth.check_request(ROUTE_LEVELS)

  @app.after_request
  def cross_origin(response):
      return webui_auth.cross_origin(response)

  # In a write route, once the action is done ('ok') or refused by the pack ('failed'):
  webui_auth.audit('maintenance.start', hostname, 'ok', message)

  # In main(), before serving (allowed_origins: bluebanquise_webui_allowed_origins):
  webui_auth.start('supervision', settings.get('allowed_origins'))

  # The logged in user, in any route: g.user['name'], g.user['role']

Print the hash of a password, for bluebanquise_webui_users:
  /usr/lib/bluebanquise/venv/bin/python3 webui_auth.py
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

import yaml
from flask import Response, g, jsonify, request
from werkzeug.security import check_password_hash, generate_password_hash

USERS_FILE = '/etc/bluebanquise/webui/users.yml'
USERS_FOLDER = '/etc/bluebanquise/webui/users.d'

# Name shown by the browser in its login window. The same in every pack: after one login, the
# browser sends the same user and password to every pack (same address, same realm).
REALM = 'BlueBanquise'

# From the lowest to the highest
LEVELS = ['viewer', 'operator', 'admin']

WRITE_METHODS = ('POST', 'PUT', 'PATCH', 'DELETE')

# An audit line longer than this is cut: journald splits longer lines (48K bytes by default), and
# the second part would be a line of its own. Values are ASCII (JSON escapes the others).
MAX_AUDIT_LINE = 8000

# Checked when the user name is unknown, so that the answer takes as long as for a known user
# (about 80 ms): the response time does not tell which user names exist.
UNKNOWN_USER_HASH = generate_password_hash('unknown user')

# Name of the pack using this module, for audit lines. Set by start().
pack = None

# Last users and login settings read, and the state of the files they were read from:
# (files state, users, login settings)
users_cache = (None, {}, None)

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


def start(pack_name, origins=None):
    """Called once by the pack, in main(), before serving. origins: the addresses allowed to read
    the cross-origin routes (bluebanquise_webui_allowed_origins)."""
    global pack, allowed_origins
    pack = pack_name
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


def load_files():
    """Users and failed logins settings, read again only when a file changed, so a mistake in a
    file is logged once, not at every request. Returns (users, login settings)."""
    global users_cache
    paths = [USERS_FILE] + sorted(glob.glob(os.path.join(USERS_FOLDER, '*.yml')))
    state = users_files_state(paths)
    if state == users_cache[0]:
        return users_cache[1], users_cache[2]

    users = {}
    login = dict(LOGIN_DEFAULTS)
    for path in paths:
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
            if not isinstance(user, dict) or not user.get('password_hash') or user.get('role') not in LEVELS:
                logging.error('WebUI users file %s: user %s needs a password_hash and a role (%s), ignored',
                              path, name, ', '.join(LEVELS))
                continue
            users[name] = user

    # One assignment: other threads see the old or the new files, never a mix
    users_cache = (state, users, login)
    return users, login


def load_users():
    """All users: users.yml first, then users.d/*.yml in alphabetical order. A user already
    defined in a previous file is ignored: a file of users.d can not replace a user of users.yml."""
    return load_files()[0]


def login_settings():
    """Failed logins settings of users.yml: {'max_failures': ..., 'failure_window': ...}."""
    return load_files()[1]


# ─── failed logins ──────────────────────────────────────────────────────────────

def client_address():
    """Address of the client. Behind Apache (the request comes from a loopback address), the last
    X-Forwarded-For entry, the only one written by Apache: the entries before it come from the
    client, which can write anything there."""
    address = request.remote_addr or ''
    if address in ('127.0.0.1', '::1') or address.startswith('127.'):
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


def allowed(user, level, host=None):
    """True when the user has at least this level. host is not used yet: it is the place where
    tenants will be checked later (a user limited to some hosts), without changing any caller."""
    return LEVELS.index(user['role']) >= LEVELS.index(level)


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


def refuse(code, message):
    """Answer refusing the request of a logged in user. A refused write gets its AUDIT line."""
    if request.method in WRITE_METHODS:
        audit(request.method + ' ' + request.path, '', 'refused', message)
    return jsonify({'error': message}), code


def logged_out():
    """Answer of the Log out button: 200, so the browser keeps the logout credentials instead of
    the real ones (browsers keep the credentials of a request only when it succeeds)."""
    return jsonify({'message': 'Logged out'}), 200


def check_request(route_levels):
    """Run before every request of the pack. Returns None when the request can go on, or the
    answer refusing it:
      200  the Log out button (see Logout above)
      401  no user, unknown user or wrong password (the browser then shows its login window),
           or the user logout
      429  too many failed logins from this client address (Retry-After: seconds to wait)
      415  a write request (POST, PUT, PATCH, DELETE) not sent as JSON
      403  the user has not the level needed by the route, or the route has no valid level in
           route_levels
    Every request is checked, even from 127.0.0.1: otherwise any account of the management host
    could use the API without a password."""
    auth = request.authorization
    if auth is None:
        return login_required()
    name = auth.username

    # Log out button, then the next page: never a failed login
    if name == LOGOUT_USER:
        if request.headers.get('X-BlueBanquise-Logout') == '1':
            return logged_out()
        return login_required()

    users, settings = load_files()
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
    g.user = {'name': name, 'role': users[name]['role']}

    # A browser can not send a JSON request to another web site without its agreement (which
    # packs never give), while a simple form can be sent from anywhere: writes must be JSON, so
    # another web site can not use the credentials a browser keeps to act here.
    if request.method in WRITE_METHODS and not request.is_json:
        return refuse(415, 'POST, PUT, PATCH and DELETE requests must be sent as JSON (Content-Type: application/json)')

    # No route matched (Flask answers 404 or 405 itself)
    if request.endpoint is None:
        return None

    level = route_levels.get(request.endpoint)
    if level not in LEVELS:
        logging.error('Route %s has no valid level in ROUTE_LEVELS (%r): refused to everyone', request.endpoint, level)
        return refuse(403, 'This route has no valid access level, refused')
    if not allowed(g.user, level):
        logging.warning('%s %s refused to %s: %s level needed, user is %s',
                        request.method, request.path, name, level, g.user['role'])
        return refuse(403, '{} level needed, {} is {}'.format(level, name, g.user['role']))
    return None


# ─── audit ──────────────────────────────────────────────────────────────────────

def audit(action, hosts, result, message):
    """One line per write request, in the journal of the pack, with the same format in every pack:

    AUDIT user="jdoe" pack="supervision" action="maintenance.start" hosts="c001" result="ok" job="" message="..."

    result: ok (done), failed (refused by the pack: not in maintenance...), refused (refused by
    check_request: level, not JSON; action is then the method and path of the request).
    job is the Automation job id, sent by Automation in the X-BlueBanquise-Job header (any user
    can send this header: it says where a request comes from, it proves nothing).
    Every value is quoted as JSON: quotes, new lines and other control characters are escaped,
    so no text can write a fake second line. Printed, not logged: the log level of the pack must
    never hide an audit line."""
    line = 'AUDIT user={} pack={} action={} hosts={} result={} job={} message={}'.format(
        json.dumps(g.user['name']),
        json.dumps(pack),
        json.dumps(action),
        json.dumps(hosts),
        json.dumps(result),
        json.dumps(request.headers.get('X-BlueBanquise-Job', '')),
        json.dumps(message),
    )
    if len(line) > MAX_AUDIT_LINE:
        line = line[:MAX_AUDIT_LINE] + '... (cut)'
    sys.stdout.write(line + '\n')
    sys.stdout.flush()


# ─── password hash, for the inventory ──────────────────────────────────────────

def hash_password():
    """Ask a password twice, print its hash for bluebanquise_webui_users."""
    password = getpass.getpass('Password: ')
    if password != getpass.getpass('Password again: '):
        print('Error: passwords do not match')
        sys.exit(1)
    print(generate_password_hash(password))


if __name__ == '__main__':
    hash_password()
