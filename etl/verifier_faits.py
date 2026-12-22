"""Vérification sur le web, fait par fait, des textes rédigés par l'agent le 17/12 (D131), avant la validation du fondateur.

Usage : python3 etl/verifier_faits.py                    état : textes à vérifier, faits par statut
        python3 etl/verifier_faits.py verifier [--part 1/4] [--limite N] [--nom "bout de nom"]

Cibles : les fiches étoffées (data/review/descriptions-fiches.csv) et les pages d'île écrites ou complétées par l'agent ce jour-là
(site/contenu/zones/*.json, _note « D059, 2026-12-17 » ou « D131, 2026-12-17 »), sauf les textes déjà relus à la main (DEJA_RELUS).
Pour chacune :
1. un petit modèle (Haiku, sans outil, sortie JSON) extrait les affirmations vérifiables et leur type : securite (formalités, port
   d'entrée, profondeurs, abri, interdictions, zones protégées, tarifs, horaires, services, distances, dangers), histoire, evenement,
   autre (paysage, ambiance : non vérifié) ;
2. un modèle fort (Opus, WebSearch et WebFetch) vérifie chaque affirmation, en lisant d'abord les sites officiels du lieu
   (data/review/sources-reference.csv, pages lues avec curl) : confirme, contredit (avec le fait juste et l'adresse) ou introuvable ;
3. si un fait est contredit, ou introuvable (sécurité, histoire, événement), Opus récrit le texte : le fait juste remplace le faux,
   un fait de sécurité introuvable est retiré ou dit sans chiffre (« se renseigner à la capitainerie »), un fait d'histoire ou
   d'événement introuvable est retiré. Les contrôles par code (rediger_fiches.defauts / rediger_iles.defauts) s'appliquent ;
   un texte qui ne passe pas n'est pas publié (fiche : relu = non, la fiche garde son texte d'avant ; île : page retirée, frise retirée).
Journal : data/review/verification-faits.csv (une ligne par fait). Cache : data/raw/ia/verif-<empreinte>.json (texte → résultat).
"""
import argparse
import csv
import fcntl
import hashlib
import html
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import donnees  # noqa: E402
import page_lieu  # noqa: E402
import rediger_fiches as rf  # noqa: E402
import rediger_iles as ri  # noqa: E402
from completer_ia import CACHE, trouver_cli  # noqa: E402

ZONES = RACINE / "site/contenu/zones"
JOURNAL = RACINE / "data/review/verification-faits.csv"
REFERENCES = RACINE / "data/review/sources-reference.csv"
JOUR = "2026-12-17"
DEJA_RELUS = {  # revues indépendantes n° 1 et 2 du 17/12 (scratchpad revue-1.md, revue-2.md), corrigées à la main
    "Blue Marlin Cove", "Carlisle Bay", "Meads Bay", "Highborne Cay Marina", "Crocus Bay", "Allan’s Cay", "White Sound",
    "Mathew Town Roadstead", "Man of War Bay Harbour", "Lubbers Marina", "zone:australie", "Hurricane Hole Marina", "Prospect Reef Marina", "Deadman’s Bay", "Bowden Harbour", "Atlantis Marina",
    "Crystal Waters", "Baltimore", "White House Bay", "Treasure Cay Marina", "Hillsborough Bay", "Cap Chevalier", "Conch Inn & Marina",
    "American Yacht Harbor", "Port de Saint-Pierre", "zone:espagne-iles-baleares", "zone:cap-vert", "zone:espagne",
    "zone:indonesie-bali", "zone:portugal"}
TYPES = ("securite", "histoire", "evenement", "autre")
COLONNES = ["cible", "nom", "type", "affirmation", "statut", "correction", "url", "date"]

SCHEMA_EXTRAIT = {"type": "object", "additionalProperties": False, "required": ["faits"], "properties": {"faits": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["affirmation", "type"],
    "properties": {"affirmation": {"type": "string"}, "type": {"type": "string", "enum": list(TYPES)}}}}}}
