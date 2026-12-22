# Mise en ligne sur Cloudflare Pages (D012)

Une seule fois, par le fondateur :
1. Créer un compte gratuit sur https://dash.cloudflare.com/sign-up.
2. `npx wrangler@4.20.0 login` : une page Cloudflare s'ouvre, cliquer « Allow ».
3. `npx wrangler@4.20.0 pages project create portolea --production-branch main`
4. Recherches sans résultat (D035) : `npx wrangler@4.20.0 kv namespace create RECHERCHES`, puis dans le tableau de bord
   Cloudflare (Workers & Pages → portolea → Settings → Bindings) lier cet espace KV sous le nom `RECHERCHES`.
   Lecture : `npx wrangler@4.20.0 kv key list --namespace-id <id>` (clé « langue:texte », métadonnée `n` = nombre de recherches).
5. Formulaire de contact (D039) : `npx wrangler@4.20.0 kv namespace create CONTACTS`, à lier de même sous le nom `CONTACTS`.
   Lecture : `npx wrangler@4.20.0 kv key list --namespace-id <id>` (clé « date:code », métadonnées sujet et e-mail), puis
   `npx wrangler@4.20.0 kv key get --namespace-id <id> "<clé>"` pour le message. Effacé seul au bout d'un an.
   E-mail à chaque message (Worker `workers/courrier/`, aucun tiers) :
   a. Tableau de bord Cloudflare → portolea.com → Email → Email Routing : activer, puis « Destination addresses » : ajouter ton
      adresse et cliquer le lien de vérification reçu (seule une adresse vérifiée peut recevoir).
   b. `npx wrangler@4.20.0 deploy -c workers/courrier/wrangler.toml`, puis
      `npx wrangler@4.20.0 secret put DESTINATAIRE -c workers/courrier/wrangler.toml` (ton adresse vérifiée, hors Git).
   c. Workers & Pages → portolea → Settings → Bindings → Service binding : nom `COURRIER`, service `portolea-courrier`, puis redéployer.
   Essai : un message sur /fr/contact/ arrive de formulaire@portolea.com ; « Répondre » écrit au visiteur.
6. Alertes de modération (D042) et e-mails aux membres : envoyés par la base elle-même, sans le site (D083, ci-dessous).
8. Compte entreprise (D048) : variables du projet, en *secret* : `SUPABASE_URL`, `SUPABASE_SERVICE` (clé service_role de Supabase,
   jamais dans le dépôt ni dans `dist/`), `RESEND_CLE` (la même que pour les alertes), `VERIFICATION_EXPEDITEUR` (`Portolea <verification@domaine>`
   une fois le domaine vérifié chez Resend). Sans elles, `/api/entreprise-verification` répond « envoi non configuré ».
   Flotte (D055) : `GITHUB_JETON` (jeton GitHub à grain fin, seul dépôt, « Actions : Read and write »), `GITHUB_DEPOT` (`compte/depot`) :
   `/api/flotte-analyse` lance alors aussitôt le workflow `flotte.yml`. Secrets du dépôt GitHub : `PORTOLEA_SUPABASE_URL`, `PORTOLEA_SUPABASE_SERVICE`. E-mail de fin d'analyse : secrets `RESEND_CLE` et `VERIFICATION_EXPEDITEUR`, variable `PORTOLEA_URL` ; dans `.env`, `RESEND_CLE` (ou `PORTOLEA_COURRIELS=1`) pour que le site promette cet e-mail.
