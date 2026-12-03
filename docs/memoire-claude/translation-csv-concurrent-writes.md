---
name: translation-csv-concurrent-writes
description: Two sessions running etl/traduire.py (or build.py --auto) at once corrupt data/traductions/<lg>.csv; check pgrep first; repair recipe
metadata:
  node_type: memory
  type: project
  originSessionId: 84758dae-13ee-4b6d-bd91-a8e8068fc2d5
  modified: 2026-12-02T21:36:55.344Z
---

`i18n.ecrire` rewrites the whole language CSV after each batch. On 2026-12-02 my German pass and another session's run (commit 4ad90c7, « Qui sommes-nous ») wrote `de.csv` at the same time: one line cut mid-UTF-8 (UnicodeDecodeError, the run died) and 15 lines merged into rows of 7–10 columns that still decoded.

**Why:** shared checkout, several sessions translate their own lots; nothing locks the CSV.

**How to apply:** before any translation or build with auto-translation, `pgrep -fl "Python.*(etl/traduire|site/build)"` and tell linked sessions you are translating. Repair: keep rows with 5 columns whose key equals `i18n.empreinte(source)`, take damaged keys back from `git show HEAD:<file>`, add HEAD keys gone missing, write with `csv.writer` sorted by key (CRLF like the original); the few lost rows are simply retranslated. Check every language with a column-count scan, not only a UTF-8 decode. See [[shared-checkout-commit]] and [[claude-cli-bundled-not-logged-in]].
