#!/bin/bash
# Double-clic : l'agent complète les champs vides des fiches de mouillage de Martinique (etl/completer_ia.py), puis relire sur localhost:8004.
# Dans le Terminal : ./"Compléter les mouillages (IA).command" GP VC --limite 10   (autres pays, nombre de mouillages)
cd "$(dirname "$0")"
python3 etl/completer_ia.py "$@"
