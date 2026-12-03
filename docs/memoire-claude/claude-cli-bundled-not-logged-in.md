---
name: claude-cli-bundled-not-logged-in
description: How to run `claude -p` (ETL agents completer_ia.py, traduire.py) from this project — Bash tool needs the sandbox off
metadata:
  type: project
---

`claude -p` (the CLI bundled with the desktop app, found by `etl/completer_ia.trouver_cli`) is logged in since 2026-11-24
on the founder's subscription. It fails inside the Bash tool's sandbox (no keychain/network); it works from the Terminal panel
or from Bash with `dangerouslyDisableSandbox: true` (verified 2026-11-25: `python3 etl/traduire.py en --limite 1`, 40 blocks in 12 s).

**Why:** the sandbox blocks the CLI's credential and network access, not the CLI itself.
**How to apply:** run `etl/completer_ia.py` / `etl/traduire.py` with the sandbox disabled, in the background for long runs,
logging to the scratchpad; never from a sandboxed Bash call. See [[etl-http-via-curl]] for the related TLS issue.
