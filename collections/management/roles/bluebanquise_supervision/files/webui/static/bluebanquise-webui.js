// DUPLICATED FILE: any change made to this file must be made identically in every copy below.
// Copies:
//   collections/management/roles/bluebanquise_federator/files/webui/static/bluebanquise-webui.js
//   collections/management/roles/bluebanquise_operation/files/webui/static/bluebanquise-webui.js
//   collections/management/roles/bluebanquise_slurm/files/webui/static/bluebanquise-webui.js
//   collections/management/roles/bluebanquise_supervision/files/webui/static/bluebanquise-webui.js
//
// bluebanquise-webui.js: helpers shared by every WebUI pack. Plain JavaScript, no framework.
//
// A page uses it like this:
//   - its fields are written in the page HTML, each with an id;
//   - a load function calls apiRequest() and fills the fields one by one, with textContent;
//   - a save function reads the fields one by one and sends them with apiRequest().
//
// Data coming from the API is always inserted with textContent, never as HTML (innerHTML), so it
// can never be interpreted by the browser.
//
// This file is loaded at the end of <body>, so the page is already there when it runs.

// URL prefix of the pack (for example /webui/supervision), host of a host page (empty on other
// pages), and the permissions of the logged in user on this page ({permission: true or false},
// on the host of a host page). All are written by the server in the <body> tag of
// webui_base.html. PERMISSIONS only hides what the user can not use: every request is still
// checked by the server.
const SCRIPT_ROOT = document.body.dataset.scriptRoot;
const HOST = document.body.dataset.host;
const PERMISSIONS = JSON.parse(document.body.dataset.permissions || '{}');

// How the user logged in: local (a password, kept by the browser) or oidc (the site's identity
// provider, a session of Apache's mod_auth_openidc)
const AUTH = document.body.dataset.auth || 'local';

// The folder of every pack (/webui), from this pack's prefix (/webui/slurm)
const PACKS_ROOT = SCRIPT_ROOT.substring(0, SCRIPT_ROOT.lastIndexOf('/'));


// True when the user has this permission on this page (on its host for a host page)
function allowed(permission) {
  return PERMISSIONS[permission] === true;
}


// Call the REST API of this pack, for example apiRequest('GET', 'api/hosts').
// path has no leading /. body is optional, sent as JSON.
// Returns the JSON answer. On error, shows a notification and throws an Error.
// A success answer to a write request (POST, PUT, PATCH, DELETE) with a "message" field also
// shows a notification. GET answers are data: a "message" field in them (a job) is not shown.
async function apiRequest(method, path, body) {
  const options = {method: method, headers: {}};
  if (body !== undefined) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(body);
  }

  // window.location.origin never holds credentials: a page opened as http://user:pass@host/
  // can not fetch a relative URL, the browser refuses URLs with credentials.
  const url = window.location.origin + SCRIPT_ROOT + '/' + path;

  let response;
  try {
    response = await fetch(url, options);
  } catch (error) {
    showNotification('is-danger', 'Server not reachable: ' + error.message);
    throw error;
  }

  // Errors from Apache (pack daemon stopped...) are HTML pages, not JSON
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    data = null;
  }

  if (!response.ok) {
    let message = method + ' ' + path + ': HTTP error ' + response.status;
    if (data !== null && data.error) {
      message = data.error;
    }
    if (response.status === 401 && AUTH === 'oidc') {
      // Apache answers 401 to an API call once the session ended (idle, too long, logged out
      // elsewhere): a page can not follow the identity provider's login from a fetch
      message = 'Your session ended';
      showSessionEnded();
    } else {
      showNotification('is-danger', message);
    }
    throw new Error(message);
  }

  if (method !== 'GET' && data !== null && data.message) {
    showNotification('is-success', data.message);
  }
  return data;
}


