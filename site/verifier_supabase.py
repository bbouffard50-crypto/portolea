"""Vérifie que le projet Supabase du compte membre (D038, docs/SUPABASE.md) est prêt.

Usage : python3 site/verifier_supabase.py
Lit PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_CLE (environnement, sinon .env) et contrôle, avec la seule clé publique :
  1. le projet répond et la clé est acceptée ;
  2. les fournisseurs de connexion attendus sont activés ;
  3. la migration db/migrations/002_comptes.sql a été exécutée (vue membres_publics, créée dans la même transaction que le reste) ;
  4. la migration 004_avis.sql (table avis) et son seed db/seeds/valeurs_permises.sql (valeurs des critères) sont en place,
     chaque valeur du seed présente en base (le 16/12, les 44 valeurs des ports manquaient : tout avis de port détaillé était refusé) ;
  5. la migration 026_avis_video.sql (colonne avis.video) est exécutée.
Ne lit ni n'écrit aucune donnée de membre. Requêtes par curl (le Python système échoue en TLS avec certains hôtes).
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import page_compte

# Nom du fournisseur dans le tableau de bord Supabase, quand il diffère du bouton du site.
DANS_SUPABASE = {"azure": "Azure", "linkedin_oidc": "LinkedIn (OIDC)"}
SEED = Path(__file__).resolve().parent.parent / "db/seeds/valeurs_permises.sql"


def valeurs_du_seed(texte=None):
    """{(bloc, champ, valeur)} du seed (généré par db/generer_valeurs.py depuis site/referentiel.py)."""
    return set(re.findall(r"\('(\w+)', '([^']+)', '([^']*)'\)", texte if texte is not None else SEED.read_text(encoding="utf-8")))


def valeurs_manquantes(lignes_base, seed=None):
    """Valeurs du seed absentes de la base (liste triée de « bloc.champ=valeur ») : chacune fait refuser un avis."""
    base = {(l.get("bloc"), l.get("champ"), l.get("valeur")) for l in lignes_base}
    return sorted(f"{b}.{c}={v}" for b, c, v in (valeurs_du_seed() if seed is None else seed) - base)


def appeler(url, cle):
    """(code HTTP, corps) d'un GET avec la clé publique ; code 0 si l'hôte ne répond pas."""
    r = subprocess.run(["curl", "-s", "-m", "15", "-H", f"apikey: {cle}", "-w", "\n%{http_code}", url],
                       capture_output=True, text=True)
    corps, _, code = r.stdout.rpartition("\n")
    return int(code or 0), corps


def analyser(config, reglages, code_vue, code_avis=None, valeurs=None, code_video=None):
    """Lignes du rapport et verdict, à partir de /auth/v1/settings (dict ou None), du code HTTP de la vue membres_publics,
    de celui de la table avis, du corps de valeurs_permises (liste JSON de {bloc, champ, valeur}) et du code HTTP de la colonne
    avis.video ; None = non contrôlé."""
    lignes, ok = [], True
    if reglages is None:
        return [f"✗ Le projet {config['url']} ne répond pas ou refuse la clé : vérifiez PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_CLE."], False
    lignes.append(f"✓ Projet joint : {config['url']}")
    externes = reglages.get("external", {})
    for nom in config["fournisseurs"]:
        libelle = page_compte.FOURNISSEURS[nom][0]
        if externes.get(nom):
            lignes.append(f"✓ {libelle} activé")
        else:
            ok = False
            lignes.append(f"✗ {libelle} pas encore activé (Authentication → Sign In / Providers → {DANS_SUPABASE.get(nom, libelle)})")
    if reglages.get("disable_signup"):
        ok = False
        lignes.append("✗ Les inscriptions sont fermées : réactivez « Allow new users to sign up ».")
    if code_vue == 200:
        lignes.append("✓ Tables du compte en place (migration 002 exécutée)")
    else:
        ok = False
        lignes.append(f"✗ Tables du compte absentes (réponse {code_vue}) : exécutez db/migrations/002_comptes.sql dans SQL Editor.")
    if code_avis is not None:
        if code_avis == 200:
            lignes.append("✓ Tables des avis en place (migration 004 exécutée)")
        else:
            ok = False
            lignes.append(f"✗ Tables des avis absentes (réponse {code_avis}) : exécutez db/migrations/004_avis.sql dans SQL Editor.")
    if valeurs is not None:
        manquantes = valeurs_manquantes(valeurs) if valeurs else []
        if valeurs and not manquantes:
            lignes.append(f"✓ Valeurs des critères chargées ({len(valeurs)})")
        elif valeurs:
            ok = False
            lignes.append(f"✗ {len(manquantes)} valeurs des critères absentes en base ({', '.join(manquantes[:5])}…) : les avis qui les "
                          "utilisent sont refusés. Exécutez db/seeds/valeurs_permises.sql dans SQL Editor.")
        else:
            ok = False
            lignes.append("✗ Valeurs des critères absentes : exécutez db/seeds/valeurs_permises.sql dans SQL Editor.")
    if code_video is not None:
        if code_video == 200:
            lignes.append("✓ Lien vidéo des avis en place (migration 026 exécutée)")
        else:
            ok = False
            lignes.append(f"✗ Colonne avis.video absente (réponse {code_video}) : exécutez db/migrations/026_avis_video.sql dans SQL Editor.")
    return lignes, ok


def main():
    config = page_compte.configuration()
    if not config["url"] or not config["cle"]:
        sys.exit("Ajoutez PORTOLEA_SUPABASE_URL=… et PORTOLEA_SUPABASE_CLE=… au fichier .env (docs/SUPABASE.md, étape 2).")
    code, corps = appeler(f"{config['url']}/auth/v1/settings", config["cle"])
    try:
        reglages = json.loads(corps) if code == 200 else None
    except ValueError:
        reglages = None
    code_vue = appeler(f"{config['url']}/rest/v1/membres_publics?select=id&limit=1", config["cle"])[0] if reglages else 0
    code_avis, valeurs, code_video = None, None, None
    if code_vue == 200:
        code_avis = appeler(f"{config['url']}/rest/v1/avis?select=id&limit=1", config["cle"])[0]
        if code_avis == 200:
            try:
                valeurs = json.loads(appeler(f"{config['url']}/rest/v1/valeurs_permises?select=bloc,champ,valeur", config["cle"])[1])
            except ValueError:
                valeurs = []
            code_video = appeler(f"{config['url']}/rest/v1/avis?select=video&limit=1", config["cle"])[0]
    lignes, ok = analyser(config, reglages, code_vue, code_avis, valeurs, code_video)
    print("\n".join(lignes))
    print("\nTout est prêt : reconstruisez le site (python3 site/build.py)." if ok else "\nÀ compléter avant d'ouvrir la connexion.")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
