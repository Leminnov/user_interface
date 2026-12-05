# Tasks

## 1. Refresh

- [x] 1.1 In `webui_demo.py`, add `refresh_data(folder, now)` (timestamps only, atomic writes) and a daemon thread calling it every 10 seconds, plus the `--frozen` option. Verify `flake8` passes.
- [x] 1.2 Tests in `tests/test_webui_demo.py`: after `refresh_data` with a later `now`, `as_of` and probe times are updated, states are unchanged, and a maintenance started through the API and a note survive the refresh. Verify the tests pass.

## 2. Verification and docs

- [ ] 2.1 Run the demo for 5 minutes (frozen and not): the Slurm and operation `api/summary` answers have a recent `as_of` without `--frozen`, and old data with `--frozen`; the overview screenshot shows the states in color. Update the "Local demo" README section (`--frozen`). Verify all pass.
