"""Descriptions trop courtes des fiches de mouillage et de port, récrites et étoffées, avec l'histoire du lieu (D131).

Usage : python3 etl/rediger_fiches.py                  état : fiches sous le seuil, déjà rédigées, à rédiger
        python3 etl/rediger_fiches.py rediger [--limite N] [--lieu "bout de nom"] [--bassin cle] [--modele opus]
        python3 etl/rediger_fiches.py rediger --part 1/3   une fiche sur trois (trois rédactions en parallèle)
        python3 etl/rediger_fiches.py rediger --lieux cles.txt   ces seules fiches (une clé par ligne), même longues : textes
                                                    caducs après un découpage de ligne de guide (D138)
        python3 etl/rediger_fiches.py rediger --essai  affiche le dossier de la première fiche sans rien appeler

Une fiche est « courte » quand le texte de sa rubrique « Le mouillage / Le port » fait moins de SEUIL caractères (audit du
17/12, etl/completude_fiches.py). Pour chacune : un dossier (nom, genre, pays, île, repère, texte publié, autres colonnes du
guide, faits du web, voisins) est soumis à `claude -p` (Opus, abonnement, 0 €, WebSearch et WebFetch : Sonnet recollait le
texte publié, essai du 17/12), qui rédige en français une
description de 450 à 900 caractères qui garde tous les faits et chiffres du texte publié, et 0 à 3 faits d'histoire établis du
lieu lui-même. Contrôles par code (etl/rediger_iles.py) : longueurs, aucune coordonnée, adresse web, source citée ni mot interne,
chiffres du texte publié tous repris, rien de trop proche des guides. Puis un second agent (Sonnet, un autre modèle) vérifie les faits sur le web ; ses
erreurs sont renvoyées une fois au rédacteur, puis revérifiées. Un texte refusé est laissé de côté.
Sortie : data/review/descriptions-fiches.csv (lieu, nom, texte, histoire, source = empreinte du texte remplacé, modèle, date,
relu) ; site/page_lieu.etoffee la lit. Une description du fondateur (admin) n'est jamais remplacée ; un texte publié qui
change rend la ligne caduque. Cache : data/raw/ia/fiche-<empreinte du lieu>.json (dossier → réponse).
"""
import csv
import fcntl
import hashlib
import json
import math
import re
import sys
import tempfile
import time
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import attributs_mouillage as am  # noqa: E402
import donnees  # noqa: E402
import fiche_auto  # noqa: E402
import page_lieu  # noqa: E402
import textes_uniques as tu  # noqa: E402
from completer_ia import CACHE, PAUSE, trouver_cli  # noqa: E402
from rediger_iles import COORDONNEE, INTERNE, META, WEB, a_corriger, appeler, erreurs_de_fait  # noqa: E402

SEUIL = 400
SORTIE = page_lieu.TEXTES_FICHES
COLONNES = ["lieu", "nom", "texte", "histoire", "source", "modele", "date", "relu"]
LONGUEUR = (450, 1000)  # description entière ; un paragraphe ≤ 600
GENRES = {"mouillage": "mouillage", "port_marina": "port ou marina"}
POSITION = re.compile(r"\d+\s?°\s?\d*(?:[.,]\d+)?\s?[′'’]?\s?[NSEOW]?")  # « 12°02,05′N » du texte publié : interdite au rédacteur, pas un chiffre à garder

