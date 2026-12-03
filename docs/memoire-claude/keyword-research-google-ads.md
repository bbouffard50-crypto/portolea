---
name: keyword-research-google-ads
description: "Keyword volumes come from the founder's Google Ads Keyword Planner (signed in, built-in browser); Google Trends is useless for this niche"
metadata:
  node_type: memory
  type: reference
  originSessionId: 84758dae-13ee-4b6d-bd91-a8e8068fc2d5
  modified: 2026-11-27T22:33:57.734Z
---

The founder's Google Ads account (432-068-9032) is signed in in the built-in browser: ads.google.com/aw/keywordplanner/home → « Obtenir le volume de recherche et les prévisions », paste a comma list, then change the location (default France) in the plan. Rows are virtualised: scroll every scrollable element and collect `[role=row]` text. Each run leaves a « Brouillon » plan (free). Results of 27/11/2026 are in `docs/SEO.md` (D084).

Google Trends: too little data on nautical terms, charts don't render while the pane is hidden, and calling its internal API from the page was refused by the permission classifier. Don't use it again for this.

Shell gotcha found the same day: `until ! pgrep -f "traduire.py"; do sleep; done` matches its own command line and never ends; wait on the PID instead (`while kill -0 $P`). See [[site-tests-run]].
