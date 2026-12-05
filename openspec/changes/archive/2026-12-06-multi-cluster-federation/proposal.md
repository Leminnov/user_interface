# Proposal

## Why

Sites often run several clusters, each with its own management host, BlueBanquise deployment and
WebUI packs, and not always the same BlueBanquise version. Today each cluster's WebUI shows only
itself: an operator opens one overview per cluster, and nothing says whether the clusters' WebUI
packs and BlueBanquise versions work together.

## What Changes

- The cluster overview can list **other clusters**, declared by the administrator (name, label,
  WebUI address). Each gets a card on the overview: its overall state, its packs' states, its
  versions and compatibility, and a link that opens that cluster's own WebUI.
- The **browser reads the other clusters directly**, as it already reads the local packs: the
  federator still holds no secret and calls nothing. Each cluster checks its own users and levels.
  A cluster the user is not connected to shows a Connect button: the browser then reuses a login
  it holds for that cluster or asks for it once, and the card fills in. No login window ever
  appears unasked (decided after the browser spike).
- Packs **allow cross-origin reads** only from the WebUI addresses the administrator lists, and
  only for read-only summary routes. Every write stays on each cluster's own pages. Nothing is
  allowed by default.
- The federator gains a small read route listing its packs, so another cluster's overview knows
  what to read.
- **Compatibility per cluster:** the rule of `user-menu-and-about` (same contract, BlueBanquise
  core version in the declared range) applied to every pack of every cluster. An incompatible pack
  or cluster is shown as such and not used for states; a warning is shown but its data is used.
  The About dialog lists every cluster with its versions.
- A first task proves, in Chromium and Firefox, that browsers send a cluster's saved login on
  these cross-origin reads; the design names the fallback if they do not.

## Capabilities

### New Capabilities
- `webui-multi-cluster`: declared clusters, cross-origin read access, cluster cards, per-cluster
  compatibility, login to other clusters.

### Modified Capabilities
<!-- webui-login-protection: unchanged checks; cross-origin answers are an addition described in
     webui-multi-cluster. -->

## Impact

- Depends on `user-menu-and-about` (versions in the summary, compatibility rule, About dialog).
- Duplicated `webui_auth.py` (CORS answers for listed origins and allowed routes), each pack's
  settings (`bluebanquise_webui_allowed_origins`).
- Federator: `bluebanquise_webui_clusters` setting, `GET api/packs` route and its OpenAPI
  description, the Clusters section of the overview, About.
- Demo: two instances on two ports (two origins) to show and test it locally.
- Docs: federator README (setting up several clusters, HTTPS on all of them).
