"""Contrôle visuel des photos de fiches par un petit modèle de vision (Haiku via `claude -p`, abonnement du fondateur, aucune clé API).

Le tri du fondateur est visuel : une photo de fiche doit montrer le port ou la marina (bassin, quais, bateaux amarrés) pour
un port, la baie ou le rivage pour un mouillage, et jamais un autre lieu, même voisin. Aucune règle sur les mots ne le
reproduit (étalonnage du 23/12/2026, docs/STATUS.md) ; le modèle, lui, retrouve 83 % de ses choix et jette 67 % de ce qu'il
écarte : il présélectionne, le fondateur tranche (D009).

Usage : python3 etl/photos_vision.py candidates [N]   juge les candidates des fiches sans photo validée (data/review/photos-candidats.json),
                                                      au plus une photo par fiche → data/review/photos-preselection.json, que
                                                      `revue_photos.py page` utilise ; N : nombre de fiches au plus
        python3 etl/photos_vision.py audit [N]        juge les photos validées (site/contenu/photos-escales.json) → data/review/photos-audit.json
        python3 etl/photos_vision.py appliquer-audit  retire des validées les verdicts « autre_lieu » et « non » (mémorisés dans
                                                      photos-ecartees.json, liste dans data/review/photos-retirees-audit.json pour restaurer)
Au plus 20 photos par appel, 4 appels en parallèle ; verdicts en cache dans data/raw/photos/vision/ (clé : adresse de la photo + fiche + consigne),
rien n'est rejugé. Hors du bac à sable de l'outil Bash (le CLI a besoin du trousseau), en arrière-plan pour un gros lot.
"""
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
import os
import subprocess
import sys
import urllib.parse
from pathlib import Path

from completer_ia import lire_reponse, trouver_cli
from photos_candidats import CACHE as CACHE_COMMONS, RACINE, SORTIE as CANDIDATS, telecharger_vignette, vignette_de

sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import fiche_auto  # noqa: E402

VALIDEES = RACINE / "site/contenu/photos-escales.json"
ECARTEES = RACINE / "data/review/photos-ecartees.json"
PRESELECTION = RACINE / "data/review/photos-preselection.json"
AUDIT = RACINE / "data/review/photos-audit.json"
RETIREES = RACINE / "data/review/photos-retirees-audit.json"
CACHE = RACINE / "data/raw/photos/vision"
PAR_APPEL, PARALLELE, DELAI, VERSION = 20, 4, 900, "2026-12-23"

CRITERE = """Tu juges des photos pour un guide nautique (fiches de ports/marinas et de mouillages), comme un marin qui arrive.
Pour chaque photo du lot, ouvre l'image avec l'outil Read (chemin « image ») et rends un verdict :
- « oui » : la photo montre bien CE lieu. Port/marina : le bassin, les quais ou pontons, les bateaux amarrés, ou l'entrée du port vue de la
  mer. Mouillage/baie : la baie, le plan d'eau, le rivage ou la plage du lieu, eau visible. Le nom du lieu (ou un nom qui en fait clairement
  partie) apparaît dans le titre, la description ou les catégories, ou rien ne contredit qu'il s'agit de ce lieu.
- « autre_lieu » : le titre, la description ou les catégories nomment un AUTRE port, baie, plage, ville ou île que le lieu de la fiche, même
  voisin, sans que le nom du lieu n'apparaisse ; ou l'image montre visiblement un autre endroit. Le pays, la région ou l'île qui contient
  le lieu n'est pas un autre lieu.
- « non » : pas une scène nautique de ce lieu : animal, plante, poisson, objet en gros plan, personnes en premier plan, intérieur, église,
  monument, rue, place, bâtiment sans eau, aéroport, train, voiture, carte, texte, vue de l'espace, nuit, photo floue ou sombre, bateau
  seul en gros plan, ou port/marina demandé mais la photo ne montre qu'une plage ou une côte sans installation portuaire.
En cas de doute entre « oui » et « autre_lieu », choisis « autre_lieu » : une photo d'un autre endroit est la faute la plus grave.
Pas de recherche web, ne lis rien d'autre que ces images. Une entrée par photo du lot, dans l'ordre."""
SCHEMA = {"type": "object", "additionalProperties": False, "required": ["verdicts"], "properties": {"verdicts": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["id", "verdict", "motif"], "properties": {
        "id": {"type": "string"}, "verdict": {"type": "string", "enum": ["oui", "autre_lieu", "non"]}, "motif": {"type": "string", "maxLength": 80}}}}}}