SYSTEME = """Tu es rédacteur de Portolea, guide nautique collaboratif DU_BASSIN, pour des équipages de voiliers de croisière.
On te donne le dossier d'un mouillage ou d'un port : son nom, son île et son pays, son repère, le texte que sa fiche publie
aujourd'hui (trop court), ce que les guides disent d'autre (services, vie à terre) et des faits relevés sur les cartes ouvertes.
Cherche sur le web (5 recherches et 5 pages au plus : sites officiels, parcs marins, autorités portuaires, offices du tourisme,
site de la marina, Wikipédia et ses références), puis rédige en français, dans tes mots, la description de la fiche :
- description : 1 à 3 paragraphes, 450 à 900 caractères en tout. Elle remplace le texte publié : garde TOUS ses faits et TOUS
  ses chiffres (profondeurs, prix, nombre de places, VHF, téléphones, horaires), écrits de la même façon (« 30 », pas « une
  trentaine »). Si le texte publié parle aussi d'un lieu voisin, garde ce fait en nommant ce lieu. Quand le dossier donne
  « meme_ligne » (d'autres escales que les guides traitent sur la même ligne), décris seulement l'escale du dossier : les
  autres ne sont nommées que pour la situer, jamais décrites ni comptées avec elle (pas de « les trois baies »). Ajoute ce qui aide l'équipage : le lieu et son cadre (côte, île, village), l'abri et l'approche, la tenue et le
  fond, l'ambiance, ce qu'on fait à terre ou dans l'eau, ce qu'il faut savoir (réserve, règles). Un port : bassin, accueil des
  visiteurs, services, ville autour.
- histoire : 0 à 3 paires [date ou période, un fait en une phrase] sur le lieu lui-même ou à moins de deux milles (fort,
  épave, phare, plantation, village, événement historique) : seulement des faits établis, sinon une liste vide.
- sources : les adresses des pages lues.
Règles :
- Des faits, en phrases courtes et claires, ton sobre et concret, sans superlatif publicitaire ; jamais une phrase copiée ou
  paraphrasée de près d'un site ou du dossier (pas plus de quatre mots courants à la suite repris des « guide »), jamais « selon
  les guides », jamais le nom d'un guide nautique, d'un site ou d'une application, ni d'un particulier.
- Un seul texte suivi, réécrit en entier : ne recolle pas le texte publié tel quel ; ordre : le lieu et son cadre, puis
  mouiller ou s'amarrer, puis la terre et ce qu'on y fait.
- Ne contredis pas le dossier. N'invente rien ; un fait dont tu n'es pas sûr est omis, pas assorti d'une réserve (jamais
  « non confirmé », « non vérifié », « à vérifier »).
- Parle du lieu, jamais de ta recherche ni du site : pas de « dossier », « Portolea », « source(s) », « je n'ai pas trouvé ».
- Un statut légal (parc, réserve, interdiction de mouiller) ne s'écrit que s'il est confirmé par un site officiel.
- Noms exacts des lieux ; distances et directions vérifiées. Aucune coordonnée GPS, aucune adresse web, aucune date de mise à jour.
Réponds uniquement par le JSON demandé.""".replace("DU_BASSIN", donnees.DU_BASSIN)

VERIFICATEUR = """Tu vérifies, avant publication, la description d'un mouillage ou d'un port écrite pour des équipages de voiliers de
croisière. On te donne la description, ses faits d'histoire et le dossier qui a servi à l'écrire. Vérifie sur le web (6 recherches
et 6 pages au plus) chaque fait : dates et faits d'histoire, statuts (parc, réserve, interdictions), services et équipements,
distances et directions, noms de lieux. Sources : sites officiels, parcs, autorités portuaires, site de la marina, Wikipédia et
ses références ; jamais Navily, Noonsite, ActiveCaptain ni Waterway Guide comme preuve. Les faits repris du « texte_publie » du
dossier sont tenus pour vrais. Renvoie seulement les erreurs certaines, chacune avec la phrase publiée, le problème, la
correction et l'adresse qui la prouve. Ne signale ni le style ni un fait seulement non confirmé. Réponds uniquement par le JSON
demandé."""

SCHEMA = {"type": "object", "additionalProperties": False, "required": ["description", "histoire"],
          "properties": {"description": {"type": "array", "items": {"type": "string"}},
                         "histoire": {"type": "array", "items": {"type": "array", "items": {"type": "string"}}},
                         "sources": {"type": "array", "items": {"type": "string"}},
                         "remarque": {"type": "string"}}}
SCHEMA_VERIF = {"type": "object", "additionalProperties": False, "required": ["erreurs"],
                "properties": {"erreurs": {"type": "array", "items": {
                    "type": "object", "additionalProperties": False, "required": ["phrase", "probleme", "correction", "url"],
                    "properties": {k: {"type": "string"} for k in ("phrase", "probleme", "correction", "url")}}}}}


# ---- Fiches et dossier ----

