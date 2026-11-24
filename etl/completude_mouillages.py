"""Complétude des fiches de mouillage (D024) : data/review/completude-mouillages.csv et un résumé.

Usage : python3 etl/completude_mouillages.py
Une ligne par mouillage, une colonne par rubrique du gabarit unique : « oui » quand la fiche a de quoi la remplir
(critères D016 toutes sources confondues, rose d'abri, services, à terre, à voir, photos, vidéos), vide sinon.
Le résumé dit, par rubrique, combien de fiches la remplissent, et par zone, combien de fiches sont complètes.
"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import attributs_mouillage as am  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402

SORTIE = RACINE / "data/review/completude-mouillages.csv"
# D029 : faits utiles et dix critères à saisir ; les six critères calculés se mesurent par leurs faits (fond, secteurs, prix, autour)
CRITERES = ("amarrage", "fond", "profondeur", "statut", "abri_de", "prix_montant", "roulis", "approche", "surete", "calme",
            "affluence", "eau", "nuisances", "plage", "fonds_marins", "paysage", "activites")
BATEAUX = ("tirant_max", "longueur_max", "maree")
RUBRIQUES = list(CRITERES) + ["bateaux", "abri_secteurs", "services", "terre", "voir", "photos", "videos"]
COLONNES = ["lieu", "nom", "zone", "redigee", "relu"] + RUBRIQUES


def redigees():
    """{lieu : fiche rédigée} de site/contenu/lieux/."""
    res = {}
    for chemin in sorted((RACINE / "site/contenu/lieux").glob("*.json")):
        fiche = json.loads(chemin.read_text(encoding="utf-8"))
        res[fiche["lieu"]] = fiche
    return res


def lignes():
    d = donnees.charger()
    fiches = redigees()
    photos, videos = fiche_auto.photos_validees(), fiche_auto.videos_validees()
    faits_web = am.web_rubriques()
    fondateur = am.corrections()
    for lieu in fiche_auto.escales(d, set()):
        if lieu["type"] != "mouillage":
            continue
        cle = lieu["ext_key"]
        z = d["par_cle"][lieu["zone_key"]]
        zone = donnees.imp.PAYS[z["pays"]] if z["niveau"] == "pays" else f'{donnees.imp.PAYS[z["pays"]]} · {z["nom"]}'
        passage = fiche_auto.passages().get(cle)
        fiche = fiches.get(cle) or fiche_auto.construire(d, lieu, [], photos.get(cle, []), videos.get(cle, []))
        a = am.attributs(cle, passage, fondateur, redige=fiche.get("criteres"))
        abrites, exposes = page_lieu.abri_secteurs(fiche, a)
        guide = page_lieu.bloc_guide(fiche, z["nom"])
        web = faits_web.get(cle, {})
        ligne = {"lieu": cle, "nom": fiche["nom"], "zone": zone, "redigee": "oui" if cle in fiches else "",
                 "relu": fondateur.get(cle, {}).get("relu", "")}
        for c in CRITERES:
            ligne[c] = "oui" if a.get(c) else ""
        ligne["activites"] = "oui" if a.get("activites") or fiche.get("activites") else ""
        ligne["bateaux"] = "oui" if any(a.get(c) for c in BATEAUX) else ""
        ligne["abri_secteurs"] = "oui" if abrites or exposes else ""
        ligne["services"] = "oui" if fiche["services"] or web.get("services") or guide["services"] else ""
        ligne["terre"] = "oui" if fiche["a_terre"] or web.get("terre") or guide["terre"] else ""
        ligne["voir"] = "oui" if fiche["a_voir"] or fiche.get("activites") or web.get("voir") else ""
        ligne["photos"] = "oui" if fiche.get("photos") else ""
        ligne["videos"] = "oui" if fiche.get("videos") else ""
        yield ligne


def resume(rows):
    n = len(rows)
    o = [f"{n} mouillages, {sum(1 for r in rows if r['redigee'])} fiches rédigées, {sum(1 for r in rows if r['relu'] == 'oui')} relues."]
    for c in RUBRIQUES:
        rempli = sum(1 for r in rows if r[c])
        o.append(f"  {c:14} {rempli:4}/{n}  {100 * rempli // n:3} %")
    par_zone = Counter(r["zone"].split(" · ")[0] for r in rows)
    completes = Counter(r["zone"].split(" · ")[0] for r in rows if all(r[c] for c in RUBRIQUES))
    o.append("Fiches complètes par pays : " + ", ".join(f"{pays} {completes[pays]}/{total}" for pays, total in par_zone.most_common()))
    return "\n".join(o)


def run():
    rows = list(lignes())
    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(rows)
    print(resume(rows))
    print(f"→ {SORTIE.relative_to(RACINE)}")
    return rows


if __name__ == "__main__":
    run()
