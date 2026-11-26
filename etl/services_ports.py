"""Choix de l'admin sur les cinq services du bandeau d'un port (D013), écrits dans data/review/attributs-ports.csv (D052).

Usage : python3 etl/services_ports.py            réécrit le CSV des ports (comme python3 etl/attributs_ports.py)
  `run(maj)` : {lieu : {essence, gazole, eau, eau_tarif, douches, douches_tarif, toilettes, toilettes_tarif}} aux valeurs de
  l'admin (oui, non, ? ou vide = garder l'automatique ; gratuit, payant) → colonnes svc_<service> et svc_<service>_tarif du
  fondateur. Le fichier services-ports.csv n'existe plus : le formulaire complet des ports arrive avec le lot 3.
"""
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import attributs_port  # noqa: E402
import attributs_ports  # noqa: E402
import services_port  # noqa: E402

CHAMPS = [c for cle, _, _, tarif in services_port.SERVICES for c in ([cle, f"{cle}_tarif"] if tarif else [cle])]


def vers_referentiel(choix):
    """{champ du référentiel : valeur} d'un choix de l'admin ; une valeur vide ou « ? » retire la colonne du fondateur ('')."""
    o = {}
    for cle, svc in attributs_port.LEGACY.items():
        if cle in choix:
            o[f"svc_{svc}"] = attributs_port.PRESENCE_LEGACY.get(choix[cle], "")
        if f"{cle}_tarif" in choix and svc in attributs_port.referentiel.SERVICES_PONTON:
            o[f"svc_{svc}_tarif"] = attributs_port.TARIF_LEGACY.get(choix[f"{cle}_tarif"], "")
    return o


def run(maj=None):
    """`maj` : {lieu : choix de l'admin}, fondus dans les colonnes du fondateur du CSV des ports (admin/serveur.py)."""
    chemin = services_port.CORRECTIONS
    fondateur = attributs_port.corrections(chemin)
    for cle, choix in (maj or {}).items():
        ligne = dict(fondateur.get(cle, {}))
        for k, v in vers_referentiel(choix).items():
            if v:
                ligne[k] = v
            else:
                ligne.pop(k, None)
        fondateur[cle] = ligne
    n = attributs_ports.ecrire(fondateur, chemin)
    print(f"{n} ports dans {chemin.relative_to(RACINE) if chemin.is_relative_to(RACINE) else chemin}")


if __name__ == "__main__":
    run()