// Call the REST API of a pack, this one or another one, for example
// packRequest('supervision', 'api/summary'). Shows no notification and never throws: the page
// shows what went wrong where the data would be (a pack that is stopped must not fill the screen
// with notifications at every refresh). Returns:
//   {ok: true, status: 200, data: <JSON answer>}
//   {ok: false, status: <HTTP code, 0 when not reachable>, error: '<what went wrong>',
//    answeredByPack: true when the pack itself answered the error (JSON {"error"}), false when
//    Apache did (pack stopped or not installed: an HTML page)}
async function packRequest(pack, path) {
  // Packs are side by side: /webui/cluster -> /webui/supervision/api/summary
  const packsRoot = SCRIPT_ROOT.substring(0, SCRIPT_ROOT.lastIndexOf('/'));
  const url = window.location.origin + packsRoot + '/' + pack + '/' + path;

  let response;
  try {
    // A pack that hangs is given up after 10 seconds
    response = await fetch(url, {signal: AbortSignal.timeout(10000)});
  } catch (error) {
    return {ok: false, status: 0, error: 'not reachable (' + error.message + ')', answeredByPack: false};
  }

  // Errors from Apache (pack daemon stopped, pack not installed...) are HTML pages, not JSON
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    data = null;
  }

  if (!response.ok) {
    let message = 'HTTP error ' + response.status;
    if (data !== null && data.error) {
      message = data.error;
    }
    return {ok: false, status: response.status, error: message, answeredByPack: data !== null};
  }
  if (data === null) {
    return {ok: false, status: response.status, error: 'answer is not JSON', answeredByPack: false};
  }
  return {ok: true, status: response.status, data: data};
}


// A summary of another contract than the one this WebUI reads is not understood: it becomes an
// error naming the contract, so the pack is shown unavailable and left out of the map.
function understoodSummary(result) {
  if (result.ok && result.data.contract !== WEBUI_CONTRACT) {
    return {ok: false, status: result.status, answeredByPack: true,
            error: 'contract ' + result.data.contract + ' is not known by this WebUI (it reads contract ' + WEBUI_CONTRACT + '): update the WebUI'};
  }
  return result;
}


// ─── summaries of packs (federator contract) ────────────────────────────────────
// as_of is the time of the data, in seconds since 1970, refresh the seconds between two
// refreshes of the data of its pack. Ages are computed with the clock of the browser.

// Data older than 3 times the refresh period of its pack is stale: shown grey, never green
// (a stale green is worse than a grey). A pack giving no refresh period is never stale.
function isStale(asOf, refresh) {
  if (refresh === undefined || refresh === null) {
    return false;
  }
  return Date.now() / 1000 - asOf > 3 * refresh;
}

// Age of data, for example "5 min ago"
function ageText(asOf) {
  const seconds = Math.max(0, Math.round(Date.now() / 1000 - asOf));
  if (seconds < 120) {
    return seconds + ' s ago';
  }
  if (seconds < 7200) {
    return Math.round(seconds / 60) + ' min ago';
  }
  if (seconds < 172800) {
    return Math.round(seconds / 3600) + ' h ago';
  }
  return Math.round(seconds / 86400) + ' days ago';
}


// ─── times ──────────────────────────────────────────────────────────────────────
// Every time on the pages is shown the same way: in the browser's local time and language, the
// time alone when today, with the date otherwise, then its age: "19:02 (8 min ago)". The exact
// value is in the tooltip and in the datetime attribute of a <time> element.
// value: seconds since 1970 (number), or an ISO string. An ISO string with an offset
// (2026-11-05T10:15:00+01:00, supervision) is converted to local time. Without an offset
// (2026-12-05T10:00:00, Slurm reason times, local time of the management host) it is shown as
// written, never shifted: JavaScript reads such a string as a local time.

function parseTime(value) {
  if (typeof value === 'number') {
    const date = new Date(value * 1000);
    return {date: date, iso: isNaN(date) ? String(value) : date.toISOString(), noOffset: false};
  }
  const text = String(value);
  return {date: new Date(text), iso: text, noOffset: /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(:\d{2}(\.\d+)?)?$/.test(text)};
}

function timeText(value) {
  const time = parseTime(value);
  if (isNaN(time.date)) {
    return String(value);
  }
  const now = new Date(Date.now());
  const options = {hour: '2-digit', minute: '2-digit'};
  if (time.date.toDateString() !== now.toDateString()) {
    options.day = 'numeric';
    options.month = 'short';
    if (time.date.getFullYear() !== now.getFullYear()) {
      options.year = 'numeric';
    }
  }
  const shown = new Intl.DateTimeFormat(undefined, options).format(time.date);
  // A time ahead of the browser's clock (a Slurm time from a management host in another time
  // zone): no age rather than a wrong "0 s ago"
  if (time.date.getTime() > now.getTime() + 60000) {
    return shown;
  }
  return shown + ' (' + ageText(time.date.getTime() / 1000) + ')';
}

// A <time> element showing timeText(value), built with textContent only (never HTML)
function timeElement(value) {
  const time = parseTime(value);
  const node = document.createElement('time');
  node.textContent = timeText(value);
  node.dateTime = time.iso;
  node.title = time.noOffset ? time.iso + ' (time of the management host)' : time.iso;
  return node;
}


