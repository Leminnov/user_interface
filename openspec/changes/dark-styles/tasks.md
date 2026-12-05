# Tasks

## 1. Common contrast fixes

- [x] 1.1 `bluebanquise-webui.css` (federator copy, then the three others): grey helper texts and the menu label on the theme's weak text color, colored texts on the "on scheme" colors, readable selected small link buttons. Verify with the measurement script: zero texts under WCAG AA in light and default dark; the duplicated files check and unit tests pass.

## 2. Dark styles

- [ ] 2.1 `webui_base.html`: the "Dark style" fieldset (Default, Catppuccin Mocha, GitHub Dark, Nord, Dracula) and the early script setting `data-dark-style` while dark. `bluebanquise-webui.js`: apply on style, theme and system changes, save, show the saved choice. Update `tests/test_webui_layout.py`. Verify the duplicated files check and unit tests pass.
- [ ] 2.2 `bluebanquise-webui.css`: one block of variables per style, with palette credits. Verify with the measurement script: zero texts under WCAG AA in each style.

## 3. Verification

- [ ] 3.1 Browser check with the demo (Chromium): each style applies with Theme Dark and with System while the system is dark, not in light mode, survives a reload, follows a live system change; light and every style at zero texts under AA (pages and API explorer); the panel fits at 390px. Save screenshots of each style for review. Verify all pass.
