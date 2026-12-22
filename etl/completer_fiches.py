"""Agent de complétion des fiches sous le seuil de production (D130) : enchaîne les outils existants, fiche par fiche.

Usage : python3 etl/completer_fiches.py                       état : fiches sous le seuil, par pays et par critère manquant
        python3 etl/completer_fiches.py lancer --pays croatie,france [--limite N] [--etapes sources,attributs,textes]
        python3 etl/completer_fiches.py lancer --lieu "bout de nom"
        python3 etl/completer_fiches.py lancer --pays croatie --part 2/4 --etapes sources,attributs,textes
        python3 etl/completer_fiches.py lancer --production   les fiches déjà en ligne sous le seuil
        python3 etl/completer_fiches.py lancer --nouvelles    les fiches qui attendent le seuil sur dev
        python3 etl/completer_fiches.py sources --lieu "…" --essai   affiche le dossier de recherche sans rien appeler

Lit data/review/seuil-fiches.csv (etl/admission_production.py) et, pour chaque fiche, ne fait que l'étape qui lui manque :
  sources   : sites officiels ou ouverts propres au lieu (`claude -p`, Sonnet, WebSearch/WebFetch), ajoutés à
              data/review/sources-reference-recherche.csv au niveau lieu ; chaque adresse neuve est ouverte (code HTTP,
              cite-t-elle le lieu ?) et rangée dans sources-reference.csv, relue chaque semaine (D107, D126) ;
  attributs : etl/completer_ia.py --lieu (mouillage) ou --ports (port), recherche web sans Chrome ;
  textes    : etl/rediger_fiches.py rediger --lieu (Opus rédige, Sonnet vérifie, D125) puis etl/verifier_faits.py verifier ;
  traduire  : etl/traduire.py en de es pl (une seule écriture à la fois : attend qu'aucune autre traduction ne tourne) ;
  medias    : etl/photos_candidats.py et etl/videos.py (candidates à valider par le fondateur ; jamais bloquant) ;
puis remesure (etl/admission_production.py) : une fiche complète entre dans la liste de production.
Sources ouvertes ou officielles, faits seulement (CLAUDE.md §6) : aucun concurrent, agrégateur ni réseau social (EXCLUS).
Cache des recherches de sources : data/raw/ia/sources-<empreinte>.json. Une fiche encore sous le seuil après un passage :
second passage avec des modèles plus forts (--modele-sources opus --modele-ia sonnet), qui ne refait que ce qui manque.
"""
import argparse
import csv
import hashlib
import io
import json
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

RACINE = Path(__file__).resolve().parent.parent
ETL = RACINE / "etl"
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(ETL))
from completer_ia import CACHE, SORTIE as IA_MOUILLAGES, SORTIE_PORT as IA_PORTS, lire_reponse, trouver_cli  # noqa: E402
from sources_reference import COLONNES, EXCLUS, RECHERCHE, SORTIE, domaine, statut, verifier_une  # noqa: E402

SEUIL = RACINE / "data/review/seuil-fiches.csv"
ETAPES = ("sources", "attributs", "textes", "traduire", "medias")
GENRES = ("port", "parc", "commune", "tourisme", "evenements", "plongee", "reglementation", "web")
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["sites"], "properties": {"sites": {"type": "array", "maxItems": 4,
          "items": {"type": "object", "additionalProperties": False, "required": ["url", "genre", "justification"], "properties": {
              "url": {"type": "string"}, "genre": {"type": "string", "enum": list(GENRES)},
              "justification": {"type": "string", "maxLength": 160}}}}}}
