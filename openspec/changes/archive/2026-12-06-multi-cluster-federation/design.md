# Design

## Context

- Each cluster has a management host serving its WebUI packs under `/webui/<pack>/` (one origin
  per cluster), HTTP Basic login checked by each daemon (`webui_auth.py`, duplicated), its own
  users file and levels.
- The federator holds no data and no secret, and never calls the packs: the browser reads
  `GET ../<pack>/api/summary` with the user's credentials. Packs send no CORS headers today, so a
  page of one cluster cannot read another cluster's API.
- `user-menu-and-about` adds `collection` and `bluebanquise` to the summary, the declared range
  and the compatibility rule, and the About dialog.
- Writes already require JSON (`application/json`, 415 otherwise), so a cross-origin write would
  need a CORS preflight, which packs never grant.

## Goals / Non-Goals

**Goals:** see the state, versions and compatibility of every cluster from one overview, with each
cluster keeping its own login, levels, actions and audit; nothing exposed unless the
administrator lists the origins.

**Non-Goals:** one merged host map or host pages across clusters (each card links to the
cluster's own WebUI); acting on another cluster from this one; single sign-on; a server-side
proxy holding credentials.

## Decisions

- **Browser reads, CORS on the remote side.** The overview fetches each declared cluster's
  `GET <url>cluster/api/packs`, then each pack's `GET <url><pack>/api/summary`, with
  `credentials: 'include'`. These are simple GET requests (no custom header), so no preflight.
- **What packs allow** (`webui_auth.py`): when the request's `Origin` is in
  `bluebanquise_webui_allowed_origins` (exact scheme://host[:port], no wildcard) and the route is
  in a fixed read-only list (`get_summary` of every pack, `get_packs` of the federator), the answer
  carries `Access-Control-Allow-Origin: <origin>`, `Access-Control-Allow-Credentials: true` and
  `Vary: Origin`; its 401 carries the `WWW-Authenticate` challenge only when the query asks for it
  (`login=1`), see the spike results. Every other route and origin: no CORS header, unchanged 401. OPTIONS is not answered with
  permissions, so non-simple (write) requests never pass. The login check, levels and throttling
  are unchanged and apply to the remote cluster's own users.
- **Connect asks on every pack read** (found in task 3.1): a browser sends a login it holds
  without being asked only for paths below the one where it was asked. A login made in B's own
  WebUI (`/webui/cluster/`) lets A's silent read of `cluster/api/packs` through, but not
  `/webui/slurm/api/summary`. So Connect asks the login on the pack list and on every pack
  summary; only the first can open a window, the others reuse the login the browser then holds
  for the realm. A pack summary answering 401 shows "not connected" and brings Connect back.
- **Connect to another cluster** (chosen after the spike): browsers send a remembered login on a
  cross-origin read only after a challenge, and a challenge with no usable login opens a login
  window. So reads are silent (401 without challenge: the card shows Connect), and the card's
  Connect button makes one read with `?login=1` to that cluster's federator (`GET api/packs`): the
  browser reuses a login it holds for the cluster (B's own tab: Chromium, Firefox on the same
  site), or shows one login window (Firefox across sites, or no login yet). The realm is shared by
  all packs of a cluster, so one login covers them; later silent reads carry it until the browser
  is closed. Nothing is remembered by the WebUI: after a browser restart the card offers Connect
  again, never a window unasked.
- **Spike first (task 1.1), decision gate:** done; results below. The design as first written
  did not work; the user chose the Connect action over the fallbacks (federator forwarding the
  user's login, or links only).
- **Federator `GET api/packs`** (viewer level): `{"contract": 1, "packs": [{"name", "label"}]}`,
  from `bluebanquise_webui_packs`, described in its OpenAPI file.
- **Declared clusters:** `bluebanquise_webui_clusters: [{name, label, url}]` in the federator
  settings; `url` is the cluster's WebUI base (`https://mgmt2.example/webui/`). The role refuses an
  `http://` URL when this WebUI is HTTPS only (the browser would block it as mixed content).
- **Cards and compatibility:** a Clusters section after the local pack cards: per cluster the
  overall state (most important state of its compatible packs, with the overview's state rules),
  one line per pack (state, version, BlueBanquise, compatibility in words), a link to open it. The
  About dialog gets a Clusters section with the same versions.
- **Demo:** `webui_demo.py --port 8180` and a second instance on 8181 with different demo
  versions, each listing the other as allowed origin and declared cluster.

## Spike results (task 1.1)

Two demo instances, A (`127.0.0.1:8190`) and B (`8191`), a blank page C (`8192`, an origin B does
not list), and a throwaway CORS layer on B granting A read access to `GET .../api/summary` only.
B reached as `127.0.0.1:8191` (same site as A) and as `localhost:8191` (cross site). Chromium
(Playwright, headless) and Firefox (Selenium, headless). Logins made with an XMLHttpRequest
carrying a user and password on the cluster's own page, the mechanism the WebUI's log out uses.
Plain HTTP only.

- **The design as written does not work.** Neither browser sends the login it keeps for B on a
  cross-origin read unless B challenges (401 with `WWW-Authenticate`). Without the challenge, the
  read after logging in to B in its own tab still arrives without a login: 401, in both browsers,
  same site and cross site.
- **With a challenge on every cross-origin 401**, a browser that has no usable login for B opens
  a login window for B on A's page (Firefox adds: "Your login information will be shared with
  127.0.0.1:8191, not the website you are currently visiting"); headless Chromium waits for it, and
  the pending window blocks the following reads to B. Polling clusters at every refresh would pop
  windows unasked.
- **Challenge on request works everywhere.** B challenges only when the read asks for it
  (`?login=1`), otherwise answers 401 without the challenge:
  - silent reads (not logged in, or logged in only in B's tab): 401, no window;
  - the "connect" read (`?login=1`): Chromium (same and cross site) and Firefox (same site) reuse
    the login of B's tab without any window, 200; later silent reads are 200 too (the browser now
    sends the login), until the browser is closed;
  - Firefox cross site: a login window for B on A's page (Firefox partitions remembered logins by
    top-level site, so B's own tab does not count); once filled in, reads work.
- **Writes stay blocked**, in every mode: a JSON write needs a preflight, never granted (B saw
  only the OPTIONS); a "simple" text/plain POST does reach B, with B's login after a challenge,
  and is refused by the JSON-only rule (415): c001 never went into maintenance. That request is
  possible from any website today; the JSON-only rule is what stops it and must stay.
- **Unlisted origin:** the read reaches B (authenticated after a challenge) but the page cannot
  read the answer (no permission header).

Decision gate: the design needs a change before going on (challenge on request, and a Connect
action on each cluster card), or one of the fallbacks. Asked to the user.

## As implemented

- `webui_auth.py` (duplicated): `CROSS_ORIGIN_ROUTES` (`get_summary`, `get_packs`), origins read
  and validated at start (a wrong entry is logged and left out), an `after_request` hook adding the
  permission headers (also on 401) and `Vary: Origin`, and the 401 without challenge unless
  `login=1`. 17 unit tests, including writes, preflights, unlisted and look-alike origins.
- The federator's `GET /api/packs` (pack list and versions) and `GET /api/about` (now with the
  clusters) are described in its OpenAPI file; the `login` parameter is described on every summary.
- Cards: error ranks before maintenance for a whole cluster; a warning shared by the whole cluster
  (one BlueBanquise version) is shown once, in the versions line, not on every pack line.
- Demo: `--peer` and `--bluebanquise-version` run two clusters locally.
- Final checks: Chromium 16/16 on the cards (not connected without any window, logged in to the
  other WebUI only, Connect, silent reads, cluster stopped, WCAG AA light and dark) and Firefox
  across sites (no window unasked, Connect asks the login; typing in that window cannot be
  scripted, the card filling in afterwards is checked in Chromium); writes from the other cluster
  blocked against the real code (JSON: no preflight permission; text/plain: refused, c001
  unchanged); every text at WCAG AA in light, dark and the four dark styles; earlier checks and
  both test suites pass. Plain HTTP only: HTTPS between clusters is not tested here.

## Risks / Trade-offs

- [Cross-origin reads expose summaries to listed origins' scripts] → Only listed origins, only
  read-only summaries the user may already read on that cluster, with that user's credentials.
- [Browsers may stop sending cached Basic credentials cross-origin] → The spike checks it first;
  fallbacks are named; cards degrade to "Log in" or links.
- [Different users files per cluster] → Each cluster checks its own; a user unknown on a cluster
  sees "Log in to <cluster>".
- [HTTPS mismatches] → Checked at deploy for declared clusters; the card says "blocked by the
  browser" otherwise.
