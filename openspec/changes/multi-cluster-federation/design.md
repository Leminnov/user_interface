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
  `Vary: Origin`. Every other route and origin: no CORS header. OPTIONS is not answered with
  permissions, so non-simple (write) requests never pass. The login check, levels and throttling
  are unchanged and apply to the remote cluster's own users.
- **Login to another cluster:** browsers show no login window for a cross-origin request. A 401
  (or a network error) makes the card offer "Log in to <cluster>", opening the cluster's WebUI in
  a new tab; once logged in there, the browser holds that origin's credentials, and the card
  retries (on focus and every refresh).
- **Spike first (task 1.1), decision gate:** prove in Chromium and Firefox that cached Basic
  credentials of origin B are sent on a credentialed CORS GET from origin A, using the demo on two
  ports. If a browser does not send them, the fallback is decided with the user before going on:
  (a) the federator forwards the user's own `Authorization` header to the listed clusters' read
  routes (server-side, no stored secret, same users needed on every cluster), or (b) cards with
  links only (no remote states).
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

## Risks / Trade-offs

- [Cross-origin reads expose summaries to listed origins' scripts] → Only listed origins, only
  read-only summaries the user may already read on that cluster, with that user's credentials.
- [Browsers may stop sending cached Basic credentials cross-origin] → The spike checks it first;
  fallbacks are named; cards degrade to "Log in" or links.
- [Different users files per cluster] → Each cluster checks its own; a user unknown on a cluster
  sees "Log in to <cluster>".
- [HTTPS mismatches] → Checked at deploy for declared clusters; the card says "blocked by the
  browser" otherwise.
