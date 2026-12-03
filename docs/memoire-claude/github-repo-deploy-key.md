---
name: github-repo-deploy-key
description: Private repo bbouffard50-crypto/portolea; push from the Mac with the repo-only deploy key ~/.ssh/portolea_deploy; no gh CLI installed
metadata:
  node_type: memory
  type: reference
  originSessionId: d98d73b5-e840-41e0-bac5-332d6a18a494
  modified: 2026-11-27T12:24:03.465Z
---

Dépôt privé https://github.com/bbouffard50-crypto/portolea, créé le 2026-11-27 dans le navigateur intégré (compte GitHub du fondateur connecté). Pas de `gh` sur la machine : création et réglages par le navigateur.

Push : clé de déploiement en écriture `~/.ssh/portolea_deploy` (réservée à ce dépôt), via `git config core.sshCommand "ssh -i ~/.ssh/portolea_deploy -o IdentitiesOnly=yes"`. Les actions protégées de GitHub (clés, secrets) demandent une confirmation par e-mail que seul le fondateur peut faire.

Le fondateur veut que Claude fasse toute l'installation ; il ne fait que créer les comptes et payer. Voir [[ask-before-production]] pour la publication automatique (pas encore tranchée).
