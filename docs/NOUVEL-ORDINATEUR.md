# Reprendre Portolea sur un nouvel ordinateur

Le site ne dépend d'aucun ordinateur : publication de nuit, météo, AIS, sauvegarde et promotion tournent sur GitHub Actions,
la sentinelle et le courrier sur Cloudflare, l'admin dans le codespace GitHub. Un ordinateur ne sert qu'à travailler avec Claude.

## Ce qui a été mis à l'abri en quittant l'ancien Mac (03/12/2026)
- **GitHub, branche `sauvegarde-mac-2026-12-03`** : tout le travail non commité de toutes les sessions (cinéma 3D V2,
  traductions, campagne, vidéo de lancement, cache OSM…) et la mémoire de travail de Claude (`docs/memoire-claude/`).
  Rien n'y est validé : un lot se reprend en le comparant à `main`.
- **Google Drive du fondateur, dossier « portolea-a-garder »** :
  - `portolea-donnees-du-mac.zip` : photos sources, vidéos, illustrations, cache de veille, accès de l'admin local ;
  - `portolea-cles-secretes.tar.gz.chiffre` : `.env`, `.env.recette` et `~/.portolea` (clé privée des sauvegardes,
    sujet ntfy), chiffrés par le mot de passe du fondateur.
- Photos et fonds de carte publiés : projet Cloudflare `portolea-binaires` (`python3 etl/binaires.py recuperer`).

## Installer
1. Claude Code (application de bureau), Git, Python 3, Node 22 ou plus, Google Chrome.
2. Cloner le dépôt privé `bbouffard50-crypto/portolea` (connexion GitHub du fondateur, ou nouvelle clé de déploiement à
   ajouter dans Settings → Deploy keys, en écriture).
3. Clés : `openssl enc -d -aes-256-cbc -pbkdf2 -iter 200000 -in portolea-cles-secretes.tar.gz.chiffre | tar xzf -`
   (dans le dossier du dépôt ; puis déplacer `.portolea` dans le dossier personnel : `mv .portolea ~/`).
4. Données : dézipper `portolea-donnees-du-mac.zip` à la racine du dépôt ; `python3 etl/binaires.py recuperer`.
5. Mémoire de Claude : copier `docs/memoire-claude/*.md` (branche d'archive) dans
   `~/.claude/projects/<dossier du dépôt>/memory/`.
6. Cloudflare : `npx wrangler@4.20.0 login`. Crochet de publication des photos :
   `ln -s ../../etl/crochet_push.sh .git/hooks/reference-transaction`.

## Révoqué sur l'ancien Mac
Clé de déploiement GitHub `portolea_deploy`, connexion wrangler (Cloudflare), sessions du navigateur de l'app ; le Mac est
ensuite effacé (Réglages → Général → Transférer ou réinitialiser → Effacer contenu et réglages).