SYSTEME = (
    "Tu cherches, pour un guide nautique, les pages web de référence d'un lieu précis (mouillage, port ou marina) : celles où "
    "un marin vérifie qu'une fiche est toujours juste. Admis : le site officiel du port ou de la marina ; la page de l'autorité "
    "portuaire, de la capitainerie, du parc national ou de l'aire marine protégée qui traite de ce lieu ; un arrêté ou un "
    "règlement de mouillage qui le nomme (préfecture maritime, ministère, commune) ; la page de la commune ou de l'office de "
    "tourisme consacrée à cette baie ou à ce port. Refusés : guides et applications de navigation (Navily, Noonsite, "
    "noforeignland, Active Captain…), agrégateurs de réservation, blogs, forums, réseaux sociaux, vidéos, encyclopédies, "
    "cartes. Chaque page doit nommer le lieu lui-même (pas seulement l'île) et répondre aujourd'hui : ouvre-la avant de la "
    "proposer. Au plus 4 pages, les plus officielles d'abord ; aucune plutôt qu'une page douteuse. Justification : en "
    "français, ce que la page dit du lieu, sans recopier son texte.")
DELAI = 900


def lire_seuil():
    with SEUIL.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def choisir(rows, pays=None, lieu=None, production=False, limite=None, part=None, nouvelles=False, cles=None):
    """Les fiches sous le seuil à compléter : un pays (2e segment de l'adresse), un lieu, ou les fiches en ligne."""
    res = [r for r in rows if not r["complete"]]
    if pays:
        res = [r for r in res if r["url"].split("/")[2] in pays]
    if lieu:
        res = [r for r in res if lieu.lower() in r["lieu"].lower() or lieu.lower() in r["nom"].lower()]
    if production:
        res = [r for r in res if r["admise"]]
    if nouvelles:  # pas encore en production : elles attendent le seuil sur dev
        res = [r for r in res if not r["admise"]]
    if cles is not None:  # un lot figé (--lot) : les mêmes fiches d'une étape à l'autre
        res = [r for r in res if r["lieu"] in cles]
    res = res[:limite] if limite else res
    if part:  # « 2/4 » : une fiche sur quatre, pour quatre agents en parallèle
        k, n = map(int, part.split("/"))
        res = res[k - 1::n]
    return res


def dossier(d, r):
    """Ce que reçoit l'agent de sources : le lieu, sa position, ses sources héritées de l'île et du pays."""
    import page_lieu
    lieu = d["lieux_par_cle"][r["lieu"]]
    zones = [z["nom"] for z in page_lieu.ancetres(d, lieu["zone_key"])]
    with (RACINE / "data/review/sources-reference.csv").open(encoding="utf-8", newline="") as f:
        cles = {z["ext_key"] for z in page_lieu.ancetres(d, lieu["zone_key"])}
        heritees = [x["url"] for x in csv.DictReader(f) if x["cle"] in cles and x["statut"] in ("actif", "verifie", "valide")]
    return {"nom": r["nom"], "genre": "mouillage" if r["type"] == "mouillage" else "port ou marina", "zones": zones,
            "position": [round(lieu["lat"], 4), round(lieu["lon"], 4)], "deja_connues_pour_l_ile_ou_le_pays": heritees[:12]}


def chercher_sources(doss, cli, modele="sonnet"):
    """{sites: [...]} pour un dossier ; réponse en cache (empreinte du dossier et du modèle)."""
    cle = hashlib.sha1(json.dumps([doss, modele, SYSTEME], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    cache = CACHE / f"sources-{cle}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    cmd = [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), "--model", modele, "--max-turns", "16",
           "--no-session-persistence", "--setting-sources", "", "--append-system-prompt", SYSTEME,
           "--strict-mcp-config", "--tools", "WebSearch,WebFetch", "--allowedTools", "WebSearch", "WebFetch"]
    import os
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    p = subprocess.run(cmd, input="Lieu :\n" + json.dumps(doss, ensure_ascii=False), capture_output=True, text=True, env=env,
                       cwd=CACHE, timeout=DELAI)
    rep = lire_reponse(p.stdout)
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding="utf-8")
    return rep


def garder(site, deja):
    """Une adresse admise par code : http(s), ni concurrent ni agrégateur (EXCLUS), pas déjà connue."""
    url = site["url"].strip()
    if not re.match(r"https?://", url) or EXCLUS.search(domaine(url)) or url in deja:
        return False
    return bool(urlparse(url).netloc)


