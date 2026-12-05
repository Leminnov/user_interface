# Design

## Context

- `webui_demo.py` writes, at start: `slurm/state.yml` (`as_of`), `operation/power.yml` (`as_of`
  per host), and `supervision/hosts/<host>/probes.yml` (`started`, `finished`). Pages call data
  old after three refresh periods: Slurm 30 s, operation 60 s, supervision 1800 s.
- In the demo, the API daemons write only requests and jobs (`requests/`, `jobs/`), supervision
  `events.yml` and `maintenance.yml`, and the WebUI users. No daemon writes `state.yml`,
  `power.yml` or `probes.yml`: no probe daemon or worker runs.

## Goals / Non-Goals

**Goals:** states shown in color for as long as the demo runs, with no interference with what
users do.

**Non-Goals:** simulating workers (jobs that end, states that change).

## Decisions

- **One daemon thread** in `webui_demo.py`, started after the data is written (unless
  `--frozen`), wakes every 10 seconds:
  - `slurm/state.yml`: `as_of` = now (limit 90 s);
  - `operation/power.yml`: each host's `as_of` = now (limit 180 s);
  - `supervision/hosts/*/probes.yml`: `started` and `finished` moved to now minus 10 s, at most
    every 5 minutes (limit 90 min, and "Last probe" stays recent).
- **Only timestamps change**, by read-modify-write of these three kinds of files, which no demo
  daemon writes. User actions live in other files (`events.yml`, `maintenance.yml`, jobs), so
  they are never touched.
- **Atomic writes:** a temporary file in the same folder, then `os.replace()`, as the daemons
  do. A page never reads a half-written file.
- **Testable:** the refresh is a function, `refresh_data(folder, now)`, called by the thread. Unit
  tests call it directly with a fixed `now`.

## Risks / Trade-offs

- [A thread writing files every 10 s] → The files are a few KB, in a temporary folder.
- [Ctrl+C while the thread writes] → The thread is a daemon thread, and the temporary data is
  removed at exit as today.
