"""Textes des îles, archipels et régions sans texte rédigé (D059) : site/contenu/zones/<zone>.json, publiés sans relecture (D057).

Usage : python3 etl/rediger_iles.py                 toutes les zones sans texte qui ont au moins une escale publiée
        python3 etl/rediger_iles.py --zone "Culebra"  une seule zone (bout de nom)
        python3 etl/rediger_iles.py --limite 5        s'arrêter après 5 zones interrogées
        python3 etl/rediger_iles.py --essai           affiche le dossier de la première zone sans rien appeler
        python3 etl/rediger_iles.py --modele haiku    modèle (défaut : sonnet ; haiku inventait trop, relecture du 26/11)
        python3 etl/rediger_iles.py --histoire        ajoute seulement frise et fêtes aux pages qui ont un texte sans frise (D131)
        python3 etl/rediger_iles.py --refaire         récrit aussi les textes déjà rédigés par l'agent (D059), jamais les autres

Pour chaque zone : un dossier (nom, niveau, pays, zone parente, escales publiées et ce que les guides en disent) est soumis à
Claude Code en ligne de commande (`claude -p`, abonnement du fondateur, aucune clé API), qui cherche sur le web (WebSearch,
WebFetch) puis rédige, en français et dans ses mots, le même texte qu'une île rédigée à la main : nom avec article, deux ou trois
paragraphes « Découvrir », « Arriver par la mer », une frise d'histoire et les fêtes annuelles. Contrôles par code avant écriture :
format de la page (page_zone.valider), longueurs, aucune coordonnée, aucune adresse web ni source citée, ressemblance avec les
guides (site/textes_uniques : plus longue suite de mots courants, part des suites de cinq mots), aucune mention de la recherche ni
du site (« les sources », « escale publiée »). Puis un second agent vérifie chaque fait sur le web ; ses erreurs sont renvoyées au
rédacteur une fois, puis revérifiées. Un texte refusé est laissé de côté. Un texte rédigé à la main n'est jamais remplacé.
Cache : data/raw/ia/zone-<zone>.json (empreinte du dossier → réponse) : rien n'est régénéré si les escales et les guides n'ont pas changé.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unicodedata
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import attributs_mouillage as am  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_zone  # noqa: E402
import textes_uniques as tu  # noqa: E402
from completer_ia import CACHE, DELAI, PAUSE, lire_reponse, trouver_cli  # noqa: E402

NIVEAUX = ("ile", "archipel", "region", "pays")  # D131 : les pays des nouveaux bassins aussi
TYPES = {"mouillage": "mouillage", "port_marina": "port ou marina", "plongee": "plongée"}  # sinon : point d’intérêt
GUIDE_MAX, ESCALES_MAX, TOURS = 6000, 40, 24
LONGUEURS = {"paragraphe": 900, "titre": 60, "arriver": 400, "date": 40, "fait": 220, "evenement": 240, "nom": 80}
COORDONNEE = re.compile(r"\d+\s?°|\b\d{1,3}[.,]\d{4,}\b")
WEB = re.compile(r"https?://|www\.|\.com\b|\.org\b", re.I)
INTERNE = re.compile(r"\bdossiers?\b", re.I)  # le mot de la consigne, pas du lecteur
# Le texte parle du lieu, jamais de la recherche qui l'a écrit ni du site (relecture du 26/11 : 130 textes sur 199).
META = re.compile(r"\b(?:une|des|les|aucune|plusieurs|certaines|d['’]autres) sources?\b(?! (?:chaud|therm|sulf|soufr|d['’]eau|de |du |naturel|minéral))"
                  r"|\bsources? (?:consultées|disponibles|citent|signale|divergent|indiquent|mentionnent|récentes)"
                  r"|\bselon (?:les|des|un|une|certain\w*) (?:sources?|guides?|avis|sites?|récits?|annonces?|témoignages?|comptes|"
                  r"navigateurs|plaisanciers|informations|listes)|Portolea|\b(?:escales?|points?|mouillages?|ports?) publiée?s?"
                  r"|(?:^|[\s«(])(?:je\s|j[’'](?:ai|avais|en|y)\b)|\bcitée?s? comme\b|\brécits?\b|comptes? rendus|\bpas trouvé\b", re.I)
GENERIQUES = {"ile", "isla", "island", "los", "las", "les", "the", "st", "saint", "cay", "cays", "cote", "baie", "de", "du", "et"}

SYSTEME = """Tu es rédacteur de Portolea, guide nautique collaboratif DU_BASSIN, pour des équipages de voiliers de croisière.
On te donne le dossier d'une île (ou d'un archipel, d'une région) : son pays, la zone qui la contient, ses mouillages et ports
connus et ce que les guides en disent. Cherche d'abord sur le web (6 recherches et 6 pages au plus, en français, en anglais ou en
espagnol : sites officiels, parcs et réserves marines, douanes, autorités portuaires, offices du tourisme, Wikipédia en suivant
ses références), puis rédige en français, dans tes mots, le texte de sa page, comme l'auteur d'un guide qui connaît l'endroit.
Champs :
- nom_article : le nom tel qu'il suit « Découvrir » (« Anguilla », « la Barbade », « les Exumas »).
- description : 2 ou 3 paragraphes de 50 à 120 mots. Le premier dit l'île elle-même (géographie, caractère, pourquoi y venir) ;
  le suivant, ce qui compte pour un voilier (où mouiller, où entrer, ce qu'on trouve à terre), d'après les escales du dossier.
  Une île sans mouillage ni port connu (seulement des points d'intérêt) : dis ce qu'on sait de son approche et de ses abris,
  sans rien promettre ; si on n'y mouille pas ou si on n'y débarque pas, dis-le.
- arriver : 2 ou 3 paires [titre court, texte de 300 caractères au plus] : port d'entrée et formalités, mouillages et ports,
  services ou approche. Sans port d'entrée sur l'île, dis où se fait l'entrée dans le pays si tu le sais.
- histoire : 2 à 5 paires [date ou période, un fait en une phrase], seulement des faits établis.
- evenements : 0 à 3 fêtes ou régates annuelles sûres, {mois: [numéros de 1 à 12], nom, texte d'une phrase}.
- sources : les adresses des pages lues.
Règles :
- Des faits, en phrases courtes et claires, ton sobre et concret ; jamais une phrase copiée ou paraphrasée de près d'un site ou du
  dossier (reprends les faits du « guide », jamais ses tournures : pas plus de quatre mots courants à la suite), jamais « selon les guides », jamais le nom d'un guide nautique, d'un site ou d'une application, ni d'un particulier.
- Ne contredis pas le dossier. N'invente rien : un champ dont tu ne sais rien reste vide (liste vide).
- Parle du lieu, jamais de ta recherche ni du site : pas de « dossier », « Portolea », « escale publiée », « source(s) »,
  « selon les récits », « je n'ai pas trouvé ». Un fait dont tu n'es pas sûr est omis, pas assorti d'une réserve.
- Un statut légal (parc national, réserve, interdiction) ne s'écrit que s'il est confirmé par un site officiel ou l'organisme
  gestionnaire, pas par Wikipédia seule.
- Sécurité d'abord, et précise quand tu la sais : réserve ou parc marin, interdiction de mouiller ou de débarquer, mouillage de
  nuit interdit, permis et qui le délivre, ports d'entrée, risques connus et récents (vols, abordages).
- Noms exacts des lieux (pas « Cooper » pour Cooper Island) ; distances et directions vérifiées sur la carte.
- Aucune coordonnée GPS, aucune adresse web dans les textes, aucune date de mise à jour. Pas de formule répétée
  (« sans garantie », « à vérifier ») : un chiffre douteux n'est pas donné.
Réponds uniquement par le JSON demandé.""".replace("DU_BASSIN", donnees.DU_BASSIN)

VERIFICATEUR = """Tu vérifies, avant publication, la page d'une île écrite pour des équipages de voiliers de croisière. On te donne
la page (nom, paragraphes, arrivée par la mer, histoire, fêtes) et le dossier qui a servi à l'écrire. Vérifie sur le web (8 recherches
et 8 pages au plus) chaque fait : dates, statuts (parc, réserve, interdictions de mouiller, de débarquer ou de nuit), permis, ports
d'entrée et formalités, risques de sécurité, distances et directions, noms de lieux, services à terre. Sources : sites officiels,
parcs et réserves, douanes, autorités portuaires, Wikipédia et ses références ; jamais Navily, Noonsite, ActiveCaptain ni Waterway
Guide comme preuve. Un statut légal (parc national, réserve, aire protégée, interdiction) se prouve par un texte officiel ou la liste
de l'organisme gestionnaire, pas par Wikipédia seule : sans cette preuve, signale-le comme une erreur. Renvoie seulement les erreurs certaines, chacune avec la phrase publiée, le problème, la correction et l'adresse
qui la prouve ; ajoute un risque de sécurité ou une règle majeure que la page omet alors qu'elle est établie (« phrase » vide).
Ne signale ni le style ni un fait seulement non confirmé. Réponds uniquement par le JSON demandé."""

SCHEMA_VERIF = {"type": "object", "additionalProperties": False, "required": ["erreurs"],
                "properties": {"erreurs": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["phrase", "probleme", "correction", "url"],
                    "properties": {"phrase": {"type": "string"}, "probleme": {"type": "string"}, "correction": {"type": "string"},
                                   "url": {"type": "string"}}}}}}

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["nom_article", "description", "arriver", "histoire", "evenements"],
          "properties": {
              "nom_article": {"type": "string"},
              "description": {"type": "array", "items": {"type": "string"}},
              "arriver": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
              "histoire": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
              "evenements": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["mois", "nom", "texte"],
                                                         "properties": {"mois": {"type": "array", "items": {"type": "integer"}},
                                                                        "nom": {"type": "string"}, "texte": {"type": "string"}}}},
              "sources": {"type": "array", "items": {"type": "string"}},
              "remarque": {"type": "string"}}}


# ---- Zones et dossier ----

def fichier(d, z):
    """site/contenu/zones/<chemin sans la langue, tirets>.json, comme page_zone.contenu_zone."""
    relatif = d["chemins"][z["ext_key"]]
    return page_zone.CONTENU / (relatif.strip("/").split("/", 1)[1].replace("/", "-") + ".json")


def ecrit_par_l_agent(f):
    """Un texte de l'agent (D059), que --refaire peut remplacer ; jamais un texte du fondateur ou d'une autre session."""
    return f.exists() and "D059" in json.loads(f.read_text(encoding="utf-8")).get("_note", "")


def zones(d, nom=None, refaire=False, tous=False):
    """[(zone, lieux publiés de la zone et de ses sous-zones)] : îles, archipels et régions sans texte rédigé qui ont une page
    (au moins un lieu publié, escale ou point d'intérêt), les plus fournies d'abord ; `nom` : celles dont le nom contient ce bout."""
    enfants = {}
    for z in d["zones"]:
        enfants.setdefault(z.get("parent"), []).append(z["ext_key"])

    def sous(cle):
        o = {cle}
        for e in enfants.get(cle, []):
            o |= sous(e)
        return o
    escales = sorted(d["lieux"], key=lambda l: l["type"] not in TYPES)  # les escales d'abord, puis les points d'intérêt
    res = []
    for z in d["zones"]:
        if z["niveau"] not in NIVEAUX or (not tous and fichier(d, z).exists() and not (refaire and ecrit_par_l_agent(fichier(d, z)))):
            continue
        if nom and nom.lower() not in z["nom"].lower():
            continue
        cles = sous(z["ext_key"])
        ici = [l for l in escales if l["zone_key"] in cles]
        if ici:
            res.append((z, ici))
    return sorted(res, key=lambda x: -len(x[1]))


def dossier(d, z, escales, passages):
    """Ce que l'agent reçoit : la zone, son pays et sa zone parente, ses escales et le texte des guides qui les décrit."""
    parent = d["par_cle"].get(z.get("parent")) or {}
    guide, vus, taille = [], set(), 0
    for l in escales:
        p = passages.get(l["ext_key"])
        if not p:
            continue
        for titre, texte in p.get("colonnes", []):
            propre = am.nettoyer(texte or "")
            ligne = f"{p.get('titre') or fiche_auto.nom_affiche(d, l)} — {titre} : {propre}"
            if propre and propre not in vus and taille + len(ligne) <= GUIDE_MAX:  # un passage partagé par plusieurs escales : une fois
                vus.add(propre)
                guide.append(ligne)
                taille += len(ligne)
    return {"zone": z["nom"], "niveau": {"ile": "île", "archipel": "archipel", "region": "région", "pays": "pays"}[z["niveau"]],
            "pays": donnees.imp.PAYS[z["pays"]], "dans": parent.get("nom", ""),
            "escales": [f"{fiche_auto.nom_affiche(d, l)} ({TYPES.get(l['type'], 'point d’intérêt')})" for l in escales[:ESCALES_MAX]],
            "guide": guide}


def sources_guide(doss):
    """Les textes des guides du dossier, pour le contrôle de ressemblance."""
    return [ligne.split(" : ", 1)[-1] for ligne in doss["guide"]]


# ---- Contrôles ----

def textes(c):
    """[(rubrique, texte)] de tous les textes rédigés d'une réponse."""
    o = [("nom_article", c.get("nom_article", ""))]
    o += [("description", x) for x in c.get("description", [])]
    o += [("arriver", t) for x in c.get("arriver", []) for t in x]
    o += [("histoire", t) for x in c.get("histoire", []) for t in x]
    o += [("evenements", x.get(k, "")) for x in c.get("evenements", []) for k in ("nom", "texte")]
    return o


def defauts(c, sources):
    """Ce qui empêche de publier : format de page, nombre de paragraphes, longueurs, coordonnée, adresse web, source citée,
    texte trop proche d'un passage des guides."""
    o = page_zone.valider({k: v for k, v in c.items() if k in page_zone.CLES}, False)  # sources, _tours : hors page
    if not 2 <= len(c.get("description", [])) <= 3:
        o.append("description : 2 ou 3 paragraphes")
    if not 1 <= len(c.get("arriver", [])) <= 3:
        o.append("arriver : 1 à 3 paires")
    if len(c.get("histoire", [])) > 5 or len(c.get("evenements", [])) > 3:
        o.append("histoire : 5 au plus ; evenements : 3 au plus")
    plafonds = {"nom_article": LONGUEURS["nom"], "description": LONGUEURS["paragraphe"], "arriver": LONGUEURS["arriver"],
                "histoire": LONGUEURS["fait"], "evenements": LONGUEURS["evenement"]}
    for rubrique, texte in textes(c):
        if len(texte) > plafonds[rubrique]:
            o.append(f"{rubrique} : {len(texte)} caractères (max {plafonds[rubrique]})")
        if COORDONNEE.search(texte):
            o.append(f"{rubrique} : coordonnée")
        if WEB.search(texte):
            o.append(f"{rubrique} : adresse web")
        if INTERNE.search(texte):
            o.append(f"{rubrique} : mot interne « dossier »")
        if re.search(r"selon (?:les|un|des) (?:guides?|avis|sites?)|d[’']après les guides", texte, re.I):
            o.append(f"{rubrique} : source citée")
        if (m := META.search(texte)):
            o.append(f"{rubrique} : parle de ses sources ou du site (« {m.group(0).strip()} »)")
        if rubrique == "nom_article":
            continue
        for s in sources:
            if tu.plus_longue_suite(s, texte) > tu.SUITE_MAX or tu.cinq_communs(s, texte) > tu.CINQ_MAX:
                o.append(f"{rubrique} : trop proche du guide (« {texte[:60]}… »)")
                break
    return o


def _sans_accents(x):
    return "".join(c for c in unicodedata.normalize("NFD", x.lower()) if unicodedata.category(c) != "Mn")


def nom_article(propose, zone):
    """Le nom proposé s'il reprend un mot du nom de la zone (« Margarita » pour Isla Margarita), sinon le nom de la zone
    (« Saint-Jean » n'est pas St John)."""
    mots = {m for m in re.findall(r"[a-z]{2,}", _sans_accents(zone)) if m not in GENERIQUES}
    return propose if not mots or mots & set(re.findall(r"[a-z]{2,}", _sans_accents(propose))) else zone


def _typo(x):
    return x.strip().replace("'", "’")  # l’apostrophe des textes rédigés


def contenu(c, doss, modele):
    """Le JSON de la page : les champs remplis, avec la provenance en _note (interne, jamais affichée)."""
    o = {"_note": f"Rédigé par l'agent (D059, {date.today().isoformat()}, {modele}) d'après les guides des escales et le web"
                  + (f" : {', '.join(s[:6])}" if (s := [u for u in c.get("sources", []) if "navily" not in u.lower()]) else "") + ". Vérifié par un second agent, publié sans relecture (D057).",
         "nom_article": _typo(nom_article(c["nom_article"], doss.get("zone", c["nom_article"]))), "description": [_typo(x) for x in c["description"]],
         "arriver": [[_typo(a), _typo(b)] for a, b in c["arriver"]]}
    if c.get("histoire"):
        o["histoire"] = [[_typo(a), _typo(b)] for a, b in c["histoire"]]
    if c.get("evenements"):
        o["evenements"] = [{"mois": sorted(set(x["mois"])), "nom": _typo(x["nom"]), "texte": _typo(x["texte"])} for x in c["evenements"]]
    return o


# ---- Appel ----

def commande(cli, modele, systeme=SYSTEME, schema=SCHEMA):
    return [cli, "-p", "--output-format", "json", "--json-schema", json.dumps(schema), "--model", modele, "--max-turns", str(TOURS),
            "--no-session-persistence", "--setting-sources", "", "--append-system-prompt", systeme,
            "--strict-mcp-config", "--tools", "WebSearch,WebFetch", "--allowedTools", "WebSearch", "WebFetch"]


def appeler(cli, texte, modele, cwd, systeme=SYSTEME, schema=SCHEMA):
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(commande(cli, modele, systeme, schema), input=texte, capture_output=True, text=True, env=env, cwd=cwd, timeout=DELAI)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-400:] or f"code {r.returncode}")
    return lire_reponse(r.stdout)


def empreinte(doss, modele):
    return hashlib.sha1(json.dumps([doss, modele], ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()


def a_verifier(reponse, doss):
    """Ce que reçoit le vérificateur : la page et son dossier."""
    page = {k: v for k, v in reponse.items() if k in page_zone.CLES}
    return "Page à vérifier :\n" + json.dumps(page, ensure_ascii=False) + "\n\nDossier :\n" + json.dumps(doss, ensure_ascii=False)


def a_corriger(texte, reponse, erreurs):
    """La demande de correction : le dossier, la réponse refusée et ce qui ne va pas."""
    return (texte + "\n\nTa réponse précédente a été refusée : " + " ; ".join(erreurs) + ". Corrige ces points (supprime une phrase "
            "que tu ne peux pas corriger sûrement) et renvoie la page entière.\n"
            + json.dumps({k: v for k, v in reponse.items() if not k.startswith("_")}, ensure_ascii=False))


def erreurs_de_fait(verif):
    return [f"fait faux : « {e['phrase'][:120]} » → {e['correction'][:200]}" if e.get("phrase") else f"omis : {e['correction'][:200]}"
            for e in verif.get("erreurs", [])]


def run(nom=None, limite=None, essai=False, modele="sonnet", appel=None, refaire=False):
    """`appel(texte)` remplace l'appel au CLI dans les tests (rédacteur et vérificateur : le texte du vérificateur commence par
    « Page à vérifier »)."""
    d = donnees.charger()
    passages = fiche_auto.passages()
    cibles = zones(d, nom, refaire)
    cli = trouver_cli() if appel is None else "test"
    if not cli and not essai:
        sys.exit("Claude Code introuvable : installer le CLI `claude` (ou l'application de bureau Claude) et s'y connecter.")
    cwd = tempfile.mkdtemp(prefix="portolea-iles-")  # hors du projet : aucun CLAUDE.md ni réglage n'est chargé

    def ecrire_(texte):
        return appeler(cli, texte, modele, cwd) if appel is None else appel(texte)

    def verifier_(reponse, doss):
        texte = a_verifier(reponse, doss)
        return appeler(cli, texte, modele, cwd, VERIFICATEUR, SCHEMA_VERIF) if appel is None else appel(texte)

    ecrites, refusees, interroges = [], [], 0
    for i, (z, escales) in enumerate(cibles, 1):
        doss = dossier(d, z, escales, passages)
        texte = "Dossier de la zone :\n" + json.dumps(doss, ensure_ascii=False)
        if essai:
            print(texte)
            print(f"\n{len(cibles)} zones sans texte ; {len(escales)} escales, {len(doss['guide'])} passages des guides — {z['nom']}")
            return []
        slug = fichier(d, z).stem
        cache = CACHE / f"zone-{slug}.json"
        h = empreinte(doss, modele)
        sources = sources_guide(doss)
        reponse = None
        if cache.exists():
            j = json.loads(cache.read_text(encoding="utf-8"))
            if j.get("empreinte") == h and j.get("verifie") and not defauts(j["reponse"], sources):  # un refus est retenté
                reponse = j["reponse"]
        if reponse is None:
            if limite is not None and interroges >= limite:
                break
            interroges += 1
            try:
                reponse = ecrire_(texte)
                if (erreurs := defauts(reponse, sources)):  # une seconde chance, défauts à l'appui
                    reponse = ecrire_(a_corriger(texte, reponse, erreurs))
                faux = []
                if not defauts(reponse, sources):  # le vérificateur, puis une correction et une seconde vérification
                    faux = erreurs_de_fait(verifier_(reponse, doss))
                    if faux:
                        reponse = ecrire_(a_corriger(texte, reponse, faux))
                        faux = erreurs_de_fait(verifier_(reponse, doss)) if not defauts(reponse, sources) else []
                reponse["_faux"] = faux
            except Exception as e:  # noqa: BLE001 — on passe à la zone suivante, l'erreur est dite
                print(f"[{i}/{len(cibles)}] {z['nom']} : échec ({str(e)[:200]})")
                if "logged in" in str(e).lower():
                    sys.exit(f"Claude Code n'est pas connecté : lancer une fois dans le Terminal\n  \"{cli}\" auth login\npuis relancer.")
                continue
            CACHE.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"empreinte": h, "date": date.today().isoformat(), "modele": modele, "dossier": doss,
                                         "reponse": reponse, "verifie": not reponse["_faux"] and not defauts(reponse, sources)},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(PAUSE if appel is None else 0)
        erreurs = defauts(reponse, sources) + reponse.get("_faux", [])
        if erreurs:
            refusees.append(z["nom"])
            print(f"[{i}/{len(cibles)}] {z['nom']} : refusé ({' ; '.join(erreurs)[:300]})")
            continue
        cible = fichier(d, z)
        if cible.exists() and not (refaire and ecrit_par_l_agent(cible)):  # rédigé entre-temps (fondateur, autre session) : jamais remplacé
            continue
        cible.write_text(json.dumps(contenu(reponse, doss, modele), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        ecrites.append(z["nom"])
        print(f"[{i}/{len(cibles)}] {z['nom']} : {len(reponse['description'])} paragraphes, {len(reponse.get('histoire', []))} dates, "
              f"{len(reponse.get('evenements', []))} fêtes · {reponse.get('_tours')} tours")
    if not essai:
        print(f"\n{len(ecrites)} textes écrits dans site/contenu/zones/ ({interroges} zones interrogées)"
              + (f" ; refusés : {', '.join(refusees)}" if refusees else ""))
    return ecrites


# ---- Histoire seule (D131) : pages qui ont leur texte mais pas de frise ----

SCHEMA_HISTOIRE = {"type": "object", "additionalProperties": False, "required": ["histoire", "evenements"],
                   "properties": {k: SCHEMA["properties"][k] for k in ("histoire", "evenements", "sources", "remarque")}}
CONSIGNE_HISTOIRE = ("\n\nCette page a déjà son texte, ci-dessous : ne le réécris pas. Rédige seulement les champs histoire (2 à 5 "
                     "paires, faits établis du lieu, de ses premiers habitants à aujourd'hui) et evenements (0 à 3 fêtes ou régates "
                     "annuelles sûres), avec les mêmes règles ; une liste vide si rien n'est établi.\nTexte de la page :\n")


def sans_histoire(d, nom=None):
    """[(zone, lieux)] des zones dont la page a un texte (de n'importe qui) mais pas de frise d'histoire."""
    return [(z, ici) for z, ici in zones(d, nom, tous=True)
            if fichier(d, z).exists() and "histoire" not in json.loads(fichier(d, z).read_text(encoding="utf-8"))]


def defauts_histoire(c, sources):
    """Les défauts de la seule frise et des fêtes (defauts() sur une page minimale, filtrés)."""
    page = {"nom_article": "x", "description": ["x", "x"], "arriver": [["x", "x"]], "histoire": c.get("histoire", []),
            "evenements": c.get("evenements", [])}
    return [x for x in defauts(page, sources) if x.startswith(("histoire", "evenements"))]


def completer_histoire(nom=None, limite=None, modele="sonnet", appel=None):
    d = donnees.charger()
    passages = fiche_auto.passages()
    cli = trouver_cli() if appel is None else "test"
    cwd = tempfile.mkdtemp(prefix="portolea-iles-")
    cibles = sans_histoire(d, nom)
    ecrites, interroges = 0, 0
    for i, (z, escales) in enumerate(cibles, 1):
        f = fichier(d, z)
        page = json.loads(f.read_text(encoding="utf-8"))
        doss = dossier(d, z, escales, passages)
        texte = ("Dossier de la zone :\n" + json.dumps(doss, ensure_ascii=False) + CONSIGNE_HISTOIRE
                 + json.dumps({k: v for k, v in page.items() if not k.startswith("_")}, ensure_ascii=False))
        sources = sources_guide(doss)
        cache = CACHE / f"zone-histoire-{f.stem}.json"
        h = empreinte([doss, page.get("description")], modele)
        reponse = None
        if cache.exists():
            j = json.loads(cache.read_text(encoding="utf-8"))
            if j.get("empreinte") == h and j.get("verifie"):
                reponse = j["reponse"]
        if reponse is None:
            if limite is not None and interroges >= limite:
                break
            interroges += 1
            try:
                reponse = appeler(cli, texte, modele, cwd, schema=SCHEMA_HISTOIRE) if appel is None else appel(texte)
                if (err := defauts_histoire(reponse, sources)):
                    reponse = appeler(cli, a_corriger(texte, reponse, err), modele, cwd, schema=SCHEMA_HISTOIRE) if appel is None else appel(texte)
                faux = []
                if not defauts_histoire(reponse, sources) and (reponse.get("histoire") or reponse.get("evenements")):
                    t = a_verifier(reponse, doss)
                    faux = erreurs_de_fait(appeler(cli, t, modele, cwd, VERIFICATEUR, SCHEMA_VERIF) if appel is None else appel(t))
                    if faux:
                        reponse = appeler(cli, a_corriger(texte, reponse, faux), modele, cwd, schema=SCHEMA_HISTOIRE) if appel is None else appel(texte)
                        t = a_verifier(reponse, doss)
                        faux = erreurs_de_fait(appeler(cli, t, modele, cwd, VERIFICATEUR, SCHEMA_VERIF) if appel is None else appel(t)) \
                            if not defauts_histoire(reponse, sources) else []
                reponse["_faux"] = faux
            except Exception as e:  # noqa: BLE001
                print(f"[{i}/{len(cibles)}] {z['nom']} : échec ({str(e)[:200]})")
                continue
            CACHE.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"empreinte": h, "date": date.today().isoformat(), "modele": modele, "reponse": reponse,
                                         "verifie": not reponse["_faux"] and not defauts_histoire(reponse, sources)},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(PAUSE if appel is None else 0)
        err = defauts_histoire(reponse, sources) + reponse.get("_faux", [])
        if err or not reponse.get("histoire"):
            print(f"[{i}/{len(cibles)}] {z['nom']} : " + (f"refusé ({' ; '.join(err)[:300]})" if err else "aucun fait d'histoire établi"))
            continue
        brut = f.read_text(encoding="utf-8")
        page = json.loads(brut)
        if "histoire" in page:  # écrite entre-temps
            continue
        page["histoire"] = [[_typo(a), _typo(b)] for a, b in reponse["histoire"]]
        if reponse.get("evenements") and not page.get("evenements"):
            page["evenements"] = [{"mois": sorted(set(x["mois"])), "nom": _typo(x["nom"]), "texte": _typo(x["texte"])} for x in reponse["evenements"]]
        page["_note"] = (page.get("_note", "") + f" Histoire ajoutée par l'agent (D131, {date.today().isoformat()}, {modele}), vérifiée par un second agent.").strip()
        retrait = 2 if brut.startswith('{\n  "') else 1
        f.write_text(json.dumps(page, ensure_ascii=False, indent=retrait) + "\n", encoding="utf-8")
        ecrites += 1
        print(f"[{i}/{len(cibles)}] {z['nom']} : {len(page['histoire'])} dates, {len(reponse.get('evenements', []))} fêtes")
    print(f"\n{ecrites} frises ajoutées ({interroges} zones interrogées sur {len(cibles)})")
    return ecrites


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    args = sys.argv[1:]

    def option(nom, defaut=None):
        if nom in args:
            i = args.index(nom)
            v = args[i + 1]
            del args[i:i + 2]
            return v
        return defaut

    zone_, limite_, modele_ = option("--zone"), option("--limite"), option("--modele", "sonnet")
    if "--histoire" in args:
        completer_histoire(zone_, int(limite_) if limite_ else None, modele_)
        sys.exit()
    run(zone_, limite=int(limite_) if limite_ else None, essai="--essai" in args, modele=modele_, refaire="--refaire" in args)
