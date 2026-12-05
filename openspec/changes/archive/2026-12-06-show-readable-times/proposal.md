# Proposal

## Why

The WebUI shows times in three different ways. Supervision shows raw ISO strings
(`2026-12-05T19:02:23+01:00 -> 2026-12-05T19:02:33+01:00`, event times, "In maintenance since
2026-…"). Slurm shows its reason time as Slurm writes it (`2026-12-05T10:00:00`). Job lists use the
browser's `toLocaleString()`, and data ages use "8 min ago". Operators must parse ISO strings to
know whether something happened a minute or a day ago. Probe results also show `exit code null`
for a probe that did not run.

## What Changes

- One shared JavaScript helper, `timeText()`, used by every page. It shows a time in the
  browser's local time, short when recent ("19:02"), with the date when older ("5 Dec 09:12"),
  followed by its age ("8 min ago"). The full timestamp is in the tooltip, in a `<time>` element.
- Supervision: probe pass times, event times and maintenance start use it.
- Slurm: reason times and job times use it. Job times in operation use it too.
- A probe that did not run shows "did not run" instead of `exit code null`.

## Capabilities

### New Capabilities
- `webui-time-display`: how the WebUI shows times and ages, the same in every pack.

### Modified Capabilities
<!-- None -->

## Impact

- Duplicated `bluebanquise-webui.js` (all packs): the new helper, next to `ageText()`.
- Templates: supervision `host.html`; slurm `index.html`, `host.html` and `job.html`; operation
  `index.html`, `host.html` and `job.html`.
- No API change: the APIs keep returning epoch seconds and ISO strings.
