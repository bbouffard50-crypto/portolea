#!/bin/bash
# Double-clic : ouvre le formulaire de relecture des mouillages (etl/attributs_mouillages.py). Fermer la fenêtre l'arrête.
cd "$(dirname "$0")"
python3 etl/attributs_mouillages.py serveur
