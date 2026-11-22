"""Fichier de relecture des services des ports : data/review/services-ports.csv.

Usage : python3 etl/services_ports.py
  Une ligne par fiche de port. Les colonnes « _auto » sont recalculées à chaque lancement (site officiel, guides et OpenStreetMap,
  site/services_port.py) ; les colonnes sans suffixe sont celles du fondateur, gardées telles quelles, et priment sur la fiche.
  Valeurs : oui, non, ? (à confirmer) ; tarifs : gratuit, payant. Laisser vide pour garder la valeur automatique.
"""
import csv
import json
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import services_port  # noqa: E402

CHAMPS = [c for cle, _, _, tarif in services_port.SERVICES for c in ([cle, f"{cle}_tarif"] if tarif else [cle])]
COLONNES = ["lieu", "nom"] + [c for champ in CHAMPS for c in (f"{champ}_auto", champ)]


def run(maj=None):
    """`maj` : {lieu : colonnes du fondateur}, qui remplacent les siennes (admin/serveur.py)."""
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    fondateur = {**services_port.corrections(), **(maj or {})}
    officiels = services_port.officiels()
    lignes = []
    for lieu in fiche_auto.escales(d, redigees):
        if lieu["type"] != "port_marina":
            continue
        auto = services_port.automatique(fiche_auto.passages().get(lieu["ext_key"]), fiche_auto.nom_fiche(d, lieu),
                                         officiels.get(lieu["ext_key"]))
        ligne = {"lieu": lieu["ext_key"], "nom": fiche_auto.nom_affiche(d, lieu), **fondateur.get(lieu["ext_key"], {})}
        for cle, (valeur, tarif) in auto.items():
            ligne[f"{cle}_auto"] = valeur
            if f"{cle}_tarif" in CHAMPS:
                ligne[f"{cle}_tarif_auto"] = tarif
        lignes.append(ligne)
    vus = {ligne["lieu"] for ligne in lignes}
    lignes += [{"lieu": cle, "nom": "", **v} for cle, v in fondateur.items() if cle not in vus and v]  # port en brouillon : gardé
    services_port.CORRECTIONS.parent.mkdir(parents=True, exist_ok=True)
    with services_port.CORRECTIONS.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(lignes)
    print(f"{len(lignes)} ports dans {services_port.CORRECTIONS.relative_to(RACINE)}")


if __name__ == "__main__":
    run()
