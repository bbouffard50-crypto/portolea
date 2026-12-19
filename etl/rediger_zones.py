"""Pages de zone au niveau de la Martinique (retour du fondateur du 18/12) : site/contenu/zones/<zone>.json complets.

Usage : python3 etl/rediger_zones.py --zone "Croatie"     une zone (bout de nom, comme rediger_iles.py)
        python3 etl/rediger_zones.py --zone Corse --essai  affiche le dossier sans rien appeler
        python3 etl/rediger_zones.py --limite 5            toutes les zones sans texte ou au texte court de l'agent, 5 au plus
        python3 etl/rediger_zones.py --part 2/4 --sauf FR  la 2e des 4 parts (processus en parallèle), sans les zones françaises

Même chaîne que rediger_iles.py (dossier → rédaction avec recherche web → contrôles par code → vérification des faits par un
second agent → une correction), mais toutes les rubriques de la page Martinique : description plus fournie, « Arriver par la mer »
port par port (VHF, places, carburant, réglementation), saisons, fêtes, et pour un pays langues, monnaie, infos pratiques et
chiffres clés. Rédaction par Opus, vérification par Sonnet (CLAUDE.md §3.11 : texte publié). Le dossier ajoute les faits de ports
déjà connus (data/review/attributs-ports*.csv). Un texte du fondateur ou d'une autre session n'est jamais remplacé ; un texte de
l'agent (D059) l'est. Cache : data/raw/ia/zone-riche-<zone>.json (empreinte du dossier → réponse).
"""
import csv
import json
import sys
import tempfile
import time
from datetime import date

import rediger_iles as ri
from rediger_iles import RACINE, donnees, fiche_auto, page_zone, tu

REDACTEUR, VERIF = "opus", "sonnet"
TOURS = 40
FAITS_MAX = 40  # ports décrits dans le dossier
LONGUEURS = {"nom_article": 80, "description": 1100, "arriver": 750, "histoire": 220, "evenements": 260, "saisons": 300,
             "pratique": 120, "chiffres": 120, "langues": 120, "monnaie": 45}  # mini-fiche de recherche : 45 max
MODELE = json.loads((page_zone.CONTENU / "martinique.json").read_text(encoding="utf-8"))
MODELE.pop("_note", None)