def lire(chemin, defaut):
    return json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else defaut


def types_escales():
    d = donnees.charger()
    redigees = {json.loads(p.read_text(encoding="utf-8"))["lieu"] for p in (RACINE / "site/contenu/lieux").glob("*.json")}
    return {l["ext_key"]: ("port/marina" if l.get("type") == "port_marina" else "mouillage/baie") for l in fiche_auto.escales(d, redigees)}


def metadonnees(photo):
    """Catégories et description Commons si `photos_elargi`/les scripts d'étalonnage les ont mises en cache (data/raw/photos/commons/meta/)."""
    if "/wiki/File:" not in photo.get("page", ""):
        return [], ""
    titre = urllib.parse.unquote(photo["page"].rsplit("/wiki/", 1)[1])
    m = lire(CACHE_COMMONS / "meta" / (hashlib.sha1(titre.encode()).hexdigest()[:16] + ".json"), {"cats": [], "info": {}})
    return m["cats"][:8], photo.get("description", "")[:160]


def dossier(cle, nom, typ, photo):
    cats, description = metadonnees(photo)
    image = vignette_de(photo)
    if not image.exists() and not telecharger_vignette(photo):
        return None
    return {"id": photo["id"], "lieu": nom, "fiche": cle, "type": typ, "titre": photo.get("titre") or photo.get("alt", "").split(" : ", 1)[-1],
            "description": description, "categories": cats, "image": str(image)}


def cle_cache(photo, cle):
    return CACHE / (hashlib.sha1(f"{VERSION}|{cle}|{photo['fichier']}".encode()).hexdigest()[:16] + ".json")


def juger(lot):
    """Un appel `claude -p` pour un lot [(cle, photo, dossier)] ; verdicts mis en cache par photo. Renvoie {id: verdict}."""
    cli = trouver_cli()
    if not cli:
        sys.exit("CLI claude introuvable")
    prompt = CRITERE + "\n\nLot :\n" + json.dumps([d for _, _, d in lot], ensure_ascii=False)
    cmd = [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(SCHEMA), "--model", "haiku", "--max-turns", str(len(lot) + 6),
           "--no-session-persistence", "--setting-sources", "", "--strict-mcp-config", "--tools", "Read", "--allowedTools", "Read"]
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(cmd, input=prompt, capture_output=True, text=True, env=env, cwd=RACINE, timeout=DELAI)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-400:] or f"code {r.returncode}")
    verdicts = {v["id"]: v for v in lire_reponse(r.stdout).get("verdicts", [])}
    CACHE.mkdir(parents=True, exist_ok=True)
    for cle, photo, d in lot:
        if d["id"] in verdicts:
            cle_cache(photo, cle).write_text(json.dumps(verdicts[d["id"]], ensure_ascii=False), encoding="utf-8")
    return verdicts


def verdicts(entrees):
    """{(cle, id): verdict} pour [(cle, nom, typ, photo)], depuis le cache puis par lots de PAR_APPEL."""
    res, a_juger = {}, []
    for cle, nom, typ, photo in entrees:
        en_cache = lire(cle_cache(photo, cle), None)
        if en_cache:
            res[(cle, photo["id"])] = en_cache
            continue
        d = dossier(cle, nom, typ, photo)
        if d:
            a_juger.append((cle, photo, d))
    lots = [a_juger[i:i + PAR_APPEL] for i in range(0, len(a_juger), PAR_APPEL)]
    faits = 0
    with ThreadPoolExecutor(PARALLELE) as pool:
        for lot, resultat in zip(lots, pool.map(_juger_sans_erreur, lots)):
            faits += len(lot)
            for cle, photo, d in lot:
                if d["id"] in resultat:
                    res[(cle, photo["id"])] = resultat[d["id"]]
            print(f"{faits}/{len(a_juger)} jugées", flush=True)
    return res


