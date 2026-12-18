"""Mises en relation (D119) : clics vers une clearance ou une réservation de place, par jour, société (domaine) et fiche.

Lit l'espace KV « SORTIES » (rempli par functions/api/sortie.js) avec wrangler, écrit data/analytics/mises-en-relation.csv
(une ligne par jour) et affiche le total par mois et par société : le chiffre à donner à une société (« N marins sont passés par Portolea »).
Usage : python3 etl/sorties_rapport.py [AAAA-MM]
"""
import csv
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

ESPACE = "3a88c5d7f42f4bc3b41c69ceec34ee75"  # KV SORTIES, lié au projet Pages portolea en production
SORTIE = Path(__file__).resolve().parent.parent / "data/analytics/mises-en-relation.csv"


def lignes(cles):
    """[{nom, metadata:{n}}] de wrangler → [(jour, demarche, domaine, fiche, clics)], triées."""
    out = []
    for c in cles:
        morceaux = c["name"].split("|")
        if len(morceaux) == 4:
            out.append((*morceaux, int((c.get("metadata") or {}).get("n", 0))))
    return sorted(out)


def par_societe(rangs, mois=None):
    """Counter {(mois, démarche, domaine): clics}."""
    total = Counter()
    for j, d, s, _, n in rangs:
        if not mois or j[:7] == mois:
            total[(j[:7], d, s)] += n
    return total


def main():
    mois = sys.argv[1] if len(sys.argv) > 1 else None
    brut = subprocess.run(["npx", "-y", "wrangler@4.20.0", "kv", "key", "list", "--namespace-id", ESPACE, "--remote"],
                          capture_output=True, text=True, check=True).stdout
    rangs = lignes(json.loads(brut[brut.index("["):]))
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["jour", "demarche", "societe", "fiche", "clics"])
        w.writerows(rangs)
    for (m, d, s), n in sorted(par_societe(rangs, mois).items()):
        print(f"{m}  {d:<12} {s:<40} {n}")
    print(f"→ {SORTIE.relative_to(SORTIE.parent.parent.parent)} ({len(rangs)} lignes)")


if __name__ == "__main__":
    main()
