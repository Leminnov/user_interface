# Proposal

## Why

With several clusters declared (`multi-cluster-federation`), going to another cluster means
scrolling to its card on the overview. Every page should offer the cluster list where the other
global controls are: in the top bar, next to the Display button.

## What Changes

- A cluster button in the top bar of every page of every pack, next to Display, when other
  clusters are declared. It shows this cluster's name and opens a list: this cluster (marked as the
  current one) and every other cluster, each a link to that cluster's overview, in the same tab.
- `bluebanquise_webui_cluster_label`: the name of this cluster (default "This cluster").
- `bluebanquise_webui_clusters` becomes shared by all packs (every page needs the list), like
  `bluebanquise_webui_packs`.
- The cluster cards of the overview stay: they show each cluster's state, the list does not.

## Capabilities

### New Capabilities
- `webui-cluster-switcher`: the cluster list of the top bar.

### Modified Capabilities
<!-- None -->

## Impact

- Duplicated files (all packs): `webui_base.html`, `bluebanquise-webui.css` (the shared popover
  behavior already covers the new menu).
- Every pack: settings template (`clusters`, `cluster_label`) and the page values of its daemon.
- Tests: layout (the list, its links, absent without clusters); browser check on the two-cluster
  demo (desktop and phone, keyboard, WCAG AA).
