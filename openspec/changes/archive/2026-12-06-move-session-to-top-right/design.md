# Design

## Context

- Every page of every pack extends `webui_base.html`, a duplicated file (same bytes in the four
  packs, checked by `resources/workflow/check_duplicated_files.py`). Today it holds two Bulma
  columns: a left `aside.webui-menu` and a `main.webui-page`. The aside contains, from top to
  bottom: the "BlueBanquise" title, the packs menu (with the current pack's own pages under it),
  a "Session" block (user, level tag, Log out button `#logout`, mode button `#theme-toggle` with
  its `#icon-moon` and `#icon-sun`), and the pack name and version.
- `bluebanquise-webui.css` (also duplicated): on screens wider than 768 px, the menu is 14rem
  wide, `height: 100vh`, `position: sticky; top: 0`. On narrower screens Bulma stacks the columns,
  so the menu comes first. `#notifications` is fixed at `top: 1rem; right: 1rem`, the corner where
  the session will go.
- `bluebanquise-webui.js` (duplicated) finds the controls by id only (`logout`, `theme-toggle`,
  `icon-moon`, `icon-sun`).
- `resources/workflow/webui_demo.py` runs the four real packs with demo data, for browser checks.

## Goals / Non-Goals

**Goals:** the session in the top right corner on every page and every screen width, with no
behavior change and no JavaScript change.

**Non-Goals:**
- A redesign of the menu, the pages or the colors.
- A user dropdown or profile page. The four controls stay directly visible.
- A collapsible "burger" menu on mobile. The stacked layout stays as it is.

## Decisions

- **A full-width top bar above both columns**, written as a plain `<header class="webui-topbar">`
  with flexbox: "BlueBanquise" on the left, the session on the right (`margin-left: auto`). It is
  sticky at the top (`position: sticky; top: 0`, above the page content).
  - Alternative rejected: a bar inside the page column only. On narrow screens the stacked menu
    would come first, so the session would no longer be at the top.
  - Alternative rejected: Bulma's `navbar`. Its mobile behavior hides items behind a burger,
    which needs JavaScript and would hide Log out on a phone.
  - Alternative rejected: Bulma's `level`, which stacks its sides on mobile and would put the
    session under the title.
- **The bar height is a CSS variable** (`--webui-topbar-height: 3.25rem`). The wide-screen menu
  becomes `top: var(--webui-topbar-height); height: calc(100vh - var(--webui-topbar-height))`, and
  `#notifications` moves to `top: calc(var(--webui-topbar-height) + 1rem)`. One value to change if
  the bar grows.
- **Narrow screens:** the bar does not wrap. Only the brand shrinks (with an ellipsis). The
  session keeps its width (`flex: 0 0 auto`), and its user name is capped at 12rem (6rem under
  480 px) and cut with an ellipsis beyond, so the session fits even at 390 px.
  - First implemented with both sides shrinking, weighted toward the brand: a sub-pixel share
    still fell on the session and cut "admin" into "ad…" at 390 px. Found with the screenshots.
  - Checked at 390 px in Chromium, and at 500 px in Firefox (its smallest headless window).
- **Same ids, same order:** the controls keep `id="logout"`, `id="theme-toggle"` and the two icon
  ids, so `bluebanquise-webui.js` keeps working unchanged. The pack name and version stay at the
  bottom of the menu.
- **The brand is plain text, not a link.** A pack may be deployed without the federator, so a
  link to `../cluster/` could be broken. The menu already has the packs.
- **Accessibility:** the bar is a `<header>` holding a `<nav aria-label="Session">` for the
  controls. The buttons keep their `aria-label`s. The tab order becomes: session controls, then
  menu, then page.

## Risks / Trade-offs

- [The four copies drift] → They are edited once and copied, then
  `check_duplicated_files.py` runs (in CI too).
- [Sticky header and sticky menu overlap at some widths] → The menu's `top` and `height` use the
  same variable as the bar. The browser checks scroll a long page at 1280 and 390 px.
- [Long user names] → They are truncated with an ellipsis, and the full name is in the `title`
  attribute.

## Migration Plan

Presentation only: upgrading a pack role deploys the new files. Browsers may keep the old CSS
until reloaded (no cache-busting exists today); this is harmless, as the old CSS only misplaces
the session.
