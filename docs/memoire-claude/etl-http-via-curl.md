---
name: etl-http-via-curl
description: "The system Python (3.9, Apple CommandLineTools) fails TLS handshakes with overpass-api.de; ETL scripts call curl via subprocess instead of urllib"
metadata:
  node_type: memory
  type: project
  originSessionId: 2865c273-9dc8-4a3e-a4c9-8f34ffe021a5
  modified: 2026-11-23T16:26:19.445Z
---

`urllib.request` from `/usr/bin/python3` (3.9, CommandLineTools) raises `SSLV3_ALERT_HANDSHAKE_FAILURE` against overpass-api.de, while `curl` works. `etl/georef_osm.py` and `etl/completer_web.py` therefore shell out to curl.

**Why:** the bundled LibreSSL lacks the TLS configuration those servers require; the first run of `completer_web.py` lost ten minutes retrying before switching.

**How to apply:** any new ETL that downloads (Overpass, Wikidata, EMODnet…) should reuse the `http()` helper pattern (curl -sS --fail, `--data-binary @-` for POST) rather than urllib. See also [[shared-checkout-test-cleanup]].