EXTRACTEUR = """Tu découpes un texte de guide nautique en affirmations vérifiables. Une affirmation = un fait précis, autonome, réécrit
pour être compris seul (nomme le lieu). Type « securite » : formalités, port d'entrée, douane, profondeurs, fond, abri ou exposition
au vent et à la houle, dangers, interdictions, zones protégées, bouées, tarifs, horaires, services (carburant, eau, avitaillement,
chantier), distances. « histoire » : dates et faits du passé. « evenement » : fêtes, régates, festivals. « autre » : paysage,
ambiance, activités générales. N'invente rien, ne fusionne pas deux faits. Réponds en JSON."""

SCHEMA_VERIF = {"type": "object", "additionalProperties": False, "required": ["faits"], "properties": {"faits": {"type": "array", "items": {
    "type": "object", "additionalProperties": False, "required": ["n", "statut", "correction", "url"],
    "properties": {"n": {"type": "integer"}, "statut": {"type": "string", "enum": ["confirme", "contredit", "introuvable"]},
                   "correction": {"type": "string"}, "url": {"type": "string"}}}}}}
VERIFICATEUR = """Tu es vérificateur de faits pour un guide nautique ; une erreur peut mettre un équipage en danger ou en infraction.
Le « Déjà publié » fourni (fiche_deja_publiee, guide, escales : guide de terrain relu en novembre 2026) est tenu pour vrai : une
affirmation qu'il contient, même reformulée, est « confirme » avec url « guide », sauf si une source officielle ou récente la
contredit (règle changée, port fermé, réserve mal nommée). Vérifie sur le web tout ce que le texte ajoute à ce déjà publié.
Une distance cohérente avec le repère (latitude, longitude) et les voisins fournis est confirmée (url « repère »).
Pour chaque autre affirmation numérotée, cherche une preuve : d'abord les pages officielles fournies (extraits) et les sites officiels du
lieu (autorité portuaire, marina, douane, parc marin, office de tourisme), puis le web (WebSearch, WebFetch). Statut :
- confirme : une source fiable dit la même chose (donne son adresse) ;
- contredit : une source fiable dit autre chose ; « correction » donne le fait juste, en une phrase française, et « url » la source ;
- introuvable : aucune source fiable ne le confirme ni ne le contredit.
Les faits de sécurité passent en premier et exigent une source datée ou officielle ; une règle qui a changé (port d'entrée fermé,
tarif révisé) est « contredit ». N'accepte pas un forum ni un blog seul pour une règle. Une approximation honnête (« environ ») d'un
chiffre juste est confirmée. Réponds en JSON, une entrée par affirmation, dans l'ordre."""

SCHEMA_FICHE = {"type": "object", "additionalProperties": False, "required": ["description", "histoire"], "properties": {
    "description": {"type": "array", "items": {"type": "string"}},
    "histoire": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}}}}
CORRECTEUR = """Tu corriges un texte de guide nautique en français après vérification des faits sur le web. Applique chaque
consigne et rien d'autre : un fait contredit est remplacé par le fait juste, dit en une phrase courte, sans en tirer de conséquence
ni ajouter de règle ; si le fait juste est une absence (« ne fait pas partie de… », « aucun texte n'impose… »), retire simplement la
phrase fausse ; un fait de sécurité introuvable est retiré, ou dit
sans chiffre ni promesse (« renseignez-vous à la capitainerie ») ; un fait d'histoire ou d'événement introuvable est retiré. Garde
le reste mot pour mot, le même format JSON et le même nombre de paragraphes si possible. Jamais de source citée, d'adresse web, de
coordonnée, ni de formule comme « non confirmé ». Réponds en JSON."""


AJUSTEUR = ("Tu ajustes la longueur d'un texte de guide nautique déjà vérifié. Corrige seulement les défauts de longueur indiqués : "
            "resserre les phrases, retire un détail secondaire, sans ajouter, changer ni inventer aucun fait, chiffre ou nom. "
            "Garde les mêmes champs, la même langue et le même ton. Réponds uniquement par le JSON demandé.")


