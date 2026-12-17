"""Couverture des sites de référence par fiche (D106) : de quoi mettre chaque fiche à jour en relisant ses sources.

Usage : python3 etl/couverture_sources.py [--manques FICHIER.csv]
  Pour chaque fiche (port ou mouillage), cherche dans data/review/sources-reference.csv, à son niveau ou hérité de son île,
  de son archipel, de sa région et de son pays :
    - port : le site du port ou de la marina (fiche de port seulement, niveau lieu) ;
    - tourisme : l'office de tourisme (lieu, île… pays) ;
    - evenements : le site d'événements (lieu, île… pays).
  Une source compte si elle est suivie et ouverte (actif, verifie, valide) ; a_verifier, bloque et mort sont comptés à part.
  --manques : écrit une ligne par fiche et par genre manquant (pour la recherche).
"""
import csv
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))

SOURCES = RACINE / "data/review/sources-reference.csv"
BONS = {"actif", "verifie", "valide"}
GENRES = ("port", "tourisme", "evenements")


def chaine(zone, par_cle):
    """Clés de la zone et de ses parents (île → archipel → région → pays)."""
    out = []
    while zone:
        out.append(zone)
        zone = par_cle.get(zone, {}).get("parent")
    return out


def couverture(lieux, par_cle, lignes):
    """[{fiche, type, pays, port, tourisme, evenements}] : pour chaque genre, '' (sans objet), 'ok', 'a_verifier', 'bloque',
    'mort' ou 'absent' (le meilleur statut trouvé)."""
    par = {}
    for x in lignes:
        par.setdefault((x["cle"], x["genre"]), []).append(x["statut"])
    rang = ["ok", "a_verifier", "bloque", "mort", "absent"]
    out = []
    for l in lieux:
        zones = chaine(l["zone_key"], par_cle)
        pays = par_cle.get(l["zone_key"], {}).get("pays", "")
        r = {"fiche": l["ext_key"], "nom": l["nom"], "type": l["type"], "pays": pays}
        for g in GENRES:
            if g == "port" and l["type"] != "port_marina":
                r[g] = ""
                continue
            cles = [l["ext_key"]] + ([] if g == "port" else zones)
            statuts = {("ok" if s in BONS else s) for c in cles for s in par.get((c, g), ())} - {"ecarte"}
            r[g] = min(statuts | {"absent"}, key=rang.index)
        out.append(r)
    return out


def rapport(resultats, lignes):
    print(f"{len(resultats)} fiches")
    for g in GENRES:
        c = Counter(r[g] for r in resultats if r[g])
        n = sum(c.values())
        print(f"  {g:11} ok {c['ok']}/{n} ({100 * c['ok'] // max(n, 1)} %) · a_verifier {c['a_verifier']} · bloque {c['bloque']}"
              f" · mort {c['mort']} · absent {c['absent']}")
    complet = sum(all(r[g] in ("", "ok") for g in GENRES) for r in resultats)
    print(f"  fiches complètes (les trois) : {complet}/{len(resultats)}")
    s = Counter(x["statut"] for x in lignes)
    print("Liens : " + ", ".join(f"{k} {v}" for k, v in s.most_common()) + f" (total {len(lignes)})")
    par_pays = {}
    for r in resultats:
        p = par_pays.setdefault(r["pays"], [0, 0])
        p[0] += 1
        p[1] += all(r[g] in ("", "ok") for g in GENRES)
    print("Complètes par pays : " + ", ".join(f"{p} {c[1]}/{c[0]}" for p, c in sorted(par_pays.items())))


def main():
    import donnees
    import fiche_auto
    d = donnees.charger()
    lieux = list(fiche_auto.escales(d, set()))
    with open(SOURCES, newline="", encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    resultats = couverture(lieux, d["par_cle"], lignes)
    rapport(resultats, lignes)
    if "--manques" in sys.argv:
        chemin = Path(sys.argv[sys.argv.index("--manques") + 1])
        with open(chemin, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["fiche", "nom", "type", "pays", "zone", "genre", "etat"])
            zones = {l["ext_key"]: l["zone_key"] for l in lieux}
            for r in resultats:
                for g in GENRES:
                    if r[g] not in ("", "ok"):
                        w.writerow([r["fiche"], r["nom"], r["type"], r["pays"], zones[r["fiche"]], g, r[g]])


if __name__ == "__main__":
    main()
