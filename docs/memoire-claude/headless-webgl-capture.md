---
name: headless-webgl-capture
description: "How to see WebGL2 / MapLibre renders without the browser pane (headless Chrome on the real GPU), so subagents can judge visuals"
metadata:
  node_type: memory
  type: reference
  originSessionId: 25ec9281-8a1f-4703-8a46-1d0b43b08c24
  modified: 2026-11-27T14:37:08.665Z
---

Headless Chrome on this Mac renders WebGL2 on the real GPU (ANGLE Metal, Apple M5), including the site's MapLibre map with terrain at 1280 × 800. Recipe used on 2026-11-27 for the 3D cinema mode (D080 follow-up):

- A Node 24 script drives Chrome by its debugging protocol (global `WebSocket`): `--headless=new --remote-debugging-port=0 --user-data-dir=<tmp> --use-mock-keychain --host-resolver-rules="MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"`, read the `DevTools listening on ws://…` line from stderr, `Page.navigate`, poll `Runtime.evaluate` until `document.body.dataset.pret === '1'`, then `Page.captureScreenshot`. It also prints the page console (shader compile errors), which is what makes shader work possible blind.
- Pages render one exact frame when given `?t=<seconds>` (deterministic), so several captures at close times show motion.
- A static `python3 -m http.server` over a scratch folder with `assets` symlinked to the scratch demo serves the real map (`carte.js` helpers, pmtiles, DEM sample); it has no Range support, `carte.js` copes.

**Why:** the browser pane is single and shared; with this, a workflow of parallel agents each iterated capture → look (Read on the PNG) → fix on its own module, and visual critics could take their own shots.

**How to apply:** rebuild the tool in the session scratchpad (about 70 lines) rather than looking for the old one: scratchpads are per session. Give agents the capture command, the readiness convention and a shared harness kit that builds the common camera and context, see [[scratch-demo-build]] and [[print-check-headless-chrome]].
