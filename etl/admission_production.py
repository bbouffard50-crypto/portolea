"""Fiches admises en production (D130) : mesure chaque fiche au seuil de Point Bay et tient site/contenu/fiches-production.json.

Usage : python3 etl/admission_production.py              mesure, écrit data/review/seuil-fiches.csv, admet les fiches complètes
        python3 etl/admission_production.py --amorcer    ajoute d'abord les fiches en ligne (registre de production,
                                                         branche donnees : maj-fiches.json)
        python3 etl/admission_production.py --sans-admettre   mesure seulement
La liste ne fait que grandir : une fiche en ligne y reste pendant sa complétion. Sans appel de modèle.
"""
import argparse
import csv
import json
import os
import subprocess
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
os.environ.pop("PORTOLEA_CIBLE", None)  # mesurer toutes les fiches, jamais la seule liste admise
sys.path.insert(0, str(RACINE / "site"))
import completude  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402

SORTIE = RACINE / "data/review/seuil-fiches.csv"
COLONNES = ["lieu", "nom", "type", "url", "admise", "complete", "manque", "texte", "score", "faits", "source", "histoire",
            "photos", "videos"]


def en_ligne(d):
    """Les clés des fiches du registre de production (adresses FR de maj-fiches.json, branche donnees)."""
    brut = subprocess.run(["git", "show", "origin/donnees:maj-fiches.json"], cwd=RACINE, capture_output=True, text=True,
                          check=True).stdout
    # D124 : le registre des adresses publiées donne la clé d'une adresse, même renommée depuis (D128)
    registre = json.loads((RACINE / "site/contenu/adresses-publiees.json").read_text(encoding="utf-8"))
    par_url = {**{u: i[2:] for u, i in registre.items() if i.startswith("l:")}, **{u: k for k, u in d["chemins_lieux"].items()}}
    return {par_url[u] for u in json.loads(brut) if u in par_url}


def mesures(d, cles=None):
    photos, videos = fiche_auto.photos_validees(), fiche_auto.videos_validees()
    sources = completude.sources_lieu()
    for lieu in fiche_auto.escales(d, set()):
        k = lieu["ext_key"]
        if cles is not None and k not in cles:
            continue
        nom = fiche_auto.nom_fiche(d, lieu)
        fiche = fiche_auto.construire(d, lieu, [], photos.get(k, []), videos.get(k, []))
        _, score = page_lieu.score_du_lieu(d, nom, fiche)
        m = completude.mesurer(d, lieu, fiche, score, sources.get(k, 0))
        yield {"lieu": k, "nom": fiche["nom"], "type": lieu["type"], "url": d["chemins_lieux"][k],
               "manque": " ".join(c for c in completude.BLOQUANTS if not m[f"{c}_ok"]), **m}


def run(amorcer=False, admettre=True):
    d = donnees.charger()
    admises = completude.admises()
    if amorcer:
        admises |= en_ligne(d)
    rows = list(mesures(d))
    if admettre:
        admises |= {r["lieu"] for r in rows if r["complete"]}
        completude.ADMISES.write_text(json.dumps(sorted(admises), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    for r in rows:
        r["admise"] = "oui" if r["lieu"] in admises else ""
        r["complete"] = "oui" if r["complete"] else ""
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    for t in ("mouillage", "port_marina"):
        r_t = [r for r in rows if r["type"] == t]
        manque = Counter(c for r in r_t for c in r["manque"].split())
        print(f"{t} : {len(r_t)} fiches, {sum(1 for r in r_t if r['complete'])} complètes, "
              f"{sum(1 for r in r_t if r['admise'])} admises ; manque : " + ", ".join(f"{c} {n}" for c, n in manque.most_common()))
    print(f"Sur dev seulement (ni admises ni complètes) : {sum(1 for r in rows if not r['admise'])}")
    print(f"→ {SORTIE.relative_to(RACINE)}, {completude.ADMISES.relative_to(RACINE)} ({len(admises)} lieux)")
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--amorcer", action="store_true")
    p.add_argument("--sans-admettre", action="store_true")
    a = p.parse_args()
    run(a.amorcer, not a.sans_admettre)
