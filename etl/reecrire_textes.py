"""Textes uniques (D036) : liste des blocs des guides encore publiés tels quels, export par lots, import contrôlé.

Usage : python3 etl/reecrire_textes.py                    état : blocs à réécrire, réécritures en place, défauts
        python3 etl/reecrire_textes.py exporter DOSSIER N  lots de N blocs (JSON) à réécrire, dans DOSSIER
        python3 etl/reecrire_textes.py importer F1 F2 …   réponses [{cle, texte}] ; seules celles sans défaut sont gardées
Un bloc : une colonne d'un passage de guide, un texte de secteur, la phrase réglementaire d'un mouillage, ou une
description réécrite (D025) restée trop proche de son original. La réécriture est rédactionnelle (LLM ou fondateur) ;
ce script ne fait que choisir, vérifier (site/textes_uniques.defauts) et ranger.
"""
import csv
import json
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import textes_uniques as tu  # noqa: E402


def _propre(texte):
    return am.nettoyer(texte)


def blocs():
    """{cle : bloc} des textes que les fiches publieraient encore tels quels (ou presque) depuis les guides."""
    d = donnees.charger()
    res = {}

    def ajouter(cle, genre, lieu, titre, a_reecrire, reference):
        if cle not in res:
            res[cle] = {"cle": cle, "genre": genre, "lieu": lieu, "titre": titre, "texte": a_reecrire, "reference": reference}

    for lieu in fiche_auto.escales(d, set()):
        k, src = lieu["ext_key"], fiche_auto.passages().get(lieu["ext_key"])
        if not src:
            continue
        nom = fiche_auto.nom_affiche(d, lieu)
        p = fiche_auto.reecrit(src, fiche_auto.descriptions().get(k)) if lieu["type"] == "mouillage" else src
        for i, (titre, texte) in enumerate(p["colonnes"]):
            if not texte:
                continue
            origine = _propre(src["colonnes"][i][1])
            if texte == src["colonnes"][i][1]:
                ajouter(tu.empreinte(texte), "colonne", nom, titre, origine, origine)
            elif tu.defauts(origine, _propre(texte)):  # réécriture D025 trop proche : on repart de l'original
                ajouter(tu.empreinte(texte), "colonne", nom, titre, origine, origine)
        for titre, lignes in p["contexte"]:
            brut = "\n".join(lignes)
            ajouter(tu.empreinte(brut), "secteur", nom, titre, "\n".join(_propre(x) for x in lignes), _propre(" ".join(lignes)))
        if lieu["type"] == "mouillage":
            a = am.attributs(k, src)
            phrase = a.get("statut_detail", "")
            if phrase and "statut_detail" not in a["_fondateur"] and " ".join(phrase.split()) in " ".join(_propre(src["colonnes"][0][1]).split()):
                ajouter(tu.empreinte(phrase), "phrase", nom, "Réglementation", phrase, phrase)
    return res


def etat():
    tous, faits = blocs(), tu.lire()
    restants = [b for c, b in tous.items() if c not in faits]
    print(f"{len(tous)} blocs, {len(tous) - len(restants)} réécrits, {len(restants)} à réécrire "
          f"({sum(len(b['texte']) for b in restants)} caractères)")
    return restants


def exporter(dossier, n):
    dossier = Path(dossier)
    dossier.mkdir(parents=True, exist_ok=True)
    restants = etat()
    for i in range(0, len(restants), n):
        lot = [{"cle": b["cle"], "genre": b["genre"], "lieu": b["lieu"], "titre": b["titre"], "texte": b["texte"]} for b in restants[i:i + n]]
        (dossier / f"lot-{i // n + 1:02d}.json").write_text(json.dumps(lot, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{-(-len(restants) // n)} lots dans {dossier}")


def importer(fichiers):
    tous, faits = blocs(), tu.lire()
    refus = []
    for f in fichiers:
        for r in json.loads(Path(f).read_text(encoding="utf-8")):
            b = tous.get(r.get("cle"))
            if not b:
                continue
            texte = r["texte"].strip()
            if b["genre"] == "secteur" and texte.count("\n") != b["texte"].count("\n"):
                refus.append((b, texte, ["nombre de lignes différent"]))
                continue
            d = tu.defauts(b["reference"], texte)
            if d:
                refus.append((b, texte, d))
                continue
            faits[b["cle"]] = {"cle": b["cle"], "genre": b["genre"], "lieu": b["lieu"], "titre": b["titre"], "source": b["texte"],
                               "texte": texte, "similarite": tu.similarite(b["reference"], texte),
                               "suite": tu.plus_longue_suite(b["reference"], texte), "date": date.today().isoformat()}
    tu.FICHIER.parent.mkdir(parents=True, exist_ok=True)
    with tu.FICHIER.open("w", encoding="utf-8", newline="") as h:
        w = csv.DictWriter(h, tu.COLONNES)
        w.writeheader()
        w.writerows(sorted(faits.values(), key=lambda r: (r["lieu"], r["cle"])))
    tu.reecritures.cache_clear()
    print(f"{len(faits)} réécritures rangées ; {len(refus)} refusées")
    for b, texte, d in refus:
        print(f"  REFUS {b['cle']} {b['lieu']} — {'; '.join(d)}")
    return refus


if __name__ == "__main__":
    if sys.argv[1:2] == ["exporter"]:
        exporter(sys.argv[2], int(sys.argv[3]))
    elif sys.argv[1:2] == ["importer"]:
        importer(sys.argv[2:])
    else:
        etat()
