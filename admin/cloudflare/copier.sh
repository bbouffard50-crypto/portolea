#!/bin/sh
# Les seuls fichiers que l'admin en ligne sert (jamais les .py ni les données) : la page et ses scripts, comme STATIQUES
# dans admin/serveur.py.
set -e
cd "$(dirname "$0")"
python3 instantane.py  # genere/instantane.json : importé par worker.js, jamais servi
rm -rf public && mkdir public
for f in index.html connexion.html admin.js tableaux.js traces.js moderation.js sources.js membres.js publications.js campagnes.js sorties.js annuaires.js accueil.js concurrents.js retours.js partenaires.js veracite.js admin.css; do
  cp "../$f" public/
done
cp ../../design-system/tokens.css public/
mkdir public/donnees && cp genere/tableau.json genere/sources.json genere/fiabilite.json genere/veracite.json public/donnees/ && cp -R genere/bref genere/export public/donnees/  # lu par le Worker seulement (pas dans STATIQUES)
