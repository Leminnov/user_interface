# Tasks

## 1. Templates

- [ ] 1.1 Supervision `host.html`: `is-light` becomes `is-soft` on the maintenance and error notifications and the Stop maintenance button; the unknown state class uses a plain tag. Verify the unit tests pass.
- [ ] 1.2 Slurm and operation `host.html`: the unknown and old-data tags (static and set by the page scripts) become plain tags, and colored state tags use `is-soft` where they used `is-light`. Verify `grep -rn "is-light" collections/management/roles/*/files/webui` finds nothing, and the unit tests pass.

## 2. Verification

- [ ] 2.1 Browser contrast check with the demo, Chromium, light and dark scheme, on the host pages that show every state (supervision `c007` and `c004`, slurm `c004` and `c005`, operation `c001`, `gpu02` and `login1`): every `.notification`, `.tag` and colored `.button` has a text contrast of at least 4.5:1. Save light and dark screenshots before and after for review. Verify all pass.
