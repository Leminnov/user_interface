# Tasks

## 1. Feasibility

- [x] 1.1 Spike with two demo instances (ports 8180 and 8181) and a throwaway CORS header: after logging in to 8181 in one tab, a page of 8180 reads 8181's summary with `credentials: 'include'`, in Chromium and Firefox; a write from 8180 to 8181 is blocked; an unlisted origin cannot read. Record the results in design.md. Decision gate: if a browser does not send the credentials, stop and choose the fallback with the user.

## 2. Cross-origin reads

- [x] 2.1 `webui_auth.py` (federator copy, then the three others): CORS answers for listed origins and the read-only route list, their 401 without challenge unless `login=1`; `bluebanquise_webui_allowed_origins` in every pack's settings (default empty). Unit tests: listed origin on a summary (granted, 401 with and without `login=1`), unlisted origin, write route, OPTIONS, no origin listed. Verify the duplicated files check and unit tests pass.
- [x] 2.2 Federator `GET api/packs` and its OpenAPI description. Verify OpenAPI answer validation and coverage pass.

## 3. Clusters on the overview

- [x] 3.1 `bluebanquise_webui_clusters` in the federator settings (HTTPS check); the Clusters section: cards, states, versions, compatibility, Connect button and Open link, silent reads at every refresh. Verify in the two-instance demo: connected, not connected (no login window), stopped, older version.
- [x] 3.2 About: a Clusters section with each cluster's packs and versions. Verify in the demo.

## 4. Demo, docs and verification

- [x] 4.1 `webui_demo.py`: a `--peer` option to run two instances that declare each other; README sections (several clusters, allowed origins, HTTPS). Verify the demo tests pass.
- [x] 4.2 Browser check (Chromium and Firefox, light and dark): cards in every case above; a write from another origin blocked; every text at WCAG AA. Save screenshots for review. Verify all pass.