// Show a message in the top right corner. type: is-success, is-danger, is-warning, is-info.
// Success messages close after 5 seconds, others after 15 seconds.
// Once: the session ended (oidc mode), with a button loading the page again, which goes through
// the identity provider's login
let sessionEndedShown = false;

function showSessionEnded() {
  if (sessionEndedShown) {
    return;
  }
  sessionEndedShown = true;
  const box = element('div', 'notification is-warning webui-session-ended');
  box.appendChild(element('span', null, 'Your session ended: the page can not read new data. '));
  const again = element('button', 'button is-small ml-2', 'Log in again');
  again.addEventListener('click', function () {
    window.location.reload();
  });
  box.appendChild(again);
  document.getElementById('notifications').appendChild(box);
}

function showNotification(type, message) {
  const box = element('div', 'notification ' + type);
  const close = element('button', 'delete');
  close.addEventListener('click', function () {
    box.remove();
  });
  box.appendChild(close);
  box.appendChild(element('span', null, message));
  document.getElementById('notifications').appendChild(box);

  let seconds = 15;
  if (type === 'is-success') {
    seconds = 5;
  }
  setTimeout(function () {
    box.remove();
  }, seconds * 1000);
}


// Create an element, with optional CSS classes and text (always inserted as text, never as HTML)
function element(tag, classes, text) {
  const node = document.createElement(tag);
  if (classes) {
    node.className = classes;
  }
  if (text !== undefined && text !== null) {
    node.textContent = text;
  }
  return node;
}


// ─── settings remembered by the browser ─────────────────────────────────────────

function savedSetting(name) {
  try {
    return localStorage.getItem(name);
  } catch (error) {
    return null;
  }
}

function saveSetting(name, value) {
  try {
    localStorage.setItem(name, value);
  } catch (error) {
    // Storage not available (private window...): the setting is just not remembered
  }
}


// ─── display settings ───────────────────────────────────────────────────────────
// The Display button of the top bar opens a panel with two settings, saved in the browser and
// applied early by a small script in the <head> of webui_base.html:
//   - theme: system (default: Bulma follows the system theme, no data-theme), light or dark
//     (data-theme on <html>);
//   - light style: default, or a palette (data-light-style on <html>, set only while the page
//     is light);
//   - dark style: default, or a palette (data-dark-style on <html>, set only while the page is
//     dark, so one CSS block per style serves both forced and system dark);
//   - state colors: standard (default) or colorblind (data-palette="colorblind" on <html>, read by
//     bluebanquise-webui.css).

// The theme shown now: the forced one, or the system one

function currentTheme() {
  const forced = document.documentElement.getAttribute('data-theme');
  if (forced) {
    return forced;
  }
  if (window.matchMedia('(prefers-color-scheme: dark)').matches) {
    return 'dark';
  }
  return 'light';
}

function applyTheme(choice) {
  if (choice === 'light' || choice === 'dark') {
    document.documentElement.setAttribute('data-theme', choice);
  } else {
    document.documentElement.removeAttribute('data-theme');
  }
}

const STYLES = {
  dark: ['default', 'catppuccin-mocha', 'github-dark', 'nord', 'dracula'],
  light: ['default', 'catppuccin-latte', 'github-light', 'nord-light', 'solarized-light'],
};

// The saved style of a theme (light or dark), default when none or unknown
function savedStyle(theme) {
  const style = savedSetting(theme + '-style');
  return STYLES[theme].includes(style) ? style : 'default';
}

// Called whenever the theme, a style or the system theme changes: the style of the theme shown
// now is set, the other one removed
function applyStyles() {
  const shown = currentTheme();
  for (const theme of ['light', 'dark']) {
    const style = savedStyle(theme);
    if (theme === shown && style !== 'default') {
      document.documentElement.setAttribute('data-' + theme + '-style', style);
    } else {
      document.documentElement.removeAttribute('data-' + theme + '-style');
    }
  }
}

function applyPalette(choice) {
  if (choice === 'colorblind') {
    document.documentElement.setAttribute('data-palette', 'colorblind');
  } else {
    document.documentElement.removeAttribute('data-palette');
  }
}

const displaySettings = document.getElementById('display-settings');

// Check the radio buttons of the saved choices
function showDisplaySettings() {
  const theme = ['light', 'dark'].includes(savedSetting('theme')) ? savedSetting('theme') : 'system';
  const palette = savedSetting('palette') === 'colorblind' ? 'colorblind' : 'standard';
  displaySettings.querySelector('input[name="webui-theme"][value="' + theme + '"]').checked = true;
  displaySettings.querySelector('input[name="webui-light-style"][value="' + savedStyle('light') + '"]').checked = true;
  displaySettings.querySelector('input[name="webui-dark-style"][value="' + savedStyle('dark') + '"]').checked = true;
  displaySettings.querySelector('input[name="webui-palette"][value="' + palette + '"]').checked = true;
}

