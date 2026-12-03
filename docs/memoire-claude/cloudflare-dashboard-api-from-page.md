---
name: cloudflare-dashboard-api-from-page
description: "Change Cloudflare Zero Trust settings through the dashboard's own API from the signed-in page; the hidden browser pane breaks dashboard clicks"
metadata:
  node_type: memory
  type: reference
  originSessionId: 5f4b5280-8e8b-429d-8862-7cd5dd393cc2
  modified: 2026-12-02T22:24:32.380Z
---

On 2026-12-02 (D087) the Cloudflare One dashboard in the built-in browser could not be clicked while the pane was hidden (elements 0×0, typed text landing late, a service token created with a doubled name). What worked: `javascript_tool` on a dash.cloudflare.com tab, `fetch('/api/v4/accounts/<account>/access/…', {credentials:'include', headers:{'x-cross-site-security':'dash','content-type':'application/json'}})` — rename a service token (PUT), add an app policy (POST `apps/<id>/policies`, `decision:'non_identity'`, `include:[{service_token:{token_id}}]`), rotate a secret (POST `service_tokens/<id>/rotate`). Wrangler's OAuth token has no Access scope.

Secrets: never print them. Rotate in the page and show a modal with a « Copier » button (execCommand copy + a readonly field fallback) for the founder; navigator.clipboard alone failed. Once they have copied it, `pbpaste` into the local file without echoing, then test with curl. See [[user-pastes-secrets-guidance]].

Also learned: Cloudflare Pages keeps only the last of two identical `/*` blocks in `_headers` (dev lost HSTS/CSP to the appended noindex block), and serves `dist/index.html` at `/` before `_redirects`.
