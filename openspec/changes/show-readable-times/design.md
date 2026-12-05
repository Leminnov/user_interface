# Design

## Context

- Time sources: epoch seconds (job `started` and `ended`, `as_of`), ISO strings with an offset
  (supervision `common.now()`: `2026-11-05T10:15:00+01:00`), and Slurm's `reason_time` without
  an offset (`2026-12-05T10:00:00`, the management host's local time).
- `ageText(asOf)` in the duplicated `bluebanquise-webui.js` already gives "8 min ago" from epoch
  seconds. `element(tag, classes, text)` builds elements safely, with `textContent` only.
- Pages insert data with `textContent` only, never as HTML. The new helper must keep that.

## Goals / Non-Goals

**Goals:** one helper, same output in every pack, no new library.

**Non-Goals:** a time zone setting, server-side formatting, or changing the API formats.

## Decisions

- **`timeElement(value)` returns a `<time>` element** built with `document.createElement` and
  `textContent`, never HTML. `timeText(value)` returns the visible text. `value` is epoch
  seconds (number) or an ISO string.
  - With an offset or a number: converted to the browser's local time with `Intl.DateTimeFormat`
    (browser language, `hour: '2-digit', minute: '2-digit'`, plus `day: 'numeric', month: 'short'`
    when not today), then ` (<ageText>)`.
  - Without an offset (Slurm): the date and time parts are taken as written and formatted the
    same way, with no conversion. The age is computed as if it were the browser's local time, and
    this is said in the tooltip ("time of the management host").
  - `datetime` and `title` hold the original value (ISO), or the ISO form of epoch seconds.
- **`ageText` stays as it is.** `timeText` reuses it, so ages read the same everywhere.
- **"did not run":** in supervision `host.html`, a result whose `exit_code` is `null` gets
  "did not run" instead of "exit code null". The stderr shown below it already says why.
- **Tests:** the helper is plain JavaScript in the browser, so it is tested in Chromium with a
  fixed clock (`Date.now` stubbed in the page). The tests cover an epoch number, an ISO string
  with an offset, a time without an offset (no shift under `TZ=America/New_York`), today versus
  another day, and that the result is a `<time>` with `datetime` and `title`.

## Risks / Trade-offs

- [The browser language changes the format (12 or 24 hours)] → This is intended: operators read
  their own locale.
- [Slurm times are not real instants] → They are shown as written, and the tooltip says so.