// A choice applies at once and is saved
displaySettings.addEventListener('change', function (event) {
  if (event.target.name === 'webui-theme') {
    applyTheme(event.target.value);
    saveSetting('theme', event.target.value);
    applyStyles();
  } else if (event.target.name === 'webui-light-style' || event.target.name === 'webui-dark-style') {
    saveSetting(event.target.name.replace('webui-', ''), event.target.value);
    applyStyles();
  } else if (event.target.name === 'webui-palette') {
    applyPalette(event.target.value);
    saveSetting('palette', event.target.value);
  }
});

showDisplaySettings();
applyStyles();
window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', applyStyles);


// ─── menus of the top bar ───────────────────────────────────────────────────────
// The Display panel and the user menu are <details>: they open and close natively with the mouse
// and the keyboard. One is open at a time; a click outside or Escape closes them (focus back on
// the button).

const popovers = document.querySelectorAll('details.webui-popover');
for (const popover of popovers) {
  popover.addEventListener('toggle', function () {
    if (popover.open) {
      for (const other of popovers) {
        if (other !== popover) {
          other.open = false;
        }
      }
    }
  });
}
document.addEventListener('click', function (event) {
  for (const popover of popovers) {
    if (popover.open && !popover.contains(event.target)) {
      popover.open = false;
    }
  }
});
document.addEventListener('keydown', function (event) {
  if (event.key !== 'Escape') {
    return;
  }
  for (const popover of popovers) {
    if (popover.open) {
      popover.open = false;
      popover.querySelector('summary').focus();
    }
  }
});


// ─── switch user, log out ───────────────────────────────────────────────────────
// A browser keeps Basic credentials until it is closed, and has no way to forget them on request.
// forgetCredentials() replaces them: it sends a request with the reserved user "logout", which the
// packs accept for this request only (X-BlueBanquise-Logout header), so the browser keeps these
// credentials instead of the real ones. All packs share the same address and realm: this logs out
// of all of them. XMLHttpRequest is used because it is the only API whose credentials the browsers
// keep: a fetch() with an Authorization header does not change the credentials it remembers.
//   - Switch user: then reload: the pack refuses "logout" and the browser asks for a login.
//   - Log out: then open the logged-out page (../logged-out, static, served without login), whose
//     Log in link goes back to the cluster overview, and to the browser's login window.

function forgetCredentials(then) {
  const request = new XMLHttpRequest();
  request.open('GET', window.location.origin + SCRIPT_ROOT + '/', true, 'logout', 'logout');
  request.setRequestHeader('X-BlueBanquise-Logout', '1');
  request.onloadend = then;
  request.send();
}

// oidc mode: mod_auth_openidc ends the session at its redirect URI (<packs root>/oidc-callback),
// then sends the browser to the identity provider's logout, which comes back to the given page
function identityProviderLogout(page) {
  const back = window.location.origin + PACKS_ROOT + '/' + page;
  window.location.href = window.location.origin + PACKS_ROOT + '/oidc-callback?logout=' + encodeURIComponent(back);
}

function switchUser() {
  if (AUTH === 'oidc') {
    // Back to the overview: a new login, maybe as another user
    identityProviderLogout('cluster/');
    return;
  }
  forgetCredentials(function () {
    window.location.href = './';
  });
}

function logOut() {
  if (AUTH === 'oidc') {
    identityProviderLogout('logged-out');
    return;
  }
  forgetCredentials(function () {
    window.location.href = new URL('../logged-out', document.baseURI).href;
  });
}

document.getElementById('switch-user').addEventListener('click', switchUser);
document.getElementById('logout').addEventListener('click', logOut);


// ─── About ──────────────────────────────────────────────────────────────────────
// Versions of the WebUI collection, and of every pack of the menu: the federator answers
// GET api/about, the other packs give their versions in their summary. Compatibility comes from
// packCompatibility(), in words with a sign, never by color alone.

const aboutDialog = document.getElementById('about');
const COMPATIBILITY_SIGNS = {compatible: '\u2713 ', warning: '\u26a0 ', incompatible: '\u2715 '};
const COMPATIBILITY_CLASSES = {compatible: 'has-text-success', warning: 'has-text-warning', incompatible: 'has-text-danger'};

