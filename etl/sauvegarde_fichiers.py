"""Copie de tous les fichiers du stockage Supabase (photos des membres, logos), pour la sauvegarde de nuit (MEP étape 8).

Usage : python3 etl/sauvegarde_fichiers.py DOSSIER
  Lit PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE (environnement, sinon .env) ; écrit DOSSIER/<seau>/<chemin>
  et DOSSIER/inventaire.json ({seau : nombre de fichiers}). Lecture seule : rien n'est modifié dans Supabase.
"""
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent


def reglage(nom):
    if os.environ.get(nom):
        return os.environ[nom]
    for ligne in (RACINE / ".env").read_text(encoding="utf-8").splitlines():
        cle, egal, valeur = ligne.partition("=")
        if egal and cle.strip() == nom:
            return valeur.strip()
    raise SystemExit(f"{nom} manquant")


URL, CLE = reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), reglage("PORTOLEA_SUPABASE_SERVICE")
ENTETES = {"apikey": CLE, **({"Authorization": f"Bearer {CLE}"} if CLE.startswith("eyJ") else {})}  # ancienne clé JWT


def appel(chemin, corps=None):
    requete = urllib.request.Request(URL + chemin, data=json.dumps(corps).encode() if corps is not None else None,
                                     headers={**ENTETES, "Content-Type": "application/json"})
    with urllib.request.urlopen(requete, timeout=60) as r:
        return r.read()


def fichiers(seau, prefixe=""):
    """Chemins de tous les fichiers du seau (les dossiers n'ont pas d'id : on y descend)."""
    debut = 0
    while True:
        lot = json.loads(appel(f"/storage/v1/object/list/{seau}", {"prefix": prefixe, "limit": 1000, "offset": debut}))
        for entree in lot:
            chemin = f"{prefixe}{entree['name']}"
            if entree.get("id"):
                yield chemin
            else:
                yield from fichiers(seau, chemin + "/")
        if len(lot) < 1000:
            return
        debut += 1000


def main(dossier):
    dossier = Path(dossier)
    inventaire = {}
    for seau in json.loads(appel("/storage/v1/bucket")):
        nom = seau["name"]
        inventaire[nom] = 0
        for chemin in fichiers(nom):
            cible = dossier / nom / chemin
            cible.parent.mkdir(parents=True, exist_ok=True)
            cible.write_bytes(appel(f"/storage/v1/object/authenticated/{nom}/{urllib.parse.quote(chemin)}"))
            inventaire[nom] += 1
    (dossier / "inventaire.json").write_text(json.dumps(inventaire, ensure_ascii=False, indent=1), encoding="utf-8")
    print("Fichiers copiés :", inventaire)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "sauvegarde-fichiers")
