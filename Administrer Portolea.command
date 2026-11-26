#!/bin/bash
# Double-clic : ouvre l'admin de Portolea sur http://localhost:8000/admin/ (site/serveur.py). Fermer la fenêtre l'arrête.
cd "$(dirname "$0")"
[ -f dist/fr/index.html ] || python3 site/build.py > /dev/null
python3 site/serveur.py admin