def fiches(d):
    """[(lieu, fiche, texte publié)] des escales (mouillages, ports) publiées sans description du fondateur, dans l'ordre des chemins."""
    redigees = {json.loads(f.read_text(encoding="utf-8"))["lieu"] for f in (RACINE / "site/contenu/lieux").glob("*.json")}
    res = []
    for lieu in fiche_auto.escales(d, redigees):
        if lieu["type"] not in GENRES or lieu.get("description"):
            continue
        fiche = fiche_auto.construire(d, lieu, [], [], [])
        page_lieu.score_du_lieu(d, fiche_auto.nom_fiche(d, lieu), fiche)  # enregistre le repère de carte : le genre affiché (D115)
        if fiche["etiquette"] != fiche_auto.etiquette(lieu):  # comme site/build.py : « Un quai d'Albanie. », pas « Un port »
            fiche = fiche_auto.construire(d, lieu, [], [], [])
        res.append((lieu, fiche, page_lieu.texte_publie(fiche, lieu, d["par_cle"][lieu["zone_key"]]["nom"])))
    return res


def milles(a, b):
    return 60 * math.degrees(math.acos(min(1, math.sin(math.radians(a[0])) * math.sin(math.radians(b[0]))
                                            + math.cos(math.radians(a[0])) * math.cos(math.radians(b[0])) * math.cos(math.radians(a[1] - b[1])))))


_SOURCES = {}


def faits_sources(cle):
    """[« valeur (libellé) »] des propositions de l'agent appuyées par une page (source web) pour ce lieu, non écartées (D033, D057)."""
    import completer_ia as ci
    if not _SOURCES:
        for chemin, cibles in ((ci.SORTIE, ci.CIBLES), (ci.SORTIE_PORT, ci.CIBLES_PORT)):
            for r in ci.lire(chemin):
                if r.get("source") == "web" and r.get("url") and r.get("relu", "").strip() != "non":
                    _SOURCES.setdefault(r["lieu"], []).append(ci.libelle(r["champ"], r["valeur"], cibles))
    return _SOURCES.get(cle, [])


def dossier(d, lieu, fiche, publie):
    zones = [z["nom"] for z in page_lieu.ancetres(d, lieu["zone_key"])]
    p = fiche.get("guide_source") or fiche.get("guide") or {}
    guide = [f"{t} : {am.nettoyer(x or '')}" for t, x in p.get("colonnes", [])[1:] if (x or "").strip()]
    web = {k: [v for v, _ in vals][:12] for k, vals in am.web_rubriques().get(lieu["ext_key"], {}).items()}
    sources = faits_sources(lieu["ext_key"])
    if sources:  # faits relevés sur des pages officielles (recherches de zone du 18/12) : sinon le rédacteur ne les voit pas
        web["faits_sources"] = sources
    noms = {x["ext_key"]: x for x in d["lieux"]}
    meme_ligne = [fiche_auto.nom_affiche(d, noms[k]) for k in (p.get("partage") or {}).get("cles", []) if k != lieu["ext_key"] and k in noms]
    voisins = sorted((milles((lieu["lat"], lieu["lon"]), (x["lat"], x["lon"])), fiche_auto.nom_affiche(d, x))
                     for x in d["lieux"] if x is not lieu and x["type"] in GENRES and x["lat"] is not None
                     and abs(x["lat"] - lieu["lat"]) < 0.1 and abs(x["lon"] - lieu["lon"]) < 0.1)
    return {"nom": fiche["nom"], "genre": GENRES[lieu["type"]], "pays": zones[0] if zones else "", "zones": zones[1:],
            "repere": f"{lieu['lat']:.3f}, {lieu['lon']:.3f}", "texte_publie": publie, "guide": guide, "faits_web": web,
            "voisins": [f"{n} ({m:.1f} M)" for m, n in voisins if m < 5][:8], **({"meme_ligne": meme_ligne} if meme_ligne else {})}


def sources_guide(fiche):
    p = fiche.get("guide_source") or {}
    return [am.nettoyer(x or "") for _, x in p.get("colonnes", []) if (x or "").strip()]


# ---- Contrôles ----

