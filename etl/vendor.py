"""Bibliothèques hébergées par le site (CLAUDE.md §4 : aucune ressource externe en production).

Usage : python3 etl/vendor.py
  Carte : lit les versions et les empreintes figées dans site/assets/carte.js (BIBLIOTHEQUES, D010), télécharge chaque fichier
  depuis jsDelivr par curl, vérifie son empreinte SHA-256 et l'écrit dans site/assets/vendor/<paquet>@<version>/dist/<fichier>,
  que site/build.py copie tel quel dans dist/assets/vendor/ (carte.js les charge depuis là). À relancer après un changement
  de version dans carte.js ; un fichier déjà présent et conforme n'est pas retéléchargé.
  Lecture des papiers (D099, audit D100) : Tesseract.js, son worker, les cœurs wasm et le modèle anglais, versions et
  empreintes figées dans TESSERACT ci-dessous, écrits dans site/assets/vendor/tesseract/ (papiers.js les charge depuis là ;
  version affichée dans site/pages/credits.html).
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
TESSERACT_JS = "7.0.0"
TESSERACT_CORE = "7.0.0"
TESSDATA_FAST = "4.1.0"
# [(adresse complète, nom dans site/assets/vendor/tesseract/, empreinte « sha256-… » en base64)]
TESSERACT = [
    (f"{SOURCE}tesseract.js@{TESSERACT_JS}/dist/tesseract.min.js", "tesseract.min.js", "sha256-AAwn2c0N72Vfd7NscqOJwKsTeTqjHLTXqrVtCcCvvH4="),
    (f"{SOURCE}tesseract.js@{TESSERACT_JS}/dist/worker.min.js", "worker.min.js", "sha256-V2t99+M5PhN+UYSTV8mttT/nrBu2m/oGzz1hUg8YLG0="),
    (f"{SOURCE}tesseract.js-core@{TESSERACT_CORE}/tesseract-core-lstm.wasm.js", "tesseract-core-lstm.wasm.js", "sha256-7vX4svjiDhUGgLIK2uxKYLq6/uOtvoqUWDyB/uRuhoA="),
    (f"{SOURCE}tesseract.js-core@{TESSERACT_CORE}/tesseract-core-simd-lstm.wasm.js", "tesseract-core-simd-lstm.wasm.js", "sha256-xYtGpMeWwLivzPd1kdW4dbaJa0XUArvOjKpvU2JEezg="),
    (f"{SOURCE}tesseract.js-core@{TESSERACT_CORE}/tesseract-core-relaxedsimd-lstm.wasm.js", "tesseract-core-relaxedsimd-lstm.wasm.js", "sha256-hhpTbPnvjmPLZE1XurOcOI8399a29gAkt0HF9rOaWbM="),
    (f"https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/{TESSDATA_FAST}/eng.traineddata", "eng.traineddata", "sha256-fUMivSp3SXJIeWg/w5EstULxmQbIO8waUhMlVkJxcLI="),
]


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
    adresse = chemin if chemin.startswith("https://") else SOURCE + chemin
    res = subprocess.run(["curl", "-sS", "--fail", "-L", "-m", "300", "-A", USER_AGENT, adresse], capture_output=True, check=True)
    return res.stdout


def run(sortie=SORTIE, script=None, telecharger_=telecharger, tesseract=TESSERACT):
    """Écrit chaque bibliothèque manquante ou non conforme ; renvoie {chemin npm ou tesseract/<nom> : « gardé » | « écrit »}."""
    etats = {}
    fichiers = [(chemin, chemin, empreinte) for chemin, empreinte in bibliotheques(script)]
    fichiers += [(adresse, f"tesseract/{nom}", empreinte) for adresse, nom, empreinte in tesseract]
    for adresse, chemin, empreinte in fichiers:
        cible = sortie / chemin
        if cible.exists() and conforme(cible.read_bytes(), empreinte):
            etats[chemin] = "gardé"
            continue
        octets = telecharger_(adresse)
        if not conforme(octets, empreinte):
            raise ValueError(f"{chemin} : empreinte différente de celle attendue, fichier non écrit")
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
