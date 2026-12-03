---
name: print-check-headless-chrome
description: "How to see the real PDF pagination of a page (itinerary print sheet) from this machine, and the traps met on 2026-11-26"
metadata:
  node_type: memory
  type: reference
  originSessionId: 1f263383-bf3b-4711-a0ab-cef0c7b3946c
  modified: 2026-11-26T12:15:46.322Z
---

To judge a print stylesheet, look at the real PDF pages, never at the screen with print media emulated (page breaks do not show). Recipe that works here (scripts kept in the session scratchpad of 2026-11-26: `imprimer.js`, `pages.swift`, `lancer.sh`, `amorce.py`):

1. Serve the scratch demo ([[scratch-demo-build]]) and make the page compute without a click: a demo-only inline script reads `#demo=<json>` and seeds `sessionStorage` (`portolea.itineraire` draft + `portolea.itineraire.lancer`). Also symlink `site/assets/vendor` (map libraries, D060) or the map never loads.
2. Drive Chrome by its debugging protocol from Node 24 (global `WebSocket`): `--headless=new --remote-debugging-port=… --use-mock-keychain --host-resolver-rules="MAP * ~NOTFOUND , EXCLUDE 127.0.0.1"`, wait for `.i-jour`, dispatch `beforeprint`, wait for images, then `Page.printToPDF` with `transferMode: 'ReturnAsStream'` and read it with `IO.read`.
3. Render the PDF pages as PNG contact sheets with a small Swift script (PDFKit), then view them with Read.

**Why:** `--print-to-pdf --virtual-time-budget` never returns on this page; `Page.printToPDF` without streaming looks like a hang as soon as the PDF passes a few MB (each photo adds about 1 MB) because the answer exceeds the WebSocket message size; a window of 1100 px or more loads the WebGL map and stalls headless Chrome (use 1000 px); the Read tool cannot open PDFs here (no poppler), and `sips`/`qlmanage` only give page 1.

**How to apply:** Chrome prints at scale 1 on a layout as wide as the paper (about 720 to 740 px, so `min-width: 800px` rules do not apply), unless something overflows to the right: then it shrinks the whole document, down to two thirds (seen with the absolutely positioned credits of the hidden photos of a gallery; fix: `display: none` on what is not printed). A PDF whose text looks small is that. `break-before/after: avoid` between a picture and the card that follows did not hold in Chrome, and Safari ignores `break-after: avoid`; what holds in both is `break-inside: avoid` on a box extended under the picture or the heading (padding + negative margin). Flex columns and grids fragment badly (WebKit does not break them): turn them into blocks in print. WebKit also evaluates width media queries on the window, not the paper. A block that `break-inside: avoid` moves to the next page is normal behaviour, not a bug: measure before blaming it.
