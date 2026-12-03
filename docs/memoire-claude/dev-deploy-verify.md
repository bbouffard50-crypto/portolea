---
name: dev-deploy-verify
description: "A push to deployer-dev is not a dev deploy: confirm on Cloudflare, and validate workflow YAML before pushing"
metadata:
  node_type: memory
  type: feedback
  originSessionId: 25ec9281-8a1f-4703-8a46-1d0b43b08c24
  modified: 2026-12-02T20:15:05.653Z
---

On 2026-11-28 I told the founder the 3D was on dev after pushing `deployer-dev`; he still saw the old version. Both runs had failed before starting: a step name I added to `construire.yml` contained « : » unquoted, which made the file invalid YAML (GitHub: "error parsing called workflow … line 60").

**Why:** a successful `git push` only queues the GitHub run; the founder judges by what dev.portolea.com shows, and dev and its pages.dev previews are behind Cloudflare Access, so I cannot look myself.

**How to apply:** after editing a workflow, check every `.github/workflows/*.yml` with `ruby -e "require 'yaml'; YAML.load_file(f)"` (no PyYAML here) and quote step names containing « : ». After pushing `deployer-dev`, say it is published only once `npx wrangler@4.20.0 pages deployment list --project-name portolea --environment preview` shows a `dev` row with the new commit (a background until-loop works); run logs are readable in the built-in browser, where the founder's GitHub session is signed in. See [[admin-codespace-pushes-main]].
