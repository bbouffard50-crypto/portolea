"""Lien de connexion du compte de test « recette » (D087, docs/RECETTE.md), sans e-mail ni fournisseur OAuth.

Usage : python3 recette/connexion.py [https://dev.portolea.com] [/fr/itineraires/nouveau/]
  Affiche un lien magique à usage unique (clé de service de .env, API d'administration de Supabase) qui ouvre l'espace membre,
  ou la page donnée en second (D097 : la connexion ramène sur la page itinéraire). Crée le compte s'il n'existe plus : il
  écrit alors dans la base commune à dev et à la production, donc seulement avec le oui du fondateur (docs/RECETTE.md).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
EMAIL = "bbouffard50+recette@gmail.com"


def env():
    valeurs = dict(os.environ)
    for ligne in (RACINE / ".env").read_text(encoding="utf-8").splitlines():
        cle, egal, valeur = ligne.partition("=")
        if egal and not cle.startswith("#"):
            valeurs.setdefault(cle.strip(), valeur.strip())
    return valeurs


def lien(site, chemin="/fr/compte/"):
    e = env()
    cle = e["PORTOLEA_SUPABASE_SERVICE"]
    entetes = ["-H", f"apikey: {cle}", "-H", "Content-Type: application/json"]
    if cle.startswith("eyJ"):
        entetes += ["-H", f"Authorization: Bearer {cle}"]
    corps = json.dumps({"type": "magiclink", "email": EMAIL, "redirect_to": site.rstrip("/") + chemin})
    r = subprocess.run(["curl", "-sS", "-X", "POST", *entetes, "-d", corps, e["PORTOLEA_SUPABASE_URL"] + "/auth/v1/admin/generate_link"],
                       capture_output=True, text=True, check=True)
    d = json.loads(r.stdout)
    return d.get("action_link") or d["properties"]["action_link"]


if __name__ == "__main__":
    print(lien(sys.argv[1] if len(sys.argv) > 1 else "https://dev.portolea.com", *sys.argv[2:3]))
