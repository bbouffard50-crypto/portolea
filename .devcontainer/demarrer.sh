#!/bin/bash
# À chaque démarrage du codespace (D081) : reprend main (travail du Mac, tâches de nuit), lance l'admin, puis construit
# le site et lance son aperçu. Journaux : /tmp/admin.log, /tmp/site.log.
git pull --rebase --autostash -q origin main || echo "main non repris : voir git status"
setsid nohup python3 admin/serveur.py > /tmp/admin.log 2>&1 < /dev/null &
setsid nohup bash -c "PORTOLEA_TRADUCTION_AUTO=0 python3 site/build.py && python3 site/serveur.py" > /tmp/site.log 2>&1 < /dev/null &
