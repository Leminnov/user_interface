# Tasks

## 1. Button styles

- [x] 1.1 Operation `index.html` and `host.html`: On becomes `button`, Off and Reset become `button is-danger is-outlined`. Slurm `index.html` and `host.html`: Drain becomes `button is-danger is-outlined`, Resume becomes `button`. Supervision `host.html`: Probe now `button is-link`, the other actions `button`. Verify with `grep` that no `is-success`, `is-warning`, `is-primary` or `is-light` action button is left in these templates, and that the unit tests pass.

## 2. Availability

- [x] 2.1 Supervision `host.html`: when the host state is rendered, disable Acknowledge error (no error to acknowledge), Start maintenance (already in maintenance) and Stop maintenance (not in maintenance), with a `title` giving the reason; enable them otherwise or while the state is unknown. Verify on the demo: `c007` (latched, not in maintenance), `c004` (in maintenance) and `c001` (nothing latched).

## 3. Verification

- [x] 3.1 Browser check with the demo (Chromium, light and dark): the classes and disabled states match the spec on the pages above; on `c001`, Start maintenance, then after the refresh Start is disabled and Stop enabled; Off, Reset and Drain still ask for confirmation. Save screenshots for review. Verify all pass.
