# Mise en ligne sur Cloudflare Pages (D012)

Une seule fois, par le fondateur :
1. Créer un compte gratuit sur https://dash.cloudflare.com/sign-up.
2. `npx wrangler@4.20.0 login` : une page Cloudflare s'ouvre, cliquer « Allow ».
3. `npx wrangler@4.20.0 pages project create nootic --production-branch main`
4. Recherches sans résultat (D035) : `npx wrangler@4.20.0 kv namespace create RECHERCHES`, puis dans le tableau de bord
   Cloudflare (Workers & Pages → nootic → Settings → Bindings) lier cet espace KV sous le nom `RECHERCHES`.
   Lecture : `npx wrangler@4.20.0 kv key list --namespace-id <id>` (clé « langue:texte », métadonnée `n` = nombre de recherches).

À chaque mise à jour :
```
python3 etl/meteo.py   # prévisions du jour (D017)
python3 etl/frequentation_ais.py --aisstream   # navires AIS du jour, 30 min d'écoute (D032, clé dans .env)
python3 site/build.py
npx wrangler@4.20.0 pages deploy dist --project-name nootic --branch main
```
Lancer le déploiement depuis la racine du dépôt : le dossier `functions/` (compte des recherches sans résultat) part avec `dist/`.
Le site répond sur https://nootic.pages.dev (ou le nom proposé par Cloudflare si « nootic » est pris).
Hors moteurs de recherche tant que `NOOTIC_URL` n'est pas réglé sur le vrai domaine (voir `_headers`).

Météo marine (D017), à régler à la mise en ligne : la prévision vieillit (signalée après 18 h, cachée après 72 h).
Fréquentation AIS (D032) : même logique, `etl/frequentation_ais.py --aisstream` une fois par jour (30 min d'écoute, clé `AISSTREAM_CLE` en secret),
`data/frequentation/` servi à part (`NOOTIC_FREQUENTATION`) ; les relevés vieillissent (« relevé ancien » après 36 h, cachés après 7 jours).
Planifier `etl/meteo.py` toutes les 6 h (GitHub Actions, dépôt à créer) et servir `data/meteo/` à part :
`npx wrangler@4.20.0 pages project create portolea-meteo --production-branch main` (une fois), puis après chaque `etl/meteo.py`
`npx wrangler@4.20.0 pages deploy data/meteo --project-name portolea-meteo --branch main`. Le `_headers` écrit par le script
autorise le site à lire ces fichiers depuis un autre domaine (CORS). Construire le site avec
`PORTOLEA_METEO=https://portolea-meteo.pages.dev python3 site/build.py` ; sans cette variable, la fiche lit `/meteo/` du site,
figé au dernier déploiement du site (caché au bout de 72 h).
