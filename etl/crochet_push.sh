#!/bin/sh
# Crochet git « reference-transaction » (D076) : après chaque commit sur main, quelle que soit la façon de commiter
# (git commit, commit-tree + update-ref), publie les photos et fonds de carte changés puis pousse main vers GitHub,
# en arrière-plan. Journal : data/admin/push.log. Installation : ln -s ../../etl/crochet_push.sh .git/hooks/reference-transaction
[ "$1" = committed ] || exit 0
grep -q " refs/heads/main$" || exit 0
racine=$(git rev-parse --show-toplevel)
(
  cd "$racine" || exit 0
  date -u +"%F %T publication des photos et fonds de carte"
  python3 etl/binaires.py publier
  git push origin main
) >> "$racine/data/admin/push.log" 2>&1 < /dev/null &
exit 0
