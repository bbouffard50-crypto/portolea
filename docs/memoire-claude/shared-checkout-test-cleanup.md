---
name: shared-checkout-test-cleanup
description: Nootic checkout is edited by parallel sessions and the founder; never delete whole data files when cleaning up test data
metadata:
  node_type: memory
  type: feedback
  originSessionId: 4c04a057-c80c-4deb-9263-d4d9d6b64c11
  modified: 2026-11-26T00:20:43.424Z
---

When testing the Nootic admin (localhost:8003) against real files, clean up test data entry by entry, never by deleting or restoring whole files such as `data/admin/corrections.json`, `data/review/*.csv` or `site/contenu/*-escales.json`.

**Why:** on 2026-11-22 another session or the founder added a real correction (Le Marin position) to `data/admin/corrections.json` while I was testing; deleting the file for cleanup removed it, and I had to restore it from the printed content. Other sessions (D016 attributes) work in the same checkout at the same time.

Same trap on 2026-11-26: a unit test called `traiter_file`, whose save step defaulted to the real `site/contenu/modeles-bateaux.json`, and overwrote the 72-model catalogue with 6 test models (rebuilt from the research JSON in the scratchpad).

**How to apply:** prefer tests with patched temp paths, and give every function that writes a data file an explicit path argument that tests always pass; write data files append-only (merge new entries) rather than rewriting them; for browser tests, note which keys you add and remove only those keys afterwards, then re-read the file to confirm others' entries are intact. See [[admin-locale]].
