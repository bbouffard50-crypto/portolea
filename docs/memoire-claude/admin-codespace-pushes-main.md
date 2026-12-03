---
name: admin-codespace-pushes-main
description: "The online admin (GitHub Codespace \"expert yodel\") commits and pushes to main on every save; fetch and fast-forward the Mac before committing"
metadata:
  node_type: memory
  type: project
  originSessionId: aed04d10-fdb1-43cc-807f-7e8e0ccab795
  modified: 2026-11-27T14:50:11.304Z
---

Since 2026-11-27 (D081) the founder uses the admin online in the codespace `expert-yodel-p7qrpgwp5r6rf9rvr` (port 8003 : https://expert-yodel-p7qrpgwp5r6rf9rvr-8003.app.github.dev/ ; replaced `sturdy-spoon-…` on 2026-11-27 to get the 240-minute idle timeout). Every save there is a commit « Admin en ligne : … » pushed to origin/main, so the Mac's main falls behind GitHub.

**Why:** a commit composed on a stale Mac HEAD makes the push hook fail (non fast-forward), and the founder's online edits are missing from the Mac checkout.

**How to apply:** before composing a commit in the shared checkout ([[shared-checkout-commit]]), run `GIT_SSH_COMMAND="ssh -i ~/.ssh/portolea_deploy -o IdentitiesOnly=yes" git fetch -q origin main` then `git merge --ff-only -q origin/main` (fine with other sessions' dirty files as long as they don't touch the same paths). Codespaces' relay rewrites Host to `localhost:<port>` and Origin to `https://localhost:<port>`; a postStartCommand's background processes are killed, hence the folder-open task in `.vscode/tasks.json`.

Waking it (2026-11-27): a stopped codespace is not woken by the port URL (blank page, 404/401); the admin only starts when the editor opens the folder (github.com/codespaces → expert yodel), which runs `.devcontainer/demarrer.sh`. Account default idle timeout is 240 min (set by Claude, founder's yes); it applies only to codespaces created afterwards. A new codespace asks for workspace trust, then whether to allow automatic tasks; until the founder answers « Autoriser », run `bash .devcontainer/demarrer.sh` in its terminal. The built-in browser cannot pass GitHub's private-port auth (401): check the admin from the codespace terminal with `curl -H 'Host: localhost:8003' localhost:8003/`.

Deploying dev from the admin (2026-11-27, commit 2ebcee5): the codespace's GITHUB_TOKEN can push but gets 403 on workflow_dispatch, and a synchronous build in a request gives the relay's 504. So online « Mettre à jour le site » pushes main then `HEAD:refs/heads/deployer-dev` (force), and `dev.yml` runs on push to that branch (~4 min). After changing `admin/serveur.py`, reload the codespace: `git pull --rebase --autostash -q origin main`, kill the `python3 admin/serveur.py` pid, relaunch it with `setsid nohup … > /tmp/admin.log 2>&1 < /dev/null &` (terminal of the web editor, typed via the built-in browser). dev.portolea.com is behind Cloudflare Access: Claude cannot read it without the founder signing in.
