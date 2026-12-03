---
name: ask-before-production
description: "Nothing goes online, not even the pages.dev test site, until the founder starts the production launch; localhost only. Nightly auto-publish is approved but switched off (PUBLICATION_AUTO=non) until that launch"
metadata:
  node_type: memory
  type: feedback
  originSessionId: d98d73b5-e840-41e0-bac5-332d6a18a494
  modified: 2026-11-27T16:53:18.013Z
---

Until the founder launches production, nothing is put online: no `wrangler pages deploy` (including the test site portolea.pages.dev and its preview URLs), no domain attach, no DNS, no `PORTOLEA_URL`. The site lives on localhost (`dist/` served on port 8000 by `site/serveur.py`). Online deployment will be set up at the production launch, when the founder says so.

**Why:** on 2026-11-25 the founder stopped a deploy mid-task ("tu dois me demander avant de publier en production"). On 2026-11-27, after a session had deployed to portolea.pages.dev, he restated it more strictly: "je t'avais dit de jamais rien mettre en ligne… là on est en localhost, alors arrête de mettre sur l'env dev. On mettra ça en place au moment de la mise en production."

**How to apply:** "pousse", "mets à jour", "publie le site" mean rebuild `dist/` and serve it on localhost:8000, never a deploy. Do not offer a pages.dev deploy as a next step either. A test of hosting behaviour (Range requests, Functions) needs the founder's explicit go for that test. See [[preview-server-downloads-permission]].

Production launch started on 2026-11-27 (D082, `docs/MISE-EN-PRODUCTION.md`): the founder wants a permanent dev environment (dev.portolea.com, noindex, not referenced) to test, then promotion to prod (portolea.com, referenced). Still ask his go before every promotion to prod; the plan file tracks what is done. First dev deploy done with his go on 2026-11-27: dev.portolea.com (Pages branch `dev`, behind Cloudflare Access), nightly dev publish switched on with his go (`PUBLICATION_DEV=oui`).

Exceptions approved on 2026-11-27 (D076): the `portolea-binaires` Pages project (photos and map tiles for the GitHub build, noindex) and the push hook that republishes them; the founder said "oui" to nightly auto-publish by `.github/workflows/site-nuit.yml`, framed as "once production is launched", so the repo variable `PUBLICATION_AUTO` is `non` until he launches production — then set it to `oui` (GitHub repo settings → Variables). See [[github-repo-deploy-key]].