7. Avis des membres dans le score (D042) : dépôt GitHub → Settings → Secrets and variables → Actions : `PORTOLEA_SUPABASE_URL`,
   `PORTOLEA_SUPABASE_CLE` (clé publique). L'action `.github/workflows/avis-membres.yml` exporte chaque nuit
   `data/review/avis-membres.csv` ; `git pull` puis la mise en ligne habituelle reconstruisent le site avec les avis.
   Traduction des avis (lot 5) : secrets `PORTOLEA_SUPABASE_SERVICE` (clé de service, elle seule écrit les traductions) et `DEEPL_CLE`
   (https://www.deepl.com/pro-api, offre Free : 500 000 caractères par mois, carte demandée mais jamais débitée).
   Sans cet espace, le formulaire affiche « Le message n'est pas parti ».
5. Compte membre (D038) : projet Supabase et fournisseurs de connexion, pas à pas dans `docs/SUPABASE.md`.

À chaque mise à jour :
```
python3 etl/meteo.py   # prévisions du jour (D017)
python3 etl/frequentation_ais.py --aisstream   # navires AIS du jour, 30 min d'écoute (D032, clé dans .env)
python3 site/build.py
npx wrangler@4.20.0 pages deploy dist --project-name portolea --branch main
```
Lancer le déploiement depuis la racine du dépôt : le dossier `functions/` (compte des recherches sans résultat) part avec `dist/`.
Le site répond sur https://portolea.pages.dev (ou le nom proposé par Cloudflare si « portolea » est pris).
Hors moteurs de recherche tant que `PORTOLEA_URL` n'est pas réglé sur le vrai domaine (voir `_headers`).

Météo marine (D017), à régler à la mise en ligne : la prévision vieillit (signalée après 18 h, cachée après 72 h).
Fréquentation AIS (D032) : même logique, `etl/frequentation_ais.py --aisstream` une fois par jour (30 min d'écoute, clé `AISSTREAM_CLE` en secret),
`data/frequentation/` servi à part (`PORTOLEA_FREQUENTATION`) ; les relevés vieillissent (« relevé ancien » après 36 h, cachés après 7 jours).
Planifier `etl/meteo.py` toutes les 6 h (GitHub Actions, dépôt à créer) et servir `data/meteo/` à part :
`npx wrangler@4.20.0 pages project create portolea-meteo --production-branch main` (une fois), puis après chaque `etl/meteo.py`
`npx wrangler@4.20.0 pages deploy data/meteo --project-name portolea-meteo --branch main`. Le `_headers` écrit par le script
autorise le site à lire ces fichiers depuis un autre domaine (CORS). Construire le site avec
`PORTOLEA_METEO=https://portolea-meteo.pages.dev python3 site/build.py` ; sans cette variable, la fiche lit `/meteo/` du site,
figé au dernier déploiement du site (caché au bout de 72 h).

## Tâche de nuit et dépôt GitHub (D076)
Dépôt privé `bbouffard50-crypto/portolea`. Le Mac pousse `main` par une clé de déploiement (`~/.ssh/portolea_deploy`).
Crochet `ln -s ../../etl/crochet_push.sh .git/hooks/reference-transaction` : après chaque commit sur main, `etl/binaires.py publier`
(photos et fonds de carte, hors Git, vers le projet Pages `portolea-binaires`, seulement s'ils ont changé) puis `git push`.
Journal `data/admin/push.log`.
`.github/workflows/site-nuit.yml`, chaque nuit à 2 h aux Antilles : récupère photos et fonds de carte (cache plus ce qui a changé),
reconstruit le site, tient le registre des dates des fiches et l'empreinte de la dernière publication sur la branche `donnees`,
et publie `dist/` seulement si le site a changé et si la variable du dépôt `PUBLICATION_AUTO` vaut `oui`.
Réglages du dépôt : secret `CLOUDFLARE_API_TOKEN` (modèle « Edit Cloudflare Workers », ou Pages : modifier), variables
`CLOUDFLARE_ACCOUNT_ID`, `PUBLICATION_AUTO`, et plus tard `PORTOLEA_URL`, `PORTOLEA_METEO`, `PORTOLEA_FREQUENTATION`.

## E-mails automatiques (D083)
| E-mail | Déclencheur | Destinataire | Envoi |
|---|---|---|---|
| Alerte « à valider » | avis, photo, suggestion (au plus 1 par heure) ; signalement (tout de suite) | admin | base (005) → Resend |
| Récapitulatif | chaque jour à 12 h UTC | admin | base (005, pg_cron) → Resend |
| Avis publié ou refusé (motif) | décision du modérateur, ou publication d'emblée | auteur, s'il a coché la case | base (016) → Resend |
| Après le voyage : noter ses escales | lendemain de la fin d'un itinéraire daté, enregistré en son nom (13 h UTC) | membre, sauf désinscrit | base (016, pg_cron) → Resend |
| Fin de l'analyse du site d'un loueur | fin de `flotte.yml` | le pro | GitHub Actions → Resend |
| Code de vérification de l'e-mail pro | « Envoyer le code » | le pro | `/api/entreprise-verification` (site en ligne) |
| Message du formulaire de contact | envoi du formulaire | fondateur | `/api/contact` → Worker `courrier` (site en ligne) |

Activation, une seule fois :
1. Compte gratuit sur https://resend.com (fondateur) ; **Domains → Add domain** `portolea.com`, puis les enregistrements DNS
   proposés (SPF, DKIM) dans Cloudflare → portolea.com → DNS. Sans domaine vérifié, Resend n'écrit qu'à l'adresse du compte.
2. **API Keys → Create** (permission « Sending access », domaine portolea.com).
3. Supabase → SQL Editor : `005_alertes.sql` puis `016_courriels_membres.sql`, puis, sans jamais l'écrire dans le dépôt :
   `UPDATE reglages SET valeur = '<clé>' WHERE cle = 'resend_cle'; UPDATE reglages SET valeur = '<adresse>' WHERE cle = 'alerte_email';`
   Facultatif : `INSERT INTO reglages VALUES ('ntfy_sujet', '<sujet privé>');` (notification ntfy sur le téléphone).
4. À la mise en production : `UPDATE reglages SET valeur = 'https://portolea.com' WHERE cle = 'site_url';` (liens des e-mails).
5. GitHub → Settings → Secrets → Actions : `RESEND_CLE`, `VERIFICATION_EXPEDITEUR` (`Portolea <notifications@portolea.com>`) ;
   `PORTOLEA_COURRIELS=1` dans `.env` pour que le site promette l'e-mail de fin d'analyse.
Contrôle : `SELECT id, status_code, content FROM net._http_response ORDER BY id DESC LIMIT 5;` (réponses de Resend).

## Environnements dev et prod (D082, `docs/MISE-EN-PRODUCTION.md`)
Un seul projet Pages `portolea`, deux branches : `main` → portolea.com (référencé), `dev` → dev.portolea.com (noindex, Cloudflare Access).
Même build pour les deux (`PORTOLEA_URL` = le vrai domaine) ; dev ajoute seulement `X-Robots-Tag: noindex`, et la mesure d'audience
ne se charge pas sur `dev.*` ni `*.pages.dev`. Workflows : `construire.yml` (réutilisable), `site-nuit.yml` (chaque nuit : main → dev
si `PUBLICATION_DEV=oui`, étiquette `prod` → prod si `PUBLICATION_AUTO=oui`), `dev.yml` (dev à la demande), `promouvoir.yml`
(étiquette `prod` sur le commit de dev, ou un commit donné, puis publication). Branche `donnees` : `maj-fiches.json` (tenu par prod
seulement), `publie.txt`, `publie-dev.txt`, `dev-commit.txt`. Contenu validé par le fondateur (D094) : cinq fichiers pris sur main à chaque
construction de prod, publiés à chaque enregistrement par `contenu.yml` (liste dans `construire.yml` et `contenu.yml`, à tenir identiques). Retour arrière : promouvoir le commit précédent, ou Pages → Deployments → Rollback.

## Liaisons et secrets du projet Pages (03/12/2026)
KV `RECHERCHES` (465e42e4…) et `CONTACTS` (c422ddc1…), service `COURRIER` → Worker `portolea-courrier`, variable `GITHUB_DEPOT` :
posés sur production et dev par l'API Cloudflare. KV `SORTIES` (3a88c5d7…, D119) : production seulement, et Worker de l'admin (`wrangler.toml`). Secrets des fonctions : workflow `configurer-pages.yml` (Actions → Run workflow),
qui les recopie depuis les secrets du dépôt (`PORTOLEA_SUPABASE_URL`, `PORTOLEA_SUPABASE_SERVICE`, `RESEND_CLE`, `VERIFICATION_EXPEDITEUR`,
`FLOTTE_JETON` → `GITHUB_JETON`, `VIDEOS_JETON`, et depuis l'audit D100 `PORTOLEA_SUPABASE_CLE` → `SUPABASE_CLE` (clé anon : session du
membre et RPC en son nom) et `TURNSTILE_SECRET` (formulaire de contact, `docs/EXPLOITATION.md`)). Une liaison ou un secret ne vaut qu'à partir du déploiement suivant.
Météo et AIS : workflow `meteo-ais.yml` (toutes les 6 h ; AIS à 10 h aux Antilles) vers `portolea-meteo` et `portolea-frequentation`
(positions brutes `_*.ndjson` jamais publiées) ; secret `AISSTREAM_CLE`, variables `PORTOLEA_METEO` et `PORTOLEA_FREQUENTATION`.

## Vidéos à valider (D092, 07/12/2026)
Workflow `videos-jour.yml` (chaque jour à 8 h 30 UTC ; à la main : Actions → Vidéos du jour → Run workflow, case « Envoyer le
mail » pour un essai). Secrets du dépôt : `YOUTUBE_API_KEY` (celle de `.env`), `VIDEOS_JETON` (secret du lien, aussi dans `.env`
et recopié sur Pages par `configurer-pages.yml`), `VIDEOS_DESTINATAIRE` (adresse du fondateur), `RESEND_CLE`. Changer le lien :
nouveau `VIDEOS_JETON` dans le dépôt et `.env`, relancer `configurer-pages.yml`, puis un déploiement ; l'ancien lien donne 404.
Cache des recherches YouTube : dossier `videos-api/` de la branche `donnees` (copie de `data/raw/videos/api/` du Mac).

### Mises à jour de fiche tirées des vidéos (D093)
Workflow `videos-lecture.yml` (chaque jour à 9 h 15 UTC, après « Vidéos du jour » ; à la main : Actions → Lecture des vidéos,
« limite » pour un essai court) : `etl/videos_faits.py` fait regarder par Gemini (secret `GEMINI_API_KEY`, palier gratuit) les
vidéos validées jamais lues (mémoire par vidéo sur la branche `donnees`, dossier `videos-lectures`), puis commite les propositions
(`data/review/attributs-ia.csv`, `attributs-ports-ia.csv`, `videos-contradictions.csv`, `videos-retirees.csv`,
`site/contenu/videos-escales.json`). Plus rien ne tourne sur le Mac (D133). Le mail du lendemain les montre avec les vidéos ;
le choix est appliqué par `videos-jour.yml`.
