"""Lance un script de collecte et le note dans data/admin/executions.jsonl, lu par la vue « Sources » de l'admin.

Usage : python3 etl/lancer.py meteo.py [arguments du script…]     (ou .venv/bin/python etl/lancer.py fond_carte.py escales)
  Une ligne par passage : script, arguments, début, durée, code de sortie, fichiers écrits ou modifiés pendant le passage.
  Lancé sans ce script, un passage reste visible dans l'admin par la date de ses fichiers, sans durée ni code de sortie.
"""
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
JOURNAL = RACINE / "data/admin/executions.jsonl"
SUIVIS = ("data", "site/contenu", "site/assets/carte")


def _instantane():
    return {p: p.stat().st_mtime for d in SUIVIS for p in (RACINE / d).rglob("*") if p.is_file()}


def lancer(script, args):
    avant, debut = _instantane(), time.time()
    code = subprocess.call([sys.executable, str(RACINE / "etl" / script), *args], cwd=RACINE)
    apres = _instantane()
    ecrits = sorted(os.path.relpath(p, RACINE) for p, t in apres.items() if avant.get(p) != t)
    ligne = {"script": script, "args": args, "debut": datetime.fromtimestamp(debut, timezone.utc).isoformat(),
             "duree_s": round(time.time() - debut, 1), "code": code, "fichiers": len(ecrits), "exemples": ecrits[:20]}
    JOURNAL.parent.mkdir(parents=True, exist_ok=True)
    with JOURNAL.open("a", encoding="utf-8") as f:
        f.write(json.dumps(ligne, ensure_ascii=False) + "\n")
    return code


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    sys.exit(lancer(sys.argv[1], sys.argv[2:]))