def defauts(c, publie, sources):
    o = []
    desc = c.get("description", [])
    total = sum(len(x) for x in desc)
    if not 1 <= len(desc) <= 3:
        o.append("description : 1 à 3 paragraphes")
    if not LONGUEUR[0] <= total <= LONGUEUR[1]:
        o.append(f"description : {total} caractères (de {LONGUEUR[0]} à {LONGUEUR[1]})")
    if any(len(x) > 700 for x in desc):
        o.append("description : un paragraphe dépasse 700 caractères")
    if len(c.get("histoire", [])) > 3 or any(len(h) != 2 or len(h[0]) > 40 or len(h[1]) > 220 for h in c.get("histoire", [])):
        o.append("histoire : 3 paires au plus, [date de 40 caractères, fait de 220]")
    perdus = sorted(set(tu.NOMBRE.findall(POSITION.sub(" ", publie))) - set(tu.NOMBRE.findall(" ".join(desc))), key=len)
    if perdus:
        o.append("chiffres du texte publié perdus : " + ", ".join(perdus[:6]))
    for rubrique, texte in [("description", x) for x in desc] + [("histoire", t) for h in c.get("histoire", []) for t in h]:
        if COORDONNEE.search(texte):
            o.append(f"{rubrique} : coordonnée")
        if WEB.search(texte):
            o.append(f"{rubrique} : adresse web")
        if INTERNE.search(texte):
            o.append(f"{rubrique} : mot interne « dossier »")
        if (m := META.search(texte)) or tu.referentiel._NOM.search(texte):
            o.append(f"{rubrique} : parle de ses sources ou du site (« {(m.group(0) if m else 'source').strip()} »)")
        for s in sources:
            if tu.plus_longue_suite(s, texte) > tu.SUITE_MAX or tu.cinq_communs(s, texte) > tu.CINQ_MAX:
                o.append(f"{rubrique} : trop proche du guide (« {texte[:60]}… »)")
                break
    return o


def _typo(x):
    return x.strip().replace("'", "’")


# ---- Écriture ----

def lire():
    if not SORTIE.exists():
        return {}
    with SORTIE.open(encoding="utf-8", newline="") as f:
        return {r["lieu"]: r for r in csv.DictReader(f)}


def ecrire(lignes):
    with SORTIE.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES)
        w.writeheader()
        w.writerows(sorted(lignes.values(), key=lambda r: r["lieu"]))


def ligne(lieu, fiche, publie, c, modele):
    return {"lieu": lieu["ext_key"], "nom": fiche["nom"], "texte": "\n\n".join(_typo(x) for x in c["description"]),
            "histoire": json.dumps([[_typo(a), _typo(b)] for a, b in c.get("histoire", [])], ensure_ascii=False) if c.get("histoire") else "",
            "source": tu.empreinte(publie), "modele": modele, "date": date.today().isoformat(), "relu": ""}


def a_rediger(d, bassin=None, nom=None, cles=None):
    """Les fiches courtes sans texte étoffé à jour, le bassin courant (Antilles) d'abord ; `cles` : ces fiches-là, même longues."""
    faites = lire()
    res = [(l, f, p) for l, f, p in fiches(d) if (l["ext_key"] in cles if cles else len(p) < SEUIL)
           and not (faites.get(l["ext_key"]) and page_lieu.a_jour(faites[l["ext_key"]], f, l, d["par_cle"][l["zone_key"]]["nom"]))
           and (not bassin or donnees.bassin_du_lieu(d, l) == bassin) and (not nom or nom.lower() in l["nom"].lower())]
    return sorted(res, key=lambda x: donnees.bassin_du_lieu(d, x[0]) != donnees.B["cle"])


def etat(d):
    tout = fiches(d)
    courtes = [x for x in tout if len(x[2]) < SEUIL]
    reste = a_rediger(d)
    print(f"{len(tout)} fiches sans description du fondateur ; {len(courtes)} sous {SEUIL} caractères ; "
          f"{len(lire())} textes étoffés écrits ; {len(reste)} à rédiger "
          f"(dont {sum(donnees.bassin_du_lieu(d, l) == donnees.B['cle'] for l, _, _ in reste)} dans le bassin {donnees.B['cle']}).")


