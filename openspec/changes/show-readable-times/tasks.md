# Tasks

## 1. Shared helper

- [x] 1.1 Add `timeText(value)` and `timeElement(value)` to `bluebanquise-webui.js` (federator copy, then the three others), as in design.md. Verify the duplicated files check passes.
- [x] 1.2 Browser test of the helper (Chromium, fixed `Date.now`, `TZ=Europe/Paris` and `TZ=America/New_York`): epoch number, ISO with offset, Slurm time without offset (not shifted), today versus another day, `<time>` with `datetime` and `title`. Verify all pass.

## 2. Pages

- [ ] 2.1 Supervision `host.html`: probe pass times, event times and maintenance start use `timeElement`, and a `null` exit code shows "did not run". Verify on the demo host `c007`.
- [ ] 2.2 Slurm `index.html`, `host.html` and `job.html`, and operation `index.html`, `host.html` and `job.html`: reason times and job start and end times use `timeElement`. Verify on the demo pages, and that `grep` finds no `toLocaleString()` left for those times.

## 3. Verification

- [ ] 3.1 Run the unit tests and a browser pass over every demo page: no raw ISO string or "null" is visible (page text scanned for `\d{4}-\d{2}-\d{2}T` and `null`). Save screenshots for review. Verify all pass.
