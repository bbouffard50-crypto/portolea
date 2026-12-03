---
name: preview-server-downloads-permission
description: "The browser pane's preview_start dev-server launcher cannot read ~/Downloads (getcwd permission error); serve dist/ from Bash in the background instead"
metadata:
  node_type: memory
  type: project
  originSessionId: a86e37ea-c7e6-42ee-b791-150e0afbb095
  modified: 2026-11-23T10:04:22.269Z
---

`preview_start` with a `.claude/launch.json` entry fails for this project: the launcher process has no access to `~/Downloads` (`getcwd: Operation not permitted`, even after `cd`), so `python3 -m http.server` dies at startup.

**Why:** macOS privacy protection on the Downloads folder applies to the preview helper, not to the Bash tool.

**How to apply:** run `python3 -m http.server 8010 --bind 127.0.0.1` from `dist/` with Bash `run_in_background`, then `preview_start` with `url: http://127.0.0.1:8010/fr/`; kill the server when done. Map tiles take 5 to 10 s to appear in the pane on mobile or dark emulation, so wait before judging a blank map.