def rediger(limite=None, nom=None, bassin=None, modele="opus", essai=False, appel=None, part=None, verif="sonnet", cles=None):
    """`appel(texte)` remplace le CLI dans les tests (le texte du vérificateur commence par « Fiche à vérifier »)."""
    d = donnees.charger()
    cibles = a_rediger(d, bassin, nom, cles)
    if part:  # « 2/3 » : une fiche sur trois, pour trois rédactions en parallèle
        k, n = map(int, part.split("/"))
        cibles = cibles[k - 1::n]
    cli = trouver_cli() if appel is None else "test"
    if not cli and not essai:
        sys.exit("Claude Code introuvable.")
    cwd = tempfile.mkdtemp(prefix="portolea-fiches-")
    ecrites, refusees, interroges = 0, [], 0
    for i, (lieu, fiche, publie) in enumerate(cibles, 1):
        doss = dossier(d, lieu, fiche, publie)
        texte = "Dossier de la fiche :\n" + json.dumps(doss, ensure_ascii=False)
        if essai:
            print(texte, f"\n\n{len(cibles)} fiches à rédiger")
            return 0
        sources = sources_guide(fiche)
        h = hashlib.sha1(json.dumps([doss, modele], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
        cache = CACHE / f"fiche-{hashlib.sha1(lieu['ext_key'].encode()).hexdigest()[:16]}.json"
        reponse = None
        if cache.exists():
            j = json.loads(cache.read_text(encoding="utf-8"))
            if j.get("empreinte") == h and j.get("verifie") and not defauts(j["reponse"], publie, sources):
                reponse = j["reponse"]
        if reponse is None:
            if limite is not None and interroges >= limite:
                break
            interroges += 1

            def ecrire_(t):
                return appeler(cli, t, modele, cwd, SYSTEME, SCHEMA) if appel is None else appel(t)

            def verifier_(r):
                t = ("Fiche à vérifier :\n" + json.dumps({k: r.get(k) for k in ("description", "histoire")}, ensure_ascii=False)
                     + "\n\nDossier :\n" + json.dumps(doss, ensure_ascii=False))
                return appeler(cli, t, verif, cwd, VERIFICATEUR, SCHEMA_VERIF) if appel is None else appel(t)  # un autre modèle relit
            try:
                reponse = ecrire_(texte)
                if (err := defauts(reponse, publie, sources)):
                    reponse = ecrire_(a_corriger(texte, reponse, err))
                faux = []
                if not defauts(reponse, publie, sources):
                    faux = erreurs_de_fait(verifier_(reponse))
                    if faux:
                        reponse = ecrire_(a_corriger(texte, reponse, faux))
                        faux = erreurs_de_fait(verifier_(reponse)) if not defauts(reponse, publie, sources) else []
                reponse["_faux"] = faux
            except Exception as e:  # noqa: BLE001 — fiche suivante, l'erreur est dite
                print(f"[{i}/{len(cibles)}] {fiche['nom']} : échec ({str(e)[:200]})")
                if "logged in" in str(e).lower() or "limit" in str(e).lower():
                    break
                continue
            CACHE.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"empreinte": h, "date": date.today().isoformat(), "modele": modele, "dossier": doss,
                                         "reponse": reponse, "verifie": not reponse["_faux"] and not defauts(reponse, publie, sources)},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(PAUSE if appel is None else 0)
        err = defauts(reponse, publie, sources) + reponse.get("_faux", [])
        if err:
            refusees.append(fiche["nom"])
            print(f"[{i}/{len(cibles)}] {fiche['nom']} : refusé ({' ; '.join(err)[:300]})")
            continue
        with open(SORTIE.with_suffix(".verrou"), "w") as v:  # plusieurs rédactions (--part) : une écriture à la fois
            fcntl.flock(v, fcntl.LOCK_EX)
            lignes = lire()
            lignes[lieu["ext_key"]] = ligne(lieu, fiche, publie, reponse, modele)
            ecrire(lignes)
        ecrites += 1
        print(f"[{i}/{len(cibles)}] {fiche['nom']} : {sum(len(x) for x in reponse['description'])} car. "
              f"(avant {len(publie)}), {len(reponse.get('histoire', []))} faits d'histoire")
    print(f"\n{ecrites} textes écrits ({interroges} fiches interrogées)" + (f" ; refusés : {', '.join(refusees)}" if refusees else ""))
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
    if args and args[0] == "rediger":
        lim = option("--limite")
        fichier = option("--lieux")
        rediger(int(lim) if lim else None, option("--lieu"), option("--bassin"), option("--modele", "opus"), "--essai" in args,
                part=option("--part"), cles={x.strip() for x in Path(fichier).read_text(encoding="utf-8").splitlines() if x.strip()} if fichier else None)
    else:
        etat(donnees.charger())
