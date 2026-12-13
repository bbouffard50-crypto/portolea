"""Photos et fonds de carte, hors Git, pour construire le site ailleurs que sur ce Mac (D076).

Usage : python3 etl/binaires.py publier
          Calcule l'inventaire {chemin : empreinte} de site/contenu/photos/*.webp et site/assets/carte/*.pmtiles et, s'il
          diffère de celui en ligne, publie fichiers et inventaire sur le projet Cloudflare Pages `portolea-binaires`
          (wrangler n'envoie que les fichiers nouveaux). Lancé par le crochet git qui pousse main (docs/DEPLOIEMENT.md).
        python3 etl/binaires.py recuperer
          Télécharge depuis ce projet les fichiers absents ou changés (la tâche de nuit, après son cache). Sortie 1 si un
          fichier manque en ligne.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MOTIFS = [("site/contenu/photos", "*.webp"), ("site/assets/carte", "*.pmtiles")]
PROJET = "portolea-binaires"
URL = os.environ.get("PORTOLEA_BINAIRES", f"https://{PROJET}.pages.dev")
INVENTAIRE = "binaires.json"


def empreinte(chemin):
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()[:16]


def inventaire(racine=RACINE):
    return {p.relative_to(racine).as_posix(): empreinte(p)
            for dossier, motif in MOTIFS for p in sorted((racine / dossier).glob(motif)) if p.is_file()}


def a_telecharger(local, distant):
    """Chemins de l'inventaire distant absents ou différents en local."""
    return sorted(c for c, h in distant.items() if local.get(c) != h)


def _curl(*args):
    return subprocess.run(["curl", "-fsSL", "--retry", "3", *args], capture_output=True, text=True)


def distant():
    r = _curl(f"{URL}/{INVENTAIRE}")
    return json.loads(r.stdout) if r.returncode == 0 else {}


def telecharger(chemins):
    config = "".join(f'url = "{URL}/{c}"\noutput = "{RACINE / c}"\n' for c in chemins)
    for c in chemins:
        (RACINE / c).parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["curl", "-fsSL", "--retry", "3", "--parallel", "--parallel-max", "16", "-K", "-"], input=config, text=True)
    if r.returncode:
        sys.exit(f"Téléchargement incomplet ({r.returncode})")


def publier():
    dist = distant()
    manque = sorted(c for c in dist if not (RACINE / c).is_file())
    if manque:  # une publication remplace tout : ce qui est en ligne et pas ici (photo préparée par l'admin en ligne, D096) reste
        telecharger(manque)
        print(f"{len(manque)} fichiers en ligne absents ici : téléchargés avant de publier.")
    inv = inventaire()
    if inv == dist:
        print("Inventaire inchangé : rien à publier.")
        return
    with tempfile.TemporaryDirectory() as tmp:
        for c in inv:
            (Path(tmp) / c).parent.mkdir(parents=True, exist_ok=True)
            try:
                os.link(RACINE / c, Path(tmp) / c)
            except OSError:
                shutil.copyfile(RACINE / c, Path(tmp) / c)
        (Path(tmp) / INVENTAIRE).write_text(json.dumps(inv, sort_keys=True), encoding="utf-8")
        (Path(tmp) / "_headers").write_text("/*\n  X-Robots-Tag: noindex\n", encoding="utf-8")
        subprocess.run(["npx", "--yes", "wrangler@4.20.0", "pages", "deploy", tmp, "--project-name", PROJET,
                        "--branch", "main", "--commit-dirty=true"], cwd=RACINE, check=True)
    print(f"{len(inv)} fichiers publiés sur {PROJET}.")


def recuperer():
    dist, local = distant(), {}
    if not dist:
        sys.exit(f"Inventaire introuvable sur {URL}")
    for c, h in dist.items():
        if (RACINE / c).is_file():
            local[c] = empreinte(RACINE / c)
    manque = a_telecharger(local, dist)
    if manque:
        telecharger(manque)
    print(f"{len(manque)} fichiers téléchargés, {len(dist) - len(manque)} déjà là.")


if __name__ == "__main__":
    {"publier": publier, "recuperer": recuperer}[sys.argv[1]]()
