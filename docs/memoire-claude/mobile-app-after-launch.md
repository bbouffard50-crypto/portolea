---
name: mobile-app-after-launch
description: "The \"Waze des mers\" mobile app waits until after the site launch; its expert subagent is .claude/agents/expert-app-mobile.md"
metadata:
  node_type: memory
  type: project
  originSessionId: 23ce5c09-ca3b-4055-a446-73a3dd860c2a
  modified: 2026-11-27T21:37:29.055Z
---

On 2026-11-27 the founder chose to build the Android + iOS app (crowdsourced GPS tracks with draft plus depths from the start: boat sounders via NMEA/Signal K, imported plotter logs, Sentinel-2 satellite estimates calibrated by soundings; the founder insists depth is the core, tracks alone are worthless) only after the site launches. A project subagent `expert-app-mobile` holds the brief (Expo proposed, not yet validated; no code before launch).

**Why:** the app's crowdsourced map needs an audience the site brings first, and building it now would delay the launch and compete for the weekly quota.

**How to apply:** before the launch, only scope and answer questions on the app; once the site is live, delegate the app work to `expert-app-mobile` and get the stack and schema approved first. See [[ask-before-production]], [[founder-not-a-developer]].
