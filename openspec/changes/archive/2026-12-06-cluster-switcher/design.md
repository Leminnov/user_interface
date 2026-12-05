# Design

## Context

- The top bar holds the logo, then the session: Display panel and user menu, both
  `<details class="webui-popover">` sharing one behavior (one open at a time, Escape and outside
  click close them).
- Other clusters are `bluebanquise_webui_clusters` (`name`, `label`, `url`, the WebUI base), in the
  federator settings only.

## Goals / Non-Goals

**Goals:** this cluster's name always visible when there are several; one click to another
cluster from any page; the same look and keyboard behavior as the other top-bar menus.

**Non-Goals:** the clusters' states in the list (the overview cards show them); switching inside
one page without leaving it.

## Decisions

- **Every pack knows the list:** `bluebanquise_webui_clusters` and `bluebanquise_webui_cluster_label`
  are written into every pack's settings (shared inventory variables, read with `default`), and
  every daemon gives them to the pages. Rendered by the server: no request at page load.
- **Markup:** a third `<details class="webui-popover">` before Display: a summary button with a
  server icon, the cluster name (cut with an ellipsis) and a chevron; a panel with a list of links,
  this cluster first with `aria-current="page"`, then the others (`<url>cluster/`, same tab).
- **Phone:** under 480px the button shows the icon only (the name stays in its accessible name and
  in the panel).
- **Default name:** "This cluster", until the administrator sets `bluebanquise_webui_cluster_label`.

## As implemented

- The base template's list is `webui_clusters` (the overview already uses `clusters` for its
  cards).
- On phones (under 480px), every top-bar panel is placed under the top bar at the right edge of
  the window: the cluster list, right-aligned to its button further left, started 15px outside.
- Checked in Chromium (29/29: light and dark, 1280 and 390): place before Display and the user
  menu, name shown or icon only, the list and its current cluster, going to the peer in the same
  tab (where it is the current cluster), keyboard, one menu at a time, no page wider than the
  window, every text at WCAG AA with the list open. Phone layout, display settings (32/32) and
  session (15/15) checks still pass.

## Risks / Trade-offs

- [Another button in the top bar] → Shown only with other clusters declared; icon-only on phones.
