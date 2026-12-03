---
name: scratchpad-tmp-cleaner
description: macOS deletes scratchpad files older than ~3 days at night (/private/tmp); touch long-lived bench files or rebuild them
metadata:
  node_type: memory
  type: project
  originSessionId: 25ec9281-8a1f-4703-8a46-1d0b43b08c24
  modified: 2026-12-02T23:55:29.154Z
---

The session scratchpad lives under `/private/tmp`, and macOS's nightly cleanup deletes files whose date is older than about three days. On 2026-12-02 at 00:17 it emptied `scratchpad/outils/` (capture tool, byte-range server) and `cine3d/outils/`; on 2026-12-03 at 00:00 it removed the test site's `demo.html`, `v1/construire.py` and `zones.sh`, and the zone check failed with "PAS ATTEINT" on every step (page 404).

**Why:** bench pages and tools made on 27-28/11 for the 3D cinema were reused days later; copies made by `cp -R` the day before survived, the originals did not.

**How to apply:** before reusing an old bench, check that its files still exist; after setting one up, `find <dirs> -type f ! -newermt <date> -exec touch {} +` to refresh dates; keep a second copy of anything hard to rebuild. The lot 2 bench tools are now in `scratchpad/lot2/outils/` (serveur_plages.py, jury.mjs, pilote.mjs, analyse.py, scenarios). See [[headless-webgl-capture]] and [[scratch-demo-build]].