function aboutRow(label, versions, compatibility) {
  const row = element('tr');
  row.appendChild(element('td', null, label));
  for (const value of [versions.version, versions.contract, versions.bluebanquise]) {
    row.appendChild(element('td', null, value === undefined || value === null ? 'unknown' : String(value)));
  }
  row.appendChild(element('td', COMPATIBILITY_CLASSES[compatibility.level], COMPATIBILITY_SIGNS[compatibility.level] + compatibility.text));
  return row;
}

// A read of another cluster (cross-origin, with the login the browser holds for it): silent, or
// asking for the login (login: the Connect button). {ok, status, data}: status 0 when the cluster
// does not answer, or does not allow this WebUI (the browser does not tell which).
async function clusterRead(url, login) {
  let response;
  try {
    // The Connect read waits for the user to fill in the browser's login window
    response = await fetch(url + (login ? '?login=1' : ''), {credentials: 'include', signal: AbortSignal.timeout(login ? 300000 : 10000)});
  } catch (error) {
    return {ok: false, status: 0};
  }
  let data = null;
  try {
    data = await response.json();
  } catch (error) {
    data = null;
  }
  return {ok: response.ok && data !== null, status: response.status, data: data};
}

// ─── other clusters: their state in the cluster list ───────────────────────────
// When the cluster list of the top bar opens, each other cluster is read silently, with the login
// the browser holds for it (each cluster checks its own users and levels, and lists this WebUI in
// bluebanquise_webui_allowed_origins): its state, or "not connected" with a Connect button, which
// makes the reads ask for the login (?login=1): the browser reuses a login it holds for that
// cluster (opened in another tab), or shows its login window once. Every pack read asks, as a
// browser sends a login it holds without being asked only below the path where it was asked.
// Read on opening only: no cross-origin reads on every page load.

// A cluster's state: its most important pack state. Unlike a host, an error of a cluster stands
// out before its maintenance.
const CLUSTER_STATES = ['error', 'maintenance', 'unknown', 'ok'];

// {state: the cluster's state or null, notConnected: a read needs a login, text: in words}
async function readCluster(base, login, range) {
  const packs = await clusterRead(base + 'cluster/api/packs', login);
  if (!packs.ok) {
    const notConnected = packs.status === 401;
    return {state: null, notConnected: notConnected,
            text: notConnected ? 'not connected' : (packs.status === 0 ? 'does not answer, or does not allow this WebUI' : 'error ' + packs.status)};
  }
  const results = await Promise.all(packs.data.packs.map(function (entry) {
    return clusterRead(base + entry.name + '/api/summary', login);
  }));
  const states = [];
  let notConnected = false;
  for (const result of results) {
    if (result.status === 401) {
      notConnected = true;
    } else if (packCompatibility(result.ok ? result.data : null, range).level !== 'incompatible') {
      states.push(isStale(result.data.as_of, result.data.refresh) ? 'unknown' : result.data.cluster.state);
    }
  }
  const state = CLUSTER_STATES.find(function (candidate) {
    return states.includes(candidate);
  }) || null;
  let text = state || (notConnected ? 'not connected' : 'no pack can be read');
  if (state && notConnected) {
    text = state + ', some packs not connected';
  }
  return {state: state, notConnected: notConnected, text: text};
}

async function showClusterState(item, login) {
  const status = item.querySelector('.webui-cluster-status');
  const connect = item.querySelector('.webui-cluster-connect');
  status.dataset.state = 'unknown';
  status.textContent = login ? 'connecting...' : 'reading...';
  const answer = await readCluster(item.dataset.url, login, document.body.dataset.compatibleBluebanquise);
  status.dataset.state = answer.state || 'unknown';
  status.textContent = answer.text;
  connect.classList.toggle('is-hidden', !answer.notConnected);
}

// oidc mode: the other clusters' states need single sign-on across clusters (a later change): the
// list gives links only, and reads nothing
const clusterSwitch = document.getElementById('cluster-switch');
if (clusterSwitch && AUTH === 'oidc') {
  for (const item of clusterSwitch.querySelectorAll('.webui-cluster-item')) {
    const status = item.querySelector('.webui-cluster-status');
    status.dataset.state = 'unknown';
    status.textContent = 'not read';
    status.title = 'You logged in through the identity provider: other clusters can not be read yet (needs single sign-on across clusters). Open the link.';
    status.setAttribute('aria-label', status.title);
    item.querySelector('.webui-cluster-connect').classList.add('is-hidden');
  }
} else if (clusterSwitch) {
  clusterSwitch.addEventListener('toggle', function () {
    if (clusterSwitch.open) {
      for (const item of clusterSwitch.querySelectorAll('.webui-cluster-item')) {
        showClusterState(item, false);
      }
    }
  });
  for (const item of clusterSwitch.querySelectorAll('.webui-cluster-item')) {
    item.querySelector('.webui-cluster-connect').addEventListener('click', function () {
      showClusterState(item, true);
    });
  }
}


