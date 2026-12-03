---
name: no-stage-without-site-page
description: "An itinerary must never propose a stop that has no page on the site (markers, boatyards, OSM-only places)"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 1f263383-bf3b-4711-a0ab-cef0c7b3946c
  modified: 2026-11-26T00:17:52.646Z
---

The itinerary generator may only use, as a night stop, a place that has its own page on the Portolea site. Markers ("repères") such as Young Island, the Tobago Cays anchorages (Petit Rameau, Petit Bateau), Petit-Saint-Vincent, Palm Island, and boatyards without a fiche are excluded from the engine data, even when real cruise programmes use them (founder, 2026-11-25: « tu ajoutes des étapes qui n'existent pas dans le site, ex : Young Island ; tu ne dois pas faire ça »).

**Why:** a stage the reader cannot open on the site looks invented and breaks trust; the founder judges the programme against the guide he is building.

**How to apply:** filter in `site/itineraire_donnees.py` (`construire`: skip a place without a fiche or a public path) and keep the test that every engine stop has a `u`. When a classic stop is missing for that reason, tell the founder it needs a page rather than working around it. See [[no-commit-until-founder-validates]].

A page is not enough: places known only from the OSM import (`osm/…` keys, `osm: 1` in the engine data) have auto pages but are shipyards, chandleries (Budget Marine), cruise terminals, dive shops or an unnamed "buoy"; the engine refuses them as night stops (`refusNuit`, founder 2026-11-26: « buoy » and Dry Dock Marina should not be nights). They can still be a departure port.