SYSTEME = """Tu es rédacteur de Portolea, guide nautique collaboratif DU_BASSIN, pour des équipages de voiliers de croisière.
On te donne le dossier d'une zone (pays, île, archipel ou région) : son pays, la zone qui la contient, ses ports et mouillages
connus, ce que nos fiches en savent déjà (faits_ports, à confirmer avant de les écrire) et ce que les guides en disent.
Cherche d'abord sur le web (15 recherches et 15 pages au plus, dans la langue du pays, en anglais ou en français : sites officiels,
capitaineries et réseaux de marinas, douanes, police des frontières, parcs et réserves marines, météo nationale, offices du
tourisme, Wikipédia en suivant ses références), puis rédige en français, dans tes mots, la page de la zone.

La page de la Martinique, écrite à la main par le fondateur, est l'exemple à égaler en densité d'information utile et en ton
(jamais à copier) :
MODELE_MARTINIQUE

Champs :
- nom_article : le nom tel qu'il suit « Découvrir » (« la Croatie », « la Corse », « les Cyclades »).
- description : 3 paragraphes de 80 à 160 mots. 1) La zone elle-même : où elle est, à quoi elle ressemble, son caractère,
  ce qui la distingue de ses voisines. 2) La croisière : les grands bassins de navigation et ce qu'on y trouve, dit en phrases
  qui comparent et expliquent (où c'est abrité, où c'est sauvage, où c'est animé), jamais une liste de noms. 3) Le vent, la mer
  et les pièges propres à la zone, et la meilleure façon d'en profiter.
- arriver : 3 à 5 paires [titre court, texte de 700 caractères au plus], aussi précises que celles de la Martinique : les
  formalités d'entrée (ports d'entrée, qui contrôle, taxes ou vignettes et où les payer), puis les principaux ports ou bassins
  (canal VHF, nombre de places, tirant d'eau, carburant, chantier, réservation), puis les mouillages réglementés (réserves, zones
  interdites, bouées payantes, mouillage de nuit), et les approches difficiles. Un chiffre n'y entre que s'il est confirmé par
  le site du port ou d'un organisme officiel.
- histoire : 3 à 6 paires [date ou période, un fait en une phrase], du peuplement à aujourd'hui, de préférence liés à la mer.
- evenements : 0 à 4 fêtes ou régates annuelles sûres, {mois: [numéros 1 à 12], nom, texte d'une phrase}.
- saisons : 2 à 4 périodes de l'année, {mois, nom, texte d'une ou deux phrases, risque: true pour une saison dangereuse
  (tempêtes, vent violent fréquent), sinon omis} : vents dominants, coups de vent, affluence, saison idéale.
CHAMPS_PAYS- sources : les adresses des pages lues.
Règles :
- Des faits, en phrases courtes et claires, ton sobre et concret, comme quelqu'un qui y a navigué. Pas de formules de dépliant
  (« joyau », « paradis », « véritable », « incontournable », « justifie à elle seule », « ne manquera pas de »), pas de phrase
  creuse ni d'énumération de trois adjectifs.
- Jamais une phrase copiée ou paraphrasée de près d'un site ou du dossier (pas plus de quatre mots courants à la suite),
  jamais « selon les guides », jamais le nom d'un guide nautique, d'un site ou d'une application, ni d'un particulier.
- N'invente rien : un champ dont tu ne sais rien reste vide (liste vide). Un fait dont tu n'es pas sûr est omis, pas assorti
  d'une réserve. Les faits_ports viennent d'un fichier non vérifié : ne les écris que confirmés.
- Parle du lieu, jamais de ta recherche ni du site : pas de « dossier », « Portolea », « escale publiée », « source(s) ».
- Un statut légal (parc, réserve, interdiction) ne s'écrit que confirmé par un texte officiel ou l'organisme gestionnaire.
- Sécurité d'abord : zones interdites, permis, ports d'entrée, risques récents, numéro et canal des secours en mer.
- Noms exacts des lieux ; noms de navigation usuels plutôt qu'administratifs (« Kvarner », pas « comitat de Primorje-Gorski
  Kotar »).
- Aucune coordonnée GPS, aucune adresse web dans les textes, aucune date de mise à jour.
Réponds uniquement par le JSON demandé.""".replace("DU_BASSIN", donnees.DU_BASSIN).replace(
    "MODELE_MARTINIQUE", json.dumps(MODELE, ensure_ascii=False))

CHAMPS_PAYS = """- langues : les langues parlées, en une ligne (« Croate ; anglais et allemand dans les marinas »).
- monnaie : la monnaie et son code (« Euro (EUR) »).
- pratique : 2 à 4 paires [titre, texte court] : conduite, électricité, indicatif téléphonique, numéro d'urgence.
- chiffres : 3 à 5 paires [titre, chiffre ou fait court] qui comptent pour un équipage (longueur de côte, nombre d'îles,
  grand port, urgence en mer avec son canal VHF).
"""

PAIRES = {"type": "array", "items": {"type": "array", "items": {"type": "string"}}}
PERIODE = {"type": "object", "additionalProperties": False, "required": ["mois", "nom", "texte"],
           "properties": {"mois": {"type": "array", "items": {"type": "integer"}}, "nom": {"type": "string"},
                          "texte": {"type": "string"}, "risque": {"type": "boolean"}}}


def schema(pays):
    p = {"nom_article": {"type": "string"}, "description": {"type": "array", "items": {"type": "string"}}, "arriver": PAIRES,
         "histoire": PAIRES, "evenements": {"type": "array", "items": PERIODE},
         "saisons": {"type": "array", "items": PERIODE}, "sources": {"type": "array", "items": {"type": "string"}},
         "remarque": {"type": "string"}}
    req = ["nom_article", "description", "arriver", "histoire", "evenements", "saisons"]
    if pays:
        p |= {"langues": {"type": "string"}, "monnaie": {"type": "string"}, "pratique": PAIRES, "chiffres": PAIRES}
        req += ["langues", "monnaie", "pratique", "chiffres"]
    return {"type": "object", "additionalProperties": False, "required": req, "properties": p}


def systeme(pays):
    return SYSTEME.replace("CHAMPS_PAYS", CHAMPS_PAYS if pays else "")


# ---- Dossier ----