// The other clusters, under the packs: each one's federator, then its packs. A cluster the user is
// not connected to is one row, pointing to Connect in the cluster list of the top bar.
async function aboutClusters(clusters, range) {
  const rows = [];
  if (AUTH === 'oidc') {
    // No cross-cluster read with an identity provider login yet
    for (const cluster of clusters) {
      rows.push(aboutRow(cluster.label, {}, {level: 'warning', text: 'not read: needs single sign-on across clusters'}));
    }
    return rows;
  }
  for (const cluster of clusters) {
    const packs = await clusterRead(cluster.url + 'cluster/api/packs', false);
    if (!packs.ok) {
      const reason = packs.status === 401
        ? {level: 'warning', text: 'not connected: use Connect in the cluster list'}
        : {level: 'incompatible', text: packs.status === 0 ? 'does not answer, or does not allow this WebUI' : 'error ' + packs.status};
      rows.push(aboutRow(cluster.label, {}, reason));
      continue;
    }
    rows.push(aboutRow(cluster.label + ': cluster overview', packs.data, packCompatibility(packs.data, range)));
    const summaries = await Promise.all(packs.data.packs.map(function (entry) {
      return clusterRead(cluster.url + entry.name + '/api/summary', false);
    }));
    packs.data.packs.forEach(function (entry, index) {
      const answer = summaries[index];
      const compatibility = answer.status === 401
        ? {level: 'warning', text: 'not connected: use Connect in the cluster list'}
        : packCompatibility(answer.ok ? answer.data : null, range);
      rows.push(aboutRow(cluster.label + ': ' + entry.label, answer.ok ? answer.data : {}, compatibility));
    });
  }
  return rows;
}

async function fillAbout() {
  const range = document.body.dataset.compatibleBluebanquise;
  document.getElementById('about-collection').textContent = document.body.dataset.collectionVersion || 'unknown';
  document.getElementById('about-range').textContent = range || '(no range declared)';
  const table = document.getElementById('about-packs');
  const loading = element('tr');
  const cell = element('td', 'has-text-grey', 'Reading the packs...');
  cell.colSpan = 5;
  loading.appendChild(cell);
  table.replaceChildren(loading);
  const packs = JSON.parse(document.body.dataset.packs || '[]');
  const answers = await Promise.all(packs.map(function (entry) {
    return packRequest(entry.name, entry.name === 'cluster' ? 'api/about' : 'api/summary');
  }));
  table.replaceChildren();
  packs.forEach(function (entry, index) {
    const answer = answers[index];
    const versions = answer.ok ? answer.data : {};
    table.appendChild(aboutRow(entry.label, versions, packCompatibility(answer.ok ? answer.data : null, range)));
  });

  // Other clusters: listed by the federator (GET ../cluster/api/about)
  const federator = answers[packs.findIndex(function (entry) {
    return entry.name === 'cluster';
  })];
  const clusters = federator && federator.ok && Array.isArray(federator.data.clusters) ? federator.data.clusters : [];
  const section = document.getElementById('about-clusters-section');
  section.classList.toggle('is-hidden', clusters.length === 0);
  if (clusters.length > 0) {
    const clusterTable = document.getElementById('about-clusters');
    const reading = element('tr');
    const readingCell = element('td', 'has-text-grey', 'Reading the clusters...');
    readingCell.colSpan = 5;
    reading.appendChild(readingCell);
    clusterTable.replaceChildren(reading);
    clusterTable.replaceChildren(...await aboutClusters(clusters, range));
  }
}

// ─── My access ──────────────────────────────────────────────────────────────────

// Hosts of a scope as written in the inventory: "all hosts", or groups (@name) and nodesets
function scopeText(scope) {
  if (scope === 'all') {
    return 'all hosts';
  }
  const parts = [];
  for (const group of scope.groups || []) {
    parts.push('@' + group);
  }
  for (const nodeset of scope.nodesets || []) {
    parts.push(nodeset);
  }
  return parts.join(', ');
}


