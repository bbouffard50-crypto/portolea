"""Bibliothèques de carte hébergées par le site (CLAUDE.md §4 : aucune ressource externe en production).

Usage : python3 etl/vendor.py
  Lit les versions et les empreintes figées dans site/assets/carte.js (BIBLIOTHEQUES, D010), télécharge chaque fichier
  depuis jsDelivr par curl, vérifie son empreinte SHA-256 et l'écrit dans site/assets/vendor/<paquet>@<version>/dist/<fichier>,
  que site/build.py copie tel quel dans dist/assets/vendor/ (carte.js les charge depuis là). À relancer après un changement
  de version dans carte.js ; un fichier déjà présent et conforme n'est pas retéléchargé.
"""
import base64
import hashlib
import re
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
CARTE_JS = RACINE / "site/assets/carte.js"
SORTIE = RACINE / "site/assets/vendor"
SOURCE = "https://cdn.jsdelivr.net/npm/"
USER_AGENT = "portolea-etl/0.1"


def bibliotheques(script=None):
    """[(chemin npm « paquet@version/dist/fichier.js », empreinte « sha256-… »)] déclarés dans carte.js."""
    texte = script if script is not None else CARTE_JS.read_text(encoding="utf-8")
    bloc = re.search(r"var BIBLIOTHEQUES = \[(.*?)\n  \];", texte, re.S)
    if not bloc:
        raise ValueError("carte.js : BIBLIOTHEQUES introuvable")
    return re.findall(r"\['([^']+)', '(sha256-[A-Za-z0-9+/]+=*)'\]", bloc.group(1))


def conforme(octets, empreinte):
    return "sha256-" + base64.b64encode(hashlib.sha256(octets).digest()).decode("ascii") == empreinte


def telecharger(chemin):
    res = subprocess.run(["curl", "-sS", "--fail", "-L", "-m", "120", "-A", USER_AGENT, SOURCE + chemin], capture_output=True, check=True)
    return res.stdout


def run(sortie=SORTIE, script=None, telecharger_=telecharger):
    """Écrit chaque bibliothèque manquante ou non conforme ; renvoie {chemin npm : « gardé » | « écrit »}."""
    etats = {}
    for chemin, empreinte in bibliotheques(script):
        cible = sortie / chemin
        if cible.exists() and conforme(cible.read_bytes(), empreinte):
            etats[chemin] = "gardé"
            continue
        octets = telecharger_(chemin)
        if not conforme(octets, empreinte):
            raise ValueError(f"{chemin} : empreinte différente de celle de carte.js, fichier non écrit")
        cible.parent.mkdir(parents=True, exist_ok=True)
        cible.write_bytes(octets)
        etats[chemin] = "écrit"
    return etats


if __name__ == "__main__":
    try:
        for chemin, etat in run().items():
            print(f"{etat:6} {SORTIE.relative_to(RACINE)}/{chemin}")
    except (ValueError, subprocess.CalledProcessError) as erreur:
        sys.exit(f"vendor.py : {erreur}")