def etape_sources(d, choix, essai=False, modele="sonnet"):
    cli = trouver_cli()
    with RECHERCHE.open(encoding="utf-8", newline="") as f:
        colonnes = csv.DictReader(f).fieldnames
    deja = {(x["cle"], x["url"]) for x in csv.DictReader(RECHERCHE.open(encoding="utf-8", newline=""))}
    neuves = 0
    for r in [r for r in choix if "source" in r["manque"].split()]:
        doss = dossier(d, r)
        if essai:
            print(json.dumps(doss, ensure_ascii=False, indent=1))
            return
        try:
            rep = chercher_sources(doss, cli, modele)
        except Exception as ex:  # noqa: BLE001 : une fiche en échec n'arrête pas le lot
            print(f"  sources {r['nom']} : échec ({str(ex)[:120]})")
            continue
        lignes = [{"niveau": "lieu", "cle": r["lieu"], "nom": r["nom"], "genre": s["genre"], "url": s["url"].strip(),
                   "justification": s["justification"], "trouve_le": date.today().isoformat()}
                  for s in rep.get("sites", []) if garder(s, {u for c, u in deja if c == r["lieu"]})]
        with RECHERCHE.open("a", encoding="utf-8", newline="") as f:
            csv.DictWriter(f, colonnes).writerows(lignes)
        rangees = verifier_et_ranger(lignes)
        deja |= {(x["cle"], x["url"]) for x in lignes}
        neuves += len(lignes)
        print(f"  sources {r['nom']} : {len(lignes)}, dont {sum(1 for y in rangees if y['statut'] == 'actif')} actives "
              f"({rep.get('_cout_usd') or 0:.2f} $)")
    print(f"  {neuves} adresses neuves, ouvertes une à une")


def verifier_et_ranger(lignes):
    """Ouvre chaque adresse neuve (code HTTP, la page cite-t-elle le lieu ?) et l'ajoute à sources-reference.csv, comme le
    ferait etl/sources_reference.py --verifier (qui la retrouvera ensuite dans sources-reference-recherche.csv)."""
    rangees = []
    for x in lignes:
        y = {"niveau": "lieu", "cle": x["cle"], "nom": x["nom"], "genre": x["genre"], "url": x["url"], "origine": "recherche",
             "statut": "", "vu_le": date.today().isoformat()}
        y["code"], y["cite_le_lieu"] = verifier_une(y)
        y["statut"] = statut(y)
        rangees.append(y)
    with SORTIE.open("a", encoding="utf-8", newline="") as f:
        csv.DictWriter(f, COLONNES).writerows(rangees)
    return rangees


def lancer(cmd):
    print("  $ " + " ".join(str(c) for c in cmd[1:]), flush=True)
    return subprocess.run(cmd, cwd=RACINE).returncode


def lignes_ia(chemin, lieu):
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8", newline="") as f:
        return [r for r in csv.DictReader(f) if r["lieu"] == lieu]


def garder_anciennes(chemin, lieu, avant):
    """completer_ia.py remplace toutes les lignes IA d'une fiche : on remet celles qu'il n'a pas réécrites (champ disparu),
    pour que l'agent ne fasse que compléter (19/12 : 1 467 lignes relues perdues aux lots 1 et 2)."""
    apres = {r["champ"] for r in lignes_ia(chemin, lieu)}
    perdues = [r for r in avant if r["champ"] not in apres]
    if perdues:
        brut = chemin.read_bytes()
        nl = "\r\n" if b"\r\n" in brut[:3000] else "\n"
        entete = brut.decode("utf-8").split(nl, 1)[0].split(",")
        out = io.StringIO()
        csv.DictWriter(out, fieldnames=entete, lineterminator=nl, extrasaction="ignore").writerows(perdues)
        with chemin.open("ab") as f:
            f.write((b"" if brut.endswith(nl.encode()) else nl.encode()) + out.getvalue().encode("utf-8"))
    return len(perdues)


def traduction_en_cours():
    return subprocess.run(["pgrep", "-f", "etl/traduire.py"], capture_output=True).returncode == 0