async function fillMyAccess() {
  const body = document.getElementById('my-access-body');
  body.replaceChildren(element('p', 'has-text-grey', 'Reading your access...'));
  const answer = await packRequest('cluster', 'api/me');
  if (!answer.ok) {
    body.replaceChildren(element('p', 'has-text-danger', 'Cannot read your access: ' + answer.error));
    return;
  }
  const me = answer.data;
  const parts = [];
  parts.push(element('p', 'mb-2', me.user + ': ' + (me.groups.length > 0 ? 'groups ' + me.groups.join(', ') : 'no group')
    + '; ' + (me.roles.length > 0 ? 'roles ' + me.roles.join(', ') : 'no role') + '.'));
  if (me.permissions.length === 0) {
    parts.push(element('p', '', 'You have no permission: ask an administrator for access.'));
  } else {
    const table = element('table', 'table is-fullwidth is-narrow');
    const head = element('thead');
    const headRow = element('tr');
    headRow.appendChild(element('th', '', 'Permission'));
    headRow.appendChild(element('th', '', 'Hosts'));
    head.appendChild(headRow);
    table.appendChild(head);
    const rows = element('tbody');
    for (const entry of me.permissions) {
      const row = element('tr');
      row.appendChild(element('td', '', entry.permission));
      row.appendChild(element('td', '', entry.hosts === 'all' ? 'all hosts' : entry.hosts));
      rows.appendChild(row);
    }
    table.appendChild(rows);
    const container = element('div', 'table-container');
    container.appendChild(table);
    parts.push(container);
  }
  if (me.bindings.length > 0) {
    parts.push(element('h3', 'title is-6 mt-4 mb-2', 'Given by'));
    const list = element('ul', 'webui-access-list');
    for (const binding of me.bindings) {
      let source = 'your user entry';
      if (binding.group !== null) {
        source = 'group ' + binding.group;
      } else if (binding.client) {
        source = 'client ' + binding.client;
      }
      list.appendChild(element('li', '', binding.role + ' on ' + scopeText(binding.scope) + ', from ' + source
        + (binding.until ? ', until ' + binding.until : '')));
    }
    parts.push(list);
  }
  body.replaceChildren(...parts);
}

const myAccessDialog = document.getElementById('my-access');
document.getElementById('my-access-open').addEventListener('click', function () {
  document.getElementById('user-menu').open = false;
  myAccessDialog.showModal();
  fillMyAccess();
});
document.getElementById('my-access-close').addEventListener('click', function () {
  myAccessDialog.close();
});

document.getElementById('about-open').addEventListener('click', function () {
  document.getElementById('user-menu').open = false;
  aboutDialog.showModal();
  fillAbout();
});
document.getElementById('about-close').addEventListener('click', function () {
  aboutDialog.close();
});


// ─── versions and compatibility ─────────────────────────────────────────────────
// Pure functions (no page access), tested by tests/test_version_compatibility.py in Node.
// A version is dotted numbers ("3.4.1"; a suffix such as "-rc1" is ignored). A range is clauses
// joined by commas, each an operator (>=, >, <=, <, ==) and a version: ">=3.0,<4.0". Missing parts
// count as 0 (3.0 == 3.0.0).

const WEBUI_CONTRACT = 1;

function parseVersion(text) {
  const match = typeof text === 'string' ? text.trim().match(/^\d+(\.\d+)*/) : null;
  return match ? match[0].split('.').map(Number) : null;
}

function compareVersions(a, b) {
  for (let i = 0; i < Math.max(a.length, b.length); i++) {
    const difference = (a[i] || 0) - (b[i] || 0);
    if (difference !== 0) {
      return difference < 0 ? -1 : 1;
    }
  }
  return 0;
}

// true or false, or null when the version or the range cannot be read
function versionInRange(version, range) {
  const parsed = parseVersion(version);
  if (parsed === null || typeof range !== 'string' || range.trim() === '') {
    return null;
  }
  for (const clause of range.split(',')) {
    const match = clause.trim().match(/^(>=|<=|==|>|<)\s*(\d+(?:\.\d+)*)$/);
    if (!match) {
      return null;
    }
    const order = compareVersions(parsed, parseVersion(match[2]));
    const ok = {'>=': order >= 0, '<=': order <= 0, '==': order === 0, '>': order > 0, '<': order < 0}[match[1]];
    if (!ok) {
      return false;
    }
  }
  return true;
}

