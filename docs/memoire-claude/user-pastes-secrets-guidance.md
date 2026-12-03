---
name: user-pastes-secrets-guidance
description: "When the founder must paste a provider secret, give tab names, a screenshot of the copy icon, and have them copy it themselves right before pasting"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 821578c5-229a-42ca-be1c-7e723dc878e8
  modified: 2026-11-25T08:52:53.748Z
---

The founder struggled to paste the Google client secret into Supabase (2026-11-25): Claude's own click on the copy icon did not reach their clipboard reliably, they could not find the background tab in Chrome's Claude tab group, and the masked secret (****0ZPB) looked like "nothing there".

**Why:** Claude must never type secrets itself; the paste is the founder's step, and three failed rounds (and two burnt Google secrets) came from vague instructions.

**How to apply:** For each provider secret (Microsoft, Facebook, LinkedIn…): name the exact tab title, send a zoomed screenshot showing the copy icon, say the secret stays masked, and ask them to click copy themselves immediately before Cmd+V and Save; then check Supabase auth logs for `invalid_client` if login fails. See [[preview-server-downloads-permission]] for local serving.
