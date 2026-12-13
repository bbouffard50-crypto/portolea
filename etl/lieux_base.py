"""Table `lieux` de Supabase (D103) : un lieu par identifiant stable (site/lieux_ids.py), sa clé actuelle, son nom, son type,
son pays et sa position. Les avis, photos, suggestions, lieux sauvegardés et bases des loueurs s'y rattachent par `lieu_id`.

Usage : python3 etl/lieux_base.py            (compte les lignes, n'écrit rien)
        python3 etl/lieux_base.py --sql      (INSERT du chargement initial, avec la migration 025, sur la sortie standard)
        python3 etl/lieux_base.py --envoyer  (met la base à jour : construire.yml, avant chaque publication en production)
Tous les lieux des sources, brouillons et archives compris : un lieu dépublié garde ses contributions (`actif` faux).
Un identifiant que les sources ne donnent plus passe à `actif` faux ; aucune ligne n'est jamais supprimée.
--envoyer lit PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE (environnement, sinon .env). Requêtes par curl.
"""
import json
import subprocess
import sys
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import lieux_ids  # noqa: E402
import page_compte  # noqa: E402

COLONNES = ["id", "ext_key", "nom", "type", "pays", "lat", "lon", "actif"]
PAGE = 1000


def lignes(lieux=None):
    """Les lignes de la table, triées par clé ; erreur si deux clés donnent le même identifiant (alias mal posé)."""
    lieux = donnees.imp.load()[1] if lieux is None else lieux
    rows, vus = [], {}
    for x in sorted(lieux, key=lambda x: x["ext_key"]):
        i = lieux_ids.identifiant(x["ext_key"])
        if i in vus:
            raise SystemExit(f"{x['ext_key']} et {vus[i]} ont le même identifiant : corriger data/ref/lieux-alias.csv")
        vus[i] = x["ext_key"]
        rows.append({"id": i, "ext_key": x["ext_key"], "nom": x["nom"][:200], "type": x["type"], "pays": x["zone_key"].split("/")[0],
                     "lat": x["lat"], "lon": x["lon"], "actif": x["statut_publication"] == "publie"})
    return rows


def sql(rows):
    def v(x):
        if x is None:
            return "NULL"
        if isinstance(x, bool):
            return "true" if x else "false"
        if isinstance(x, (int, float)):
            return repr(x)
        return "'" + str(x).replace("'", "''") + "'"
    valeurs = ",\n".join("(" + ", ".join(v(r[c]) for c in COLONNES) + ")" for r in rows)
    return f"INSERT INTO lieux ({', '.join(COLONNES)}) VALUES\n{valeurs};\n"


def appeler(methode, chemin, config, corps=None, prefer=None):
    cmd = ["curl", "-s", "-m", "60", "-X", methode, "-H", f"apikey: {config['cle']}", "-H", f"Authorization: Bearer {config['cle']}",
           "-H", "Content-Type: application/json", "-w", "\n%{http_code}"]
    if prefer:
        cmd += ["-H", f"Prefer: {prefer}"]
    if corps is not None:
        cmd += ["--data-binary", "@-"]
    r = subprocess.run(cmd + [config["url"] + chemin], input=None if corps is None else json.dumps(corps), capture_output=True, text=True)
    texte, _, code = r.stdout.rpartition("\n")
    if not code.startswith("2"):
        raise SystemExit(f"Supabase répond {code or 'rien'} sur {methode} {chemin.split('?')[0]} : {texte[:300]}")
    return json.loads(texte) if texte.strip() else None


def envoyer(rows, config):
    """Upsert par identifiant, puis `actif` faux pour les identifiants actifs que les sources ne donnent plus."""
    appeler("POST", "/rest/v1/lieux?on_conflict=id", config, rows, "resolution=merge-duplicates,return=minimal")
    actifs, depuis = [], 0
    while True:
        page = appeler("GET", f"/rest/v1/lieux?select=id&actif=is.true&order=id&limit={PAGE}&offset={depuis}", config)
        actifs += [r["id"] for r in page]
        if len(page) < PAGE:
            break
        depuis += PAGE
    connus = {r["id"] for r in rows}
    partis = sorted(i for i in actifs if i not in connus)
    for n in range(0, len(partis), 100):
        appeler("PATCH", f"/rest/v1/lieux?id=in.({','.join(partis[n:n + 100])})", config, {"actif": False}, "return=minimal")
    return len(partis)


def main():
    rows = lignes()
    if "--sql" in sys.argv:
        sys.stdout.write(sql(rows))
        return
    if "--envoyer" in sys.argv:
        config = {"url": page_compte.reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "cle": page_compte.reglage("PORTOLEA_SUPABASE_SERVICE")}
        if not config["url"] or not config["cle"]:
            raise SystemExit("PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE manquent (.env, docs/SUPABASE.md).")
        partis = envoyer(rows, config)
        print(f"{len(rows)} lieux en base ({sum(r['actif'] for r in rows)} publiés), {partis} sortis des sources")
        return
    print(f"{len(rows)} lieux ({sum(r['actif'] for r in rows)} publiés) ; --sql ou --envoyer pour écrire")


if __name__ == "__main__":
    main()