def cmd(cli, modele, systeme, schema, outils, tours):
    return [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(schema), "--model", modele, "--max-turns", str(tours),
            "--no-session-persistence", "--setting-sources", "", "--append-system-prompt", systeme, "--strict-mcp-config",
            "--tools", outils] + (["--allowedTools", "WebSearch", "WebFetch"] if outils else [])


def appeler(cli, texte, modele, systeme, schema, web, cwd):
    env = {k: v for k, v in __import__("os").environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(cmd(cli, modele, systeme, schema, "WebSearch,WebFetch" if web else "", 60 if web else 4), input=texte,
                       capture_output=True, text=True, env=env, cwd=cwd, timeout=1800 if web else 300)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-400:] or f"code {r.returncode}")
    return ri.lire_reponse(r.stdout)


# ---- Sources officielles ----

def references():
    res = {}
    if REFERENCES.exists():
        for x in csv.DictReader(REFERENCES.open(encoding="utf-8")):
            if x["statut"] not in ("mort", "bloque") and x["url"].startswith("http"):
                res.setdefault(x["cle"], []).append(x["url"])
    return res


def lire_page(url):
    """Texte d'une page officielle (curl : urllib échoue en TLS ici), en cache."""
    f = CACHE / f"page-{hashlib.sha1(url.encode()).hexdigest()[:16]}.txt"
    if f.exists():
        return f.read_text(encoding="utf-8")
    r = subprocess.run(["curl", "-sL", "--max-time", "20", "-A", "PortoleaBot/1.0 (+https://portolea.com)", url], capture_output=True)
    t = r.stdout.decode("utf-8", "replace")
    t = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", " ", t, flags=re.S | re.I)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:5000]
    CACHE.mkdir(parents=True, exist_ok=True)
    f.write_text(t, encoding="utf-8")
    return t


def officielles(refs, cles):
    urls = list(dict.fromkeys(u for c in cles for u in refs.get(c, [])))[:4]
    return [{"url": u, "extrait": lire_page(u)[:3000]} for u in urls]


# ---- Cibles ----

def cibles(d):
    """[(cible, nom, contenu à vérifier, clés de sources, genre)] ; genre : fiche, zone (page entière) ou frise."""
    res = []
    for r in rf.lire().values():
        if r.get("relu") in ("non", "web") or r["nom"] in DEJA_RELUS:
            continue
        lieu = next((x for x in d["lieux"] if x["ext_key"] == r["lieu"]), None)
        if not lieu:
            continue
        zs = [z["ext_key"] for z in page_lieu.ancetres(d, lieu["zone_key"])]
        c = {"description": r["texte"].split("\n\n"), "histoire": json.loads(r["histoire"]) if r["histoire"] else []}
        res.append(("fiche:" + r["lieu"], r["nom"], c, [r["lieu"]] + zs + [zs[0].split("/")[0]] if zs else [r["lieu"]], "fiche"))
    par_fichier = {}
    for z in d["zones"]:
        par_fichier.setdefault(ri.fichier(d, z).name, z)
    for f in sorted(ZONES.glob("*.json")):
        j = json.loads(f.read_text(encoding="utf-8"))
        note = j.get("_note", "")
        genre = "zone" if f"D059, {JOUR}" in note else "frise" if f"D131, {JOUR}" in note else None
        if not genre or "zone:" + f.stem in DEJA_RELUS or "Faits vérifiés sur le web" in note:
            continue
        cles = ("description", "arriver", "histoire", "evenements") if genre == "zone" else ("histoire", "evenements")
        z = par_fichier.get(f.name)
        k = z["ext_key"] if z else f.stem
        res.append(("zone:" + f.stem, z["nom"] if z else f.stem, {c: j[c] for c in cles if c in j}, [k, k.split("/")[0]], genre))
    return res


