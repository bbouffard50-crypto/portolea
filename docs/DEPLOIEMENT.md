# Mise en ligne sur Cloudflare Pages (D012)

Une seule fois, par le fondateur :
1. Créer un compte gratuit sur https://dash.cloudflare.com/sign-up.
2. `npx wrangler@4.20.0 login` : une page Cloudflare s'ouvre, cliquer « Allow ».
3. `npx wrangler@4.20.0 pages project create nootic --production-branch main`

À chaque mise à jour :
```
python3 site/build.py
npx wrangler@4.20.0 pages deploy dist --project-name nootic --branch main
```
Le site répond sur https://nootic.pages.dev (ou le nom proposé par Cloudflare si « nootic » est pris).
Hors moteurs de recherche tant que `NOOTIC_URL` n'est pas réglé sur le vrai domaine (voir `_headers`).
