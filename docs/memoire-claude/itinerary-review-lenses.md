---
name: itinerary-review-lenses
description: "What an independent five-lens review of the itinerary lot caught on 2026-11-26, and what it cost"
metadata:
  node_type: memory
  type: project
  originSessionId: 1f263383-bf3b-4711-a0ab-cef0c7b3946c
  modified: 2026-11-26T12:15:58.085Z
---

On 2026-11-26 (lot D062, itinerary: far destinations, skipper, clearance block, print booklet) a workflow of five independent readers, each followed by a contradictor, returned 67 findings of which 63 were confirmed: page code, engine (by running hundreds of requests in node), print (Chrome and WebKit), French texts read as a demanding skipper, and a professional skipper judging the programmes. Cost: 10 agents, about 4.2 M subagent tokens, 95 minutes.

**Why:** my own checks (unit tests, an 844-scenario invariant sweep, screenshots, PDF pages) had all passed, yet the readers found a blocking route error (a multi-day passage drawn through the Venezuelan islands because the navigation graph had no edge longer than 130 miles), sea nights missing from the water count, false safety wording, a class name taken meanwhile by another lot's stylesheet (`i-chiffres`), and a Chrome print scale bug. Invariants only check what I thought of.

**How to apply:** for an itinerary lot that changes the engine or the texts shown to sailors, plan this review before showing the founder, but only when multi-agent work is opted in (the project's token rules come first); give each reader the node recipe and the scratch data export so it can run the engine. The "skipper" and "texts" lenses pay most. Related: [[print-check-headless-chrome]], [[no-commit-until-founder-validates]].
