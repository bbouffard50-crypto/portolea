#!/bin/bash
# Création du codespace (D081) : dépendances, Claude Code (traduction, « Compléter avec l'agent »), photos et fonds de carte.
set -e
pip install --quiet --user pillow==11.3.0 pillow-heif==0.21.0 -r requirements.txt
npm install --global --silent @anthropic-ai/claude-code
python3 etl/binaires.py recuperer
