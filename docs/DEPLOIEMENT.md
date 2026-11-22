# Mise en ligne sur Cloudflare Pages (D012)

Une seule fois, par le fondateur :
1. Créer un compte gratuit sur https://dash.cloudflare.com/sign-up.
2. `npx wrangler@4.20.0 login` : une page Cloudflare s'ouvre, cliquer « Allow ».
3. `npx wrangler@4.20.0 pages project create nootic --production-branch main`

À chaque mise à jour :
```
python3 etl/meteo.py   # prévisions du jour (D017)
python3 site/build.py
npx wrangler@4.20.0 pages deploy dist --project-name nootic --branch main
```
Le site répond sur https://nootic.pages.dev (ou le nom proposé par Cloudflare si « nootic » est pris).
Hors moteurs de recherche tant que `NOOTIC_URL` n'est pas réglé sur le vrai domaine (voir `_headers`).

Météo marine (D017), à régler à la mise en ligne : la prévision vieillit (signalée après 18 h, cachée après 72 h).
Planifier `etl/meteo.py` toutes les 6 h (GitHub Actions, dépôt à créer) et servir `data/meteo/` à part,
par exemple dans un projet Pages `nootic-meteo`, avec `NOOTIC_METEO` réglé sur son adresse au build du site.
