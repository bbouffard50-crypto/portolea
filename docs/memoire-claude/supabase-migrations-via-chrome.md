---
name: supabase-migrations-via-chrome
description: "The founder wants Claude to run the SQL migrations in Supabase itself, through Claude in Chrome; recipe and the one yes still needed"
metadata:
  node_type: memory
  type: feedback
  originSessionId: b8fc0f0e-72c2-4b79-9d1b-22037148d538
  modified: 2026-11-26T19:31:16.791Z
---

The founder (2026-11-26): « fais systématiquement les exec dans Supabase sans moi via mon browser Chrome ». Never hand a migration over to him to run: run it yourself in the Supabase SQL editor of his Chrome, where he is signed in (project ref `muvjxqazvslluhgzyiwm`, shown as « nootic », branch main = production).

**Why:** he does not want to copy SQL by hand any more; migrations 006 to 012 were run by him, 013 by Claude on 26/11.

**How to apply:** a run changes the production database, so it still needs his yes in the turn: ask once, bundled with the commit (« Je commite et j'exécute la migration 0xx ? »), so a single click covers both (see [[ask-before-production]]). Recipe that worked for 013: Claude in Chrome, new tab on `https://supabase.com/dashboard/project/muvjxqazvslluhgzyiwm/sql/new`; set the text with `window.monaco.editor.getEditors()[0].setValue(sql)` (typing makes Monaco add brackets and quotes) and compare its SHA-256 with the committed file; click Run (top right) and read « Success. No rows returned »; check with a read-only query (`information_schema.columns`, `column_privileges`, `pg_proc.prosrc`, `has_function_privilege`); leave the tab open, since closing it with unsaved edits may raise a dialog that blocks the extension. Then add « Exécutée le … » to `docs/SUPABASE.md` and commit « Migration 0xx exécutée le … ». Never type credentials: if a sign-in page shows, stop and ask him to sign in.

005 and 016 (27/11/2026): pass the file as `json.dumps(text)` straight into the setValue call, the SHA-256 matched first time for 8 KB files. A migration whose functions contain `UPDATE … SET` without `WHERE` (single-row table) makes Supabase show « Potential issue detected » before running: click « Run query » (a page dialog, not a browser one). Wide result rows are virtualised: return checks as `k, v` rows (`union all`) to read them with get_page_text. Before writing SQL, test it on a throwaway PostgreSQL: `pgserver` + `psycopg2-binary` in a scratchpad venv, with stubs for auth, storage, net.http_post, cron.schedule and pgcrypto (scratchpad `sqltest/base.py` of that session); it caught a plpgsql `IF … CASE … END THEN` parse error.
