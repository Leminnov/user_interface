# Tasks

## 1. Settings

- [x] 1.1 `webui_base.html` (federator copy, then the three others): the Display button and panel (Theme: System, Light, Dark; State colors: Standard, Colour-blind safe) in place of the moon/sun button, and the early script applying both settings. `bluebanquise-webui.js`: apply and save on change, show the saved choices, close on Escape and outside click. `bluebanquise-webui.css`: panel style. Update `tests/test_webui_layout.py`. Verify the duplicated files check and the unit tests pass.

## 2. Palette

- [ ] 2.1 `bluebanquise-webui.css`: colour-blind values of the `--webui-state-*` variables, row text variables for both palettes, error hatch. Verify the duplicated files check and the unit tests pass.

## 3. Verification

- [ ] 3.1 Browser check with the demo (Chromium; light and dark; 1280 and 390): System follows an emulated system theme change live, on a pack page and on the API explorer; Light and Dark force it and survive a reload; an old saved value works; the palette applies to squares, legends, cards and rows, survives a reload, and error squares are hatched; computed colors meet the ΔE 30 and 3:1 goals and row text 4.5:1 in both palettes; the panel fits in the window at 390px and works with the keyboard (open, choose, Escape). Save screenshots for review. Verify all pass.