def run(choix, etapes, modele_sources="sonnet", modele_ia="haiku"):
    import donnees
    d = donnees.charger()
    print(f"{len(choix)} fiches sous le seuil : {', '.join(r['nom'] for r in choix[:8])}{' …' if len(choix) > 8 else ''}")
    if "sources" in etapes:
        etape_sources(d, choix, modele=modele_sources)
    for r in choix:
        manque = r["manque"].split()
        if "attributs" in etapes and ({"score", "faits"} & set(manque)):
            chemin = IA_MOUILLAGES if r["type"] == "mouillage" else IA_PORTS
            avant = lignes_ia(chemin, r["lieu"])
            lancer([sys.executable, str(ETL / "completer_ia.py"), "--lieu", r["lieu"], "--sans-navigateur", "--modele", modele_ia]
                   + (["tous", "--ports"] if r["type"] != "mouillage" else []))
            if garder_anciennes(chemin, r["lieu"], avant):
                print("  anciennes lignes IA gardées", flush=True)
        if "textes" in etapes and ({"texte", "histoire"} & set(manque)):
            if lancer([sys.executable, str(ETL / "rediger_fiches.py"), "rediger", "--lieu", r["nom"]]) == 0:
                lancer([sys.executable, str(ETL / "verifier_faits.py"), "verifier", "--nom", r["nom"]])
    if "traduire" in etapes:
        while traduction_en_cours():  # une seule écriture des CSV de traduction à la fois
            time.sleep(60)
        lancer([sys.executable, str(ETL / "traduire.py"), "en", "de", "es", "pl"])
    if "medias" in etapes:
        lancer([sys.executable, str(ETL / "photos_candidats.py")])
        lancer([sys.executable, str(ETL / "videos.py")])
    lancer([sys.executable, str(ETL / "admission_production.py")])


def etat(rows):
    from collections import Counter
    sous = [r for r in rows if not r["complete"]]
    print(f"{len(sous)} fiches sous le seuil sur {len(rows)} ({sum(1 for r in sous if r['admise'])} déjà en ligne)")
    print("  par pays : " + ", ".join(f"{p} {n}" for p, n in Counter(r["url"].split("/")[2] for r in sous).most_common()))
    print("  manque : " + ", ".join(f"{c} {n}" for c, n in Counter(c for r in sous for c in r["manque"].split()).most_common()))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("action", nargs="?", choices=("lancer", "sources"))
    p.add_argument("--pays", help="segments d'adresse séparés par des virgules (croatie,france)")
    p.add_argument("--lieu")
    p.add_argument("--production", action="store_true")
    p.add_argument("--nouvelles", action="store_true", help="seulement les fiches pas encore en production")
    p.add_argument("--limite", type=int)
    p.add_argument("--lot", help="fichier de clés (une par ligne) : créé avec les fiches choisies s'il manque, relu sinon")
    p.add_argument("--part", help="k/n : une fiche sur n (agents en parallèle ; traduire et medias une seule fois, après)")
    p.add_argument("--etapes", default=",".join(ETAPES))
    p.add_argument("--essai", action="store_true")
    p.add_argument("--modele-sources", default="sonnet", help="second passage : opus")
    p.add_argument("--modele-ia", default="haiku", help="second passage : sonnet")
    a = p.parse_args()
    rows = lire_seuil()
    if not a.action:
        etat(rows)
        sys.exit()
    lot = Path(a.lot) if a.lot else None
    if lot and not lot.exists():
        lot.write_text("\n".join(r["lieu"] for r in choisir(rows, a.pays and set(a.pays.split(",")), a.lieu, a.production,
                                                             a.limite, None, a.nouvelles)) + "\n", encoding="utf-8")
    cles = set(lot.read_text(encoding="utf-8").splitlines()) if lot else None
    choix = choisir(rows, a.pays and set(a.pays.split(",")), a.lieu, a.production, None if cles else a.limite, a.part, a.nouvelles, cles)
    if a.action == "sources":
        import donnees
        etape_sources(donnees.charger(), choix, a.essai, a.modele_sources)
    else:
        run(choix, set(a.etapes.split(",")), a.modele_sources, a.modele_ia)