def faits_ports():
    """{lieu : {champ : valeur}} : ce que nos fiches de ports savent (relu, puis IA), pour guider la recherche."""
    o = {}
    for f in ("attributs-ports-ia.csv",):
        chemin = RACINE / "data/review" / f
        if chemin.exists():
            for r in csv.DictReader(chemin.open(encoding="utf-8-sig")):
                if r.get("valeur"):
                    o.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"]
    chemin = RACINE / "data/review/attributs-ports.csv"
    if chemin.exists():
        for r in csv.DictReader(chemin.open(encoding="utf-8-sig")):
            for k, v in r.items():
                if v and k not in ("lieu", "nom", "zone") and not k.endswith("_auto"):
                    o.setdefault(r["lieu"], {})[k] = v
    return o


def dossier(d, z, escales, passages, faits):
    doss = ri.dossier(d, z, escales, passages)
    doss["faits_ports"] = {fiche_auto.nom_affiche(d, l): faits[l["ext_key"]] for l in escales
                           if l["ext_key"] in faits and l["type"] == "port_marina"}
    doss["faits_ports"] = dict(list(doss["faits_ports"].items())[:FAITS_MAX])
    return doss


# ---- Contrôles ----

def textes(c):
    o = [("nom_article", c.get("nom_article", ""))] + [("description", x) for x in c.get("description", [])]
    for k in ("arriver", "histoire", "pratique", "chiffres"):
        o += [(k, t) for x in c.get(k, []) for t in x]
    for k in ("evenements", "saisons"):
        o += [(k, x.get(n, "")) for x in c.get(k, []) for n in ("nom", "texte")]
    o += [(k, c[k]) for k in ("langues", "monnaie") if c.get(k)]
    return o


def defauts(c, sources, pays):
    o = page_zone.valider({k: v for k, v in c.items() if k in page_zone.CLES}, pays)
    bornes = {"description": (3, 3), "arriver": (3, 5), "histoire": (2, 6), "evenements": (0, 4), "saisons": (1, 4)}
    if pays:
        bornes |= {"pratique": (2, 4), "chiffres": (3, 5)}
    for k, (a, b) in bornes.items():
        if not a <= len(c.get(k, [])) <= b:
            o.append(f"{k} : {a} à {b} éléments")
    for rubrique, texte in textes(c):
        if len(texte) > LONGUEURS[rubrique]:
            o.append(f"{rubrique} : {len(texte)} caractères (max {LONGUEURS[rubrique]})")
        for motif, quoi in ((ri.COORDONNEE, "coordonnée"), (ri.WEB, "adresse web"), (ri.INTERNE, "mot interne « dossier »")):
            if motif.search(texte):
                o.append(f"{rubrique} : {quoi}")
        if (m := ri.META.search(texte)):
            o.append(f"{rubrique} : parle de ses sources ou du site (« {m.group(0).strip()} »)")
        if rubrique != "nom_article" and any(tu.plus_longue_suite(s, texte) > tu.SUITE_MAX or tu.cinq_communs(s, texte) > tu.CINQ_MAX
                                             for s in sources):
            o.append(f"{rubrique} : trop proche du guide (« {texte[:60]}… »)")
    return o


def contenu(c, doss, pays):
    t = ri._typo
    o = {"_note": f"Rédigé par l'agent (D059, page complète, {date.today().isoformat()}, {REDACTEUR}, vérifié par {VERIF}) d'après "
                  "les fiches des escales et le web" + (f" : {', '.join(s[:8])}" if (s := [u for u in c.get("sources", [])
                                                                                       if "navily" not in u.lower()]) else "")
                  + ". Publié sans relecture (D057).",
         "nom_article": t(ri.nom_article(c["nom_article"], doss["zone"]))}
    if pays:
        o |= {"langues": t(c["langues"]), "monnaie": t(c["monnaie"]), "pratique": [[t(a), t(b)] for a, b in c["pratique"]]}
    o |= {"arriver": [[t(a), t(b)] for a, b in c["arriver"]], "description": [t(x) for x in c["description"]],
          "histoire": [[t(a), t(b)] for a, b in c["histoire"]]}
    if pays:
        o["chiffres"] = [[t(a), t(b)] for a, b in c["chiffres"]]
    if c.get("evenements"):
        o["evenements"] = [{"mois": sorted(set(x["mois"])), "nom": t(x["nom"]), "texte": t(x["texte"])} for x in c["evenements"]]
        o["evenements_note"] = "Dates fixées chaque année par les organisateurs : vérifiez-les avant de prévoir votre escale."
    o["saisons"] = [{"mois": x["mois"], "nom": t(x["nom"]), "texte": t(x["texte"]), **({"risque": True} if x.get("risque") else {})}
                    for x in c["saisons"]]
    return o


