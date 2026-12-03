---
name: no-billing-admin-hosting
description: "Founder refuses any billing/card (2026-11-28); online admin stays on the codespace, opened via the editor URL"
metadata:
  node_type: memory
  type: project
  originSessionId: 3236470c-cd82-49eb-beeb-134ebba6a72b
  modified: 2026-12-03T14:27:04.867Z
---

2026-11-28 : the founder said no to activating Google Cloud billing (card) for an always-on e2-micro admin server, and chose to keep the codespace « pour le moment ». Oracle/AWS/Azure free VMs also need a card; Render/Hugging Face sleep, wipe disk and bypass Cloudflare Access. Option the founder may come back to: their Mac as server via Cloudflare Tunnel on admin.portolea.com (needs sleep disabled; Mac to be replaced soon).

**Why:** budget 0 € taken strictly: no payment method on file anywhere new.

**How to apply:** never propose a host that asks for a card. When the admin URL (-8003) 404s, the codespace is asleep: the fix is opening https://expert-yodel-p7qrpgwp5r6rf9rvr.github.dev/ (docs/ADMIN.md § En ligne). 2026-12-03: codespace « Active », editor opened, yet the folder-open task never ran (no /tmp/admin.log, no serveur.py) → run `bash .devcontainer/demarrer.sh` in the editor terminal via the built-in browser (type, then press Return separately), check `curl -H 'Host: localhost:8003' localhost:8003/` = 200. See [[admin-codespace-pushes-main]].
