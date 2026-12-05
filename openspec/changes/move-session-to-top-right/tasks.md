# Tasks

Every edit to `webui_base.html` and `bluebanquise-webui.css` is made in the federator copy, then
copied to the three other packs. Verify with `python3 resources/workflow/check_duplicated_files.py`
after each group.

## 1. Layout

- [ ] 1.1 In `webui_base.html`, add the `<header class="webui-topbar">` above the columns: "BlueBanquise" on the left, and on the right a `<nav aria-label="Session">` with the user name (`title` = full name), the level tag, the mode button and the Log out button, keeping their ids. Remove the title and the Session block from the left menu, and keep the packs menu and the pack version there. Verify that the four copies are identical (duplicated files check) and `bluebanquise-webui.js` is unchanged.
- [ ] 1.2 In `bluebanquise-webui.css`, add `--webui-topbar-height`, the sticky full-width bar (flex, no wrap, user name ellipsis, brand shrinks first), the wide-screen menu offset (`top` and `height` from the variable), and `#notifications` below the bar. Verify the duplicated files check and that the page renders in the demo (`python3 resources/workflow/webui_demo.py`).

## 2. Tests

- [ ] 2.1 Add `tests/test_webui_layout.py`: render a page of each pack (federator overview, supervision, slurm, operation). Check that the user name, level, `#theme-toggle` and `#logout` are inside `header.webui-topbar`, that none of them is inside `aside.webui-menu`, that the menu still lists the packs and the pack version, and that each id appears once. Verify the full suite passes on Python 3.9 and 3.13.

## 3. Browser checks

- [ ] 3.1 With the demo launcher, in Chromium and Firefox, at 1280×800 and at 390×844: the session controls' box is in the top right corner of the window, at the right end of the bar, with nothing overflowing horizontally; after scrolling a long page the bar and Log out are still visible; a notification appears below the bar without covering Log out. Save a screenshot at each width for review.
- [ ] 3.2 In the same browsers: Log out from the top bar, then opening another pack asks for a login; the mode button switches the mode and the choice survives a reload. Verify both pass.

## 4. Documentation

- [ ] 4.1 Update `collections/management/README.md` (Log out "in the left menu" becomes "in the top right corner") and the supervision README (moon/sun button "left menu"), then grep the READMEs for other mentions of these controls in the left menu. Verify no stale mention remains.

## Workflow follow-up

- Archive the change once implemented and verified.