# ---- Appel ----

def appeler(cli, texte, modele, cwd, syst, sch):
    ri.TOURS = TOURS  # plus de recherches qu'une île
    return ri.appeler(cli, texte, modele, cwd, syst, sch)


def remplacable(f):
    return not f.exists() or ri.ecrit_par_l_agent(f)


def cibles(d, nom):
    """Zones des nouveaux bassins (hors Antilles) sans texte ou au texte de l'agent."""
    return [(z, ici) for z, ici in ri.zones(d, nom, tous=True)
            if remplacable(ri.fichier(d, z)) and any(l.get("bassin", "antilles") != "antilles" for l in ici)]


def run(nom=None, limite=None, essai=False, appel=None, part=None, sauf=()):
    d = donnees.charger()
    passages, faits = fiche_auto.passages(), faits_ports()
    cli = ri.trouver_cli() if appel is None else "test"
    cwd = tempfile.mkdtemp(prefix="portolea-zones-")
    ecrites, refusees, interroges = [], [], 0
    liste = [x for x in cibles(d, nom) if x[0]["pays"] not in sauf]
    if part:
        k, n = map(int, part.split("/"))
        liste = liste[k - 1::n]
    for i, (z, escales) in enumerate(liste, 1):
        pays = z["niveau"] == "pays"
        doss = dossier(d, z, escales, passages, faits)
        texte = "Dossier de la zone :\n" + json.dumps(doss, ensure_ascii=False)
        if essai:
            print(texte)
            return []
        syst, sch = systeme(pays), schema(pays)

        def ecrire_(x):
            return appeler(cli, x, REDACTEUR, cwd, syst, sch) if appel is None else appel(x)

        def verifier_(rep):
            x = ri.a_verifier(rep, doss)
            return appeler(cli, x, VERIF, cwd, ri.VERIFICATEUR, ri.SCHEMA_VERIF) if appel is None else appel(x)

        slug = ri.fichier(d, z).stem
        cache = ri.CACHE / f"zone-riche-{slug}.json"
        h = ri.empreinte([doss, SYSTEME], REDACTEUR)
        sources = ri.sources_guide(doss)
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
                reponse = ecrire_(texte)
                if (err := defauts(reponse, sources, pays)):
                    reponse = ecrire_(ri.a_corriger(texte, reponse, err))
                faux = []
                if not defauts(reponse, sources, pays):
                    faux = ri.erreurs_de_fait(verifier_(reponse))
                    if faux:
                        reponse = ecrire_(ri.a_corriger(texte, reponse, faux))
                        faux = ri.erreurs_de_fait(verifier_(reponse)) if not defauts(reponse, sources, pays) else []
                reponse["_faux"] = faux
            except Exception as e:  # noqa: BLE001 — zone suivante, erreur dite
                print(f"[{i}/{len(liste)}] {z['nom']} : échec ({str(e)[:200]})")
                continue
            ri.CACHE.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps({"empreinte": h, "date": date.today().isoformat(), "dossier": doss, "reponse": reponse,
                                         "verifie": not reponse["_faux"] and not defauts(reponse, sources, pays)},
                                        ensure_ascii=False, indent=1), encoding="utf-8")
            time.sleep(ri.PAUSE if appel is None else 0)
        if (err := defauts(reponse, sources, pays) + reponse.get("_faux", [])):
            refusees.append(z["nom"])
            print(f"[{i}/{len(liste)}] {z['nom']} : refusé ({' ; '.join(err)[:400]})")
            continue
        cible = ri.fichier(d, z)
        if not remplacable(cible):
            continue
        cible.write_text(json.dumps(contenu(reponse, doss, pays), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        ecrites.append(z["nom"])
        print(f"[{i}/{len(liste)}] {z['nom']} : écrit ({sum(len(t) for _, t in textes(reponse))} caractères)")
    print(f"\n{len(ecrites)} pages écrites ({interroges} zones interrogées)" + (f" ; refusées : {', '.join(refusees)}" if refusees else ""))
    return ecrites


if __name__ == "__main__":
    sys.stdout.reconfigure(line_buffering=True)
    a = sys.argv[1:]

    def option(n):
        return a[a.index(n) + 1] if n in a else None
    run(option("--zone"), int(option("--limite")) if option("--limite") else None, "--essai" in a,
        part=option("--part"), sauf=tuple((option("--sauf") or "").split(",")))
