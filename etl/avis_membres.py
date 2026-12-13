"""Export des avis publiés des membres (D042, docs/AVIS.md §4) vers data/review/avis-membres.csv, lu par site/evaluation.py.

Usage : python3 etl/avis_membres.py            (écrit le CSV ; code 1 si Supabase ne répond pas)
        python3 etl/avis_membres.py --compter  (affiche seulement le nombre d'avis publiés)
Lit PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_CLE (environnement, sinon .env) : la clé publique suffit, les avis publiés
sont lisibles par tous. Jamais le texte de l'avis : notes, mois du séjour, critères, conditions du séjour, faits constatés
(fond, profondeur, prix…), et si l'auteur est contributeur de confiance (poids 1,5). Idempotent : le fichier est réécrit en entier, trié par lieu puis par date. Requêtes par curl.
"""
import csv
import json
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import page_compte  # noqa: E402

SORTIE = RACINE / "data/review/avis-membres.csv"
COLONNES = ["id", "lieu", "note", "visite", "cree_le", "confiance", "criteres", "conditions", "faits"]
PAGE = 1000  # lignes par requête (limite de PostgREST)
ROLES_CONFIANCE = {"confiance", "moderateur", "editeur", "admin"}


def appeler(chemin, config):
    r = subprocess.run(["curl", "-s", "-m", "30", "-H", f"apikey: {config['cle']}", "-H", f"Authorization: Bearer {config['cle']}",
                        "-w", "\n%{http_code}", config["url"] + chemin], capture_output=True, text=True)
    corps, _, code = r.stdout.rpartition("\n")
    if code != "200":
        raise SystemExit(f"Supabase répond {code or 'rien'} sur {chemin} : {corps[:200]}")
    return json.loads(corps or "[]")


def telecharger(config):
    """(avis publiés, {membre_id : role}) : pages de 1 000, puis les rôles publics des auteurs."""
    avis, depuis = [], 0
    while True:
        page = appeler(f"/rest/v1/avis?select=id,ext_key,lieux(ext_key),note,visite,cree_le,membre_id,criteres,conditions,faits&statut=eq.publie"
                       f"&order=id&limit={PAGE}&offset={depuis}", config)
        avis += page
        if len(page) < PAGE:
            break
        depuis += PAGE
    membres = sorted({a["membre_id"] for a in avis if a.get("membre_id")})
    roles = {}
    for i in range(0, len(membres), 200):
        for m in appeler(f"/rest/v1/membres_publics?select=id,role&id=in.({','.join(membres[i:i + 200])})", config):
            roles[m["id"]] = m.get("role") or "membre"
    return avis, roles


def lignes(avis, roles):
    """Les lignes du CSV, triées par lieu puis date ; critères en JSON compact, clés triées (diff lisible)."""
    o = []
    compact = lambda x: json.dumps(x or {}, ensure_ascii=False, sort_keys=True, separators=(",", ":"))  # noqa: E731
    for a in avis:
        o.append({"id": a["id"], "lieu": (a.get("lieux") or {}).get("ext_key") or a["ext_key"], "note": a["note"], "visite": (a.get("visite") or "")[:7],
                  "cree_le": (a.get("cree_le") or "")[:10], "confiance": "oui" if roles.get(a.get("membre_id")) in ROLES_CONFIANCE else "non",
                  "criteres": compact(a.get("criteres")), "conditions": compact(a.get("conditions")), "faits": compact(a.get("faits"))})
    return sorted(o, key=lambda r: (r["lieu"], r["cree_le"], r["id"]))


def ecrire(rows, chemin=SORTIE):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(rows)


def configuration():
    config = {"url": page_compte.reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "cle": page_compte.reglage("PORTOLEA_SUPABASE_CLE")}
    if not config["url"] or not config["cle"]:
        raise SystemExit("PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_CLE manquent (.env, docs/SUPABASE.md).")
    return config


def main():
    avis, roles = telecharger(configuration())
    rows = lignes(avis, roles)
    if "--compter" in sys.argv:
        print(f"{len(rows)} avis publiés sur {len({r['lieu'] for r in rows})} lieux")
        return
    ecrire(rows)
    print(f"{len(rows)} avis publiés sur {len({r['lieu'] for r in rows})} lieux → {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()