// Compatibility of a pack with this WebUI, from its summary (null: it does not answer) and the
// declared range: {level: compatible, warning or incompatible, text: the reason in words}. A
// warning does not stop the pack from being used; incompatible does.
function packCompatibility(summary, range) {
  if (summary === null || typeof summary !== 'object') {
    return {level: 'incompatible', text: 'does not answer'};
  }
  if (summary.contract !== WEBUI_CONTRACT) {
    return {level: 'incompatible', text: 'contract ' + summary.contract + ', this WebUI reads contract ' + WEBUI_CONTRACT};
  }
  if (summary.bluebanquise === undefined || summary.bluebanquise === null) {
    return {level: 'warning', text: 'BlueBanquise version unknown (redeploy the pack to record it)'};
  }
  const inRange = versionInRange(summary.bluebanquise, range);
  if (inRange === null) {
    return {level: 'warning', text: 'cannot compare BlueBanquise ' + summary.bluebanquise + ' with the range "' + range + '"'};
  }
  if (!inRange) {
    return {level: 'warning', text: 'BlueBanquise ' + summary.bluebanquise + ' is outside ' + range};
  }
  return {level: 'compatible', text: 'compatible'};
}


// ─── facts of a pack card ───────────────────────────────────────────────────────
// A summary text ("8 ok, 2 error, 1 maintenance") as chips, one per fact: split at ", " outside
// parentheses, so "error (ssh, ssh_check_fs_usage)" stays one fact. A text starting with a label
// ("failed: ssh, ssh_check_fs_usage") is one list under that label: one fact. plain: one line of
// text instead (an error message).

function splitFacts(text) {
  const colon = text.indexOf(': ');
  const comma = text.indexOf(', ');
  if (colon !== -1 && (comma === -1 || colon < comma)) {
    return text.trim() === '' ? [] : [text.trim()];
  }
  const facts = [];
  let depth = 0;
  let current = '';
  for (let i = 0; i < text.length; i++) {
    const character = text[i];
    depth += character === '(' ? 1 : (character === ')' && depth > 0 ? -1 : 0);
    if (depth === 0 && character === ',' && text[i + 1] === ' ') {
      facts.push(current.trim());
      current = '';
      i++;
    } else {
      current += character;
    }
  }
  if (current.trim() !== '') {
    facts.push(current.trim());
  }
  return facts.filter(function (fact) {
    return fact !== '';
  });
}

function showFacts(container, text, plain) {
  container.classList.remove('is-tiles');
  if (!text) {
    container.replaceChildren();
  } else if (plain) {
    container.replaceChildren(element('p', 'webui-facts-plain', text));
  } else {
    container.replaceChildren(...splitFacts(text).map(function (fact) {
      return element('span', 'tag', fact);
    }));
  }
}


// The facts a pack gives as data (summary cluster.facts) as tiles: the number large, its label
// under it, a mark in its state color (none for a neutral fact), a fill bar for a share, the
// number dimmed when zero. Text only through textContent.
function factTile(fact) {
  const tile = element('div', 'webui-fact');
  tile.dataset.state = fact.state || 'neutral';
  const share = typeof fact.total === 'number' && fact.total > 0;
  tile.appendChild(element('span', 'webui-fact-value', share ? fact.value + ' / ' + fact.total : String(fact.value)));
  tile.appendChild(element('span', 'webui-fact-label', fact.label));
  if (fact.value === 0) {
    tile.classList.add('is-zero');
  }
  if (share) {
    tile.classList.add('has-share');
    const bar = element('span', 'webui-fact-bar');
    bar.setAttribute('aria-hidden', 'true');
    const fill = element('span');
    fill.style.width = Math.min(100, Math.round(fact.value * 100 / fact.total)) + '%';
    bar.appendChild(fill);
    tile.appendChild(bar);
  }
  return tile;
}

function showFactTiles(container, facts) {
  container.classList.add('is-tiles');
  container.replaceChildren(...facts.map(factTile));
}


// ─── map squares ────────────────────────────────────────────────────────────────
// The text of a host square (host name and states) as its tooltip and as its name for screen
// readers. A square without a link (viewers) is announced as an image with that name.

function labelTile(tile, text) {
  tile.title = text;
  tile.setAttribute('aria-label', text);
  if (tile.tagName !== 'A') {
    tile.setAttribute('role', 'img');
  }
}


// ─── menu on phones ─────────────────────────────────────────────────────────────
// Under 769 pixels the menu is one row that scrolls sideways (bluebanquise-webui.css): with many
// packs the current one may be off screen. Show it, without moving the page.

const currentPack = document.querySelector('.webui-menu a.is-active');
if (currentPack && window.matchMedia('(max-width: 768px)').matches) {
  currentPack.scrollIntoView({inline: 'nearest', block: 'nearest'});
}