def _juger_sans_erreur(lot):
    try:
        return juger(lot)
    except (RuntimeError, subprocess.TimeoutExpired, json.JSONDecodeError) as e:
        print(f"lot de {lot[0][2]['id']} : appel en échec ({str(e)[:120]})", flush=True)
        return {}


def candidates(limite):
    """Au plus une photo « oui » par fiche sans photo validée → PRESELECTION (les « autre_lieu » et « non » sont mémorisées écartées)."""
    types, deja, ecartees = types_escales(), lire(VALIDEES, {}), set(lire(ECARTEES, []))
    tout = lire(CANDIDATS, {})
    fiches = [c for c in sorted(tout, key=lambda c: tout[c]["fiche"]) if c not in deja and c in types][:limite]
    entrees = [(c, tout[c]["nom"], types[c], p) for c in fiches for p in tout[c]["photos"] if p["fichier"] not in ecartees]
    v = verdicts(entrees)
    presel, nouvelles_ecartees = lire(PRESELECTION, {}), set()
    for c in fiches:
        for p in tout[c]["photos"]:
            verdict = v.get((c, p["id"]), {}).get("verdict")
            if verdict == "oui" and c not in presel:
                presel[c] = [p["fichier"]]
            elif verdict in ("autre_lieu", "non"):
                nouvelles_ecartees.add(p["fichier"])
    PRESELECTION.write_text(json.dumps(presel, ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    ECARTEES.write_text(json.dumps(sorted(ecartees | nouvelles_ecartees), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    print(f"{len(fiches)} fiches jugées : {sum(1 for c in fiches if c in presel)} avec une photo proposée, {len(nouvelles_ecartees)} candidates écartées")


def audit(limite):
    types, validees = types_escales(), lire(VALIDEES, {})
    cles = sorted(validees)[:limite]
    entrees = [(c, l[0]["alt"].split(" : ")[0], types.get(c, "port/marina (type inconnu)"), p) for c in cles for l in [validees[c]] for p in l]
    v = verdicts(entrees)
    res = {f"{c}|{i}": d for (c, i), d in v.items()}
    AUDIT.write_text(json.dumps(res, ensure_ascii=False, indent=0, sort_keys=True) + "\n", encoding="utf-8")
    n = {k: sum(1 for d in v.values() if d["verdict"] == k) for k in ("oui", "autre_lieu", "non")}
    print(f"{len(v)} photos validées jugées : {n}")


def appliquer_audit():
    validees, ecartees, retirees = lire(VALIDEES, {}), set(lire(ECARTEES, [])), lire(RETIREES, [])
    verdicts_ = lire(AUDIT, {})
    for cle in list(validees):
        gardees = []
        for p in validees[cle]:
            d = verdicts_.get(f"{cle}|{p['id']}")
            if d and d["verdict"] != "oui":
                ecartees.add(p["fichier"])
                retirees.append({"cle": cle, **p, "verdict": d["verdict"], "motif": d["motif"]})
            else:
                gardees.append(p)
        if gardees:
            validees[cle] = gardees
        else:
            del validees[cle]
    VALIDEES.write_text(json.dumps(validees, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    ECARTEES.write_text(json.dumps(sorted(ecartees), ensure_ascii=False, indent=0) + "\n", encoding="utf-8")
    RETIREES.write_text(json.dumps(retirees, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{len(retirees)} photos retirées au total ; reste {sum(len(l) for l in validees.values())} photos validées pour {len(validees)} escales")


if __name__ == "__main__":
    action, limite = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else None
    {"candidates": lambda: candidates(limite), "audit": lambda: audit(limite), "appliquer-audit": appliquer_audit}[action]()
