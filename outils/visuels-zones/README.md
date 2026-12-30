# Visuels de campagne par zone et par langue

`node outils/visuels-zones/generer.mjs` produit `data/campagne/visuels-zones/` : une image par zone, langue et format
(1200×630 pour les liens, 1080×1080 pour les posts), les logos carrés, deux captures d'écran du site, `index.json` et `planche.html`.
Options : `--zone corse,monde` `--langue fr,en` `--format 1200x630` `--sans-site` (ni logos ni captures) `--sombre` `--mer '#4fb0d4'` `--debug` (pages HTML dans le dossier temporaire).

- `zones.json` : zones des groupes Facebook rapprochées des pages réelles de portolea.com (type zone, bassin, monde ; langues ; noms hors site) et zones non couvertes.
- `textes.json` : libellés par langue (pluriels pl/hr, invariable tr), slogans it/pt, gabarits d'alt. Les slogans fr/en/de/es/pl viennent de `data/campagne/fiches-reseaux.json`.
- Chaque capture recharge le vrai code du site (`site.js`, `carte.js`, `zone.js` ou `carte-zones.js`, fonds PMTiles, polices) depuis portolea.com à travers un proxy local
  avec cache (`$TMPDIR/portolea-visuels-zones-cache`), dans Chrome sans écran piloté par CDP ; les points viennent de la page de zone, le nom du fil d'Ariane ;
  le compte est celui du chapô de la page anglaise (« 386 anchorages, 21 mooring fields and 370 ports listed ») : mouillages, champs de bouées et ports à part,
  et le bandeau dit « répertoriés » (les fiches de Portolea, pas un chiffre sur la zone).
- Relief sous-marin du site (`relief-mer.pmtiles`) là où il existe (Antilles) ; ailleurs la mer prend une couleur franche, le fond du site étant trop pâle en image.
- Le bandeau est du HTML (polices du site), composé dans la page capturée : rien n'est retouché à la main.