def empreinte(c):
    return hashlib.sha1(json.dumps(c, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


# ---- Vérification d'une cible ----

def a_corriger(faits, verifs):
    o = []
    for f, v in zip(faits, verifs):
        if v["statut"] == "contredit" and v["correction"].strip():
            o.append(f"FAUX : « {f['affirmation']} » → fait juste : {v['correction']}")
        elif v["statut"] == "introuvable" and f["type"] == "securite":
            o.append(f"SÉCURITÉ INTROUVABLE : « {f['affirmation']} » → retirer, ou dire sans chiffre ni promesse")
        elif v["statut"] in ("introuvable", "contredit") and f["type"] in ("histoire", "evenement"):
            o.append(f"{f['type'].upper()} NON ÉTABLI : « {f['affirmation']} » → retirer")
    return o


def controles(genre, c, fiche_publie):
    if genre == "fiche":
        publie, sources, _ = fiche_publie
        return [x for x in rf.defauts(c, publie, sources) if not x.startswith("chiffres du texte publié perdus")]  # le faux part
    if genre == "zone":
        return ri.defauts({"nom_article": "x", **c}, [])
    return ri.defauts_histoire(c, [])


def longueur_seule(refus):
    return bool(refus) and all(re.search(r"caractères|paires au plus", x) for x in refus)


def ajuster(run, genre, corrige, refus, fiche_publie):
    """Un texte corrigé refusé pour sa seule longueur : une passe qui raccourcit, sans toucher aux faits."""
    if not longueur_seule(refus):
        return corrige, refus
    schema = SCHEMA_FICHE if genre == "fiche" else ri.SCHEMA if genre == "zone" else ri.SCHEMA_HISTOIRE
    t = run(f"Texte :\n{json.dumps(corrige, ensure_ascii=False)}\n\nDéfauts de longueur à corriger :\n" + "\n".join(refus),
            "sonnet", AJUSTEUR, schema, False)
    t = {k: v for k, v in t.items() if k in corrige}
    return t, controles(genre, t, fiche_publie)


def traiter(cli, cwd, cible, nom, c, cles, genre, refs, fiche_publie, appel=None):
    """{faits, verifs, corrige (contenu ou None), refus (liste)} pour une cible, en cache."""
    h = empreinte([cible, c])
    cache = CACHE / f"verif-{h[:20]}.json"
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8"))
    run = appel or (lambda t, m, s, sc, w: appeler(cli, t, m, s, sc, w, cwd))
    texte = json.dumps(c, ensure_ascii=False)
    faits = [f for f in run(f"Lieu : {nom}\nTexte :\n{texte}", "haiku", EXTRACTEUR, SCHEMA_EXTRAIT, False)["faits"] if f["type"] in TYPES]
    a_voir = [f for f in faits if f["type"] != "autre"]
    a_voir.sort(key=lambda f: f["type"] != "securite")  # la sécurité d'abord
    verifs = []
    if a_voir:
        demande = (f"Lieu : {nom}\n\nAffirmations :\n" + "\n".join(f"{i}. [{f['type']}] {f['affirmation']}" for i, f in enumerate(a_voir))
                   + "\n\nDéjà publié :\n" + json.dumps(fiche_publie[2], ensure_ascii=False)[:8000]
                   + "\n\nPages officielles du lieu (extraits lus aujourd'hui) :\n" + json.dumps(officielles(refs, cles), ensure_ascii=False))
        rep = {v["n"]: v for v in run(demande, "opus", VERIFICATEUR, SCHEMA_VERIF, True)["faits"]}
        verifs = [rep.get(i, {"n": i, "statut": "introuvable", "correction": "", "url": ""}) for i in range(len(a_voir))]
    consignes = a_corriger(a_voir, verifs)
    corrige, refus = None, []
    if consignes:
        schema = SCHEMA_FICHE if genre == "fiche" else ri.SCHEMA if genre == "zone" else ri.SCHEMA_HISTOIRE
        corrige = run(f"Texte :\n{texte}\n\nConsignes :\n" + "\n".join(consignes), "opus", CORRECTEUR, schema, False)
        corrige = {k: v for k, v in corrige.items() if k in c}
        refus = controles(genre, corrige, fiche_publie)
        corrige, refus = ajuster(run, genre, corrige, refus, fiche_publie)
    o = {"cible": cible, "nom": nom, "genre": genre, "date": date.today().isoformat(), "avant": c, "faits": a_voir,
         "verifs": verifs, "autres": len(faits) - len(a_voir), "consignes": consignes, "corrige": corrige, "refus": refus}
    CACHE.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
    return o


# ---- Écriture ----

def verrou():
    v = open(rf.SORTIE.with_suffix(".verrou"), "w")
    fcntl.flock(v, fcntl.LOCK_EX)
    return v


def journaliser(o):
    with verrou():
        neuf = not JOURNAL.exists()
        with JOURNAL.open("a", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, COLONNES)
            if neuf:
                w.writeheader()
            for fa, v in zip(o["faits"], o["verifs"]):
                w.writerow({"cible": o["cible"], "nom": o["nom"], "type": fa["type"], "affirmation": fa["affirmation"],
                            "statut": v["statut"], "correction": v["correction"], "url": v["url"], "date": o["date"]})


def appliquer(o):
    """Le texte vérifié remplace l'ancien ; refusé, il n'est pas publié."""
    genre, cible = o["genre"], o["cible"]
    if genre == "fiche":
        with verrou():
            lignes = rf.lire()
            r = lignes.get(cible[len("fiche:"):])
            if not r:
                return
            if o["refus"]:
                r["relu"] = "non"
            else:
                if o["corrige"]:
                    r["texte"] = "\n\n".join(rf._typo(x) for x in o["corrige"]["description"])
                    r["histoire"] = json.dumps([[rf._typo(a), rf._typo(b)] for a, b in o["corrige"].get("histoire", [])],
                                               ensure_ascii=False) if o["corrige"].get("histoire") else ""
                r["relu"] = "web"
            rf.ecrire(lignes)
        return
    f = ZONES / f"{cible[len('zone:'):]}.json"
    t = f.read_text(encoding="utf-8")
    j = json.loads(t)
    if o["refus"]:
        if genre == "zone":
            sauve = CACHE / f"zone-refusee-{f.name}"
            sauve.write_text(t, encoding="utf-8")
            f.unlink()  # la page d'île revient sans texte plutôt qu'avec un fait douteux
            return
        j.pop("histoire", None)
    elif o["corrige"]:
        j.update(o["corrige"])
    j["_note"] = j.get("_note", "") + f" Faits vérifiés sur le web le {date.today().isoformat()} (etl/verifier_faits.py)."
    f.write_text(json.dumps(j, ensure_ascii=False, indent=2 if '\n  "' in t else 1) + ("\n" if t.endswith("\n") else ""), encoding="utf-8")


def terrain_zone(cible):
    """Le guide des escales donné au rédacteur de la page d'île (son dossier en cache)."""
    f = CACHE / f"zone-{cible.split(':', 1)[1]}.json"
    doss = json.loads(f.read_text(encoding="utf-8")).get("dossier", {}) if f.exists() else {}
    return ("", [], {k: doss.get(k) for k in ("escales", "guide") if doss.get(k)})


def faite(cible, c):
    return (CACHE / f"verif-{empreinte([cible, c])[:20]}.json").exists()


def verifier(part=None, limite=None, nom=None, appel=None):
    d = donnees.charger()
    tout = [x for x in cibles(d) if not nom or nom.lower() in x[1].lower()]
    if part:
        k, n = map(int, part.split("/"))
        tout = tout[k - 1::n]
    publies = {}
    if any(x[4] == "fiche" for x in tout):
        publies = {l["ext_key"]: (p, rf.sources_guide(f), {("fiche_deja_publiee" if k == "texte_publie" else k): v for k, v in rf.dossier(d, l, f, p).items()
                                                     if k in ("texte_publie", "guide", "repere", "voisins")})
                   for l, f, p in rf.fiches(d)}
    cli = trouver_cli() if appel is None else "test"
    cwd = tempfile.mkdtemp(prefix="portolea-verif-")
    refs = references()
    faits_n = 0
    for i, (cible, nm, c, cles, genre) in enumerate(tout, 1):
        if limite is not None and faits_n >= limite:
            break
        if faite(cible, c):
            continue
        try:
            o = traiter(cli, cwd, cible, nm, c, cles, genre, refs, publies.get(cible[len("fiche:"):]) or terrain_zone(cible), appel)
        except Exception as e:  # noqa: BLE001
            print(f"[{i}/{len(tout)}] {nm} : échec ({str(e)[:200]})", flush=True)
            if "logged in" in str(e).lower() or "limit" in str(e).lower():
                break
            continue
        faits_n += 1
        journaliser(o)
        appliquer(o)
        s = Counter(v["statut"] for v in o["verifs"])
        print(f"[{i}/{len(tout)}] {nm} : {len(o['faits'])} faits ({s['confirme']} confirmés, {s['contredit']} contredits, "
              f"{s['introuvable']} introuvables)" + (f" ; REFUSÉ ({'; '.join(o['refus'])[:200]})" if o["refus"]
                                                     else " ; corrigé" if o["corrige"] else ""), flush=True)


def reprendre(appel=None):
    """Les textes déjà refusés pour leur seule longueur : passe d'ajustement, puis publication s'ils passent."""
    d = donnees.charger()
    publies = {l["ext_key"]: (p, rf.sources_guide(f), {}) for l, f, p in rf.fiches(d)}
    cli = trouver_cli() if appel is None else "test"
    cwd = tempfile.mkdtemp(prefix="portolea-verif-")
    run = appel or (lambda t, m, s, sc, w: appeler(cli, t, m, s, sc, w, cwd))
    for fc in sorted(CACHE.glob("verif-*.json")):
        o = json.loads(fc.read_text(encoding="utf-8"))
        if not o["corrige"] or not longueur_seule(o["refus"]):
            continue
        fp = publies.get(o["cible"][len("fiche:"):], ("", [], {}))
        o["corrige"], o["refus"] = ajuster(run, o["genre"], o["corrige"], o["refus"], fp)
        fc.write_text(json.dumps(o, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"{o['nom']} : " + ("REFUSÉ (" + "; ".join(o["refus"])[:160] + ")" if o["refus"] else "ajusté, publié"), flush=True)
        if o["refus"]:
            continue
        z = ZONES / f"{o['cible'][len('zone:'):]}.json"
        sauve = CACHE / f"zone-refusee-{z.name}"
        if o["genre"] == "zone" and not z.exists() and sauve.exists():
            z.write_text(sauve.read_text(encoding="utf-8"), encoding="utf-8")
        if o["genre"] != "fiche" and z.exists():
            t = z.read_text(encoding="utf-8")
            j = json.loads(t)
            j["_note"] = re.sub(r" Faits vérifiés sur le web le [0-9-]+ \(etl/verifier_faits.py\)\.", "", j.get("_note", ""))
            z.write_text(json.dumps(j, ensure_ascii=False, indent=2 if '\n  "' in t else 1) + ("\n" if t.endswith("\n") else ""), encoding="utf-8")
        appliquer(o)


def etat():
    d = donnees.charger()
    tout = cibles(d)
    faits = [json.loads(f.read_text(encoding="utf-8")) for f in CACHE.glob("verif-*.json")]
    print(f"{len(tout)} textes à vérifier ({Counter(x[4] for x in tout)}), {sum(faite(x[0], x[2]) for x in tout)} vérifiés dans ce passage.")
    c = Counter((f["type"], v["statut"]) for o in faits for f, v in zip(o["faits"], o["verifs"]))
    for t in TYPES[:3]:
        print(f"  {t} : " + ", ".join(f"{s} {c[(t, s)]}" for s in ("confirme", "contredit", "introuvable")))
    print(f"  textes corrigés : {sum(bool(o['corrige']) and not o['refus'] for o in faits)} ; refusés (non publiés) : "
          f"{sum(bool(o['refus']) for o in faits)} ; consignes de retrait ou correction : {sum(len(o['consignes']) for o in faits)}")


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("action", nargs="?", default="etat", choices=["etat", "verifier", "reprendre"])
    a.add_argument("--part")
    a.add_argument("--limite", type=int)
    a.add_argument("--nom")
    args = a.parse_args()
    etat() if args.action == "etat" else reprendre() if args.action == "reprendre" else verifier(args.part, args.limite, args.nom)
