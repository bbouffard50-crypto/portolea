---
name: websearch-quota-agents
description: "WebSearch budget is 200 searches per turn, shared by all subagents; parallel research agents exhaust it after ~15 searches each"
metadata:
  node_type: memory
  type: project
  originSessionId: 035a8400-a017-49c6-919c-9cf9e3bf6002
  modified: 2026-11-26T09:28:16.216Z
---

On 2026-11-26, twelve parallel research agents (one per lot of 30 ports) shared a single WebSearch budget of about 200 searches per turn. Each agent got 4 to 15 searches before the quota hit zero and had to fall back on WebFetch of guessed domains; 39 of 349 ports were left "non cherché" (notes « quota » / « non vérifié » in `data/review/reservations-ports.csv`).

**Why:** the quota is per turn and shared, not per agent; Dockwa and Snag-A-Slip also refuse robots (Cloudflare 403), so platform pages can only be read from the marina's own site.

**How to apply:** for web research over many items, run at most 3 or 4 agents at a time with ~50 items each, or spread lots over several turns; tell agents the budget is shared and to prefer WebFetch of known sites. Ports still to research: list them from the CSV notes. See [[etl-http-via-curl]] for polite fetching.
