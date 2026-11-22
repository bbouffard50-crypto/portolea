#!/bin/bash
# Double-clic : ouvre l'admin de Nootic dans le navigateur (admin/serveur.py). Fermer la fenêtre l'arrête.
cd "$(dirname "$0")"
python3 admin/serveur.py
