"""Classement des mouillages par Portolea score (D045, docs/CLASSEMENT.md) : zone de référence, rang, badge « Top mouillage ».
Code pur. Classés : les mouillages notés, non interdits, à confiance moyenne ou élevée ; une note estimée reste hors classement,
comme un lieu que les avis officiels aux voyageurs déconseillent (niveau retenu 3 ou 4, D064). D137 : une halte de jour ou un
mouillage dont l'amarrage n'est pas confirmé ne se classe pas et n'entre pas au palmarès : on ne classe que des mouillages de nuit avérés."""
import sys
from collections import Counter, defaultdict
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import avis_officiels  # noqa: E402
import donnees  # noqa: E402

MIN_ZONE = 10  # mouillages classés pour qu'une île, un archipel ou un pays serve de zone de référence ; sinon le bassin
NIVEAUX = ("ile", "archipel", "pays")  # jamais une sous-zone (région)
TOP = 3  # rangs qui portent le badge
TOP_LARGE, MIN_LARGE = 10, 30  # top 10 quand la zone de référence compte au moins 30 classés
VIDE = {"notes": {}, "rangs": {}, "par_zone": {}, "palmares": [], "ports": {"notes": {}, "rangs": {}, "par_zone": {}}}


def usage_avere(score):
    """D137 : ni halte de jour déclarée, ni amarrage seulement supposé (« bouee? »)."""
    return not score.get("halte_jour") and not score.get("amarrage_incertain")


def eligible(score):
    return (bool(score) and score["note"] is not None and not score["interdit"] and score["confiance"] in ("elevee", "moyenne")
            and not avis_officiels.hors_classement(score) and usage_avere(score))


def _ancetres(d, cle):
    """Clés de zone, de la plus proche au pays."""
    res = []
    while cle:
        res.append(cle)
        cle = d["par_cle"][cle]["parent"]
    return res


def calculer(d, scores, genre="mouillage"):
    """`scores` : {clé du lieu: evaluation.evaluer(...)} des mouillages publiés (ou des ports, `genre` = port, D052 : classement à part).
    -> {"notes": {clé: note}, "rangs": {clé: {rang, n, ex_aequo, top, zone, zone_nom, url, quoi, bouee}} (le rang affiché : dans l'île, sinon dans
    le bassin), "par_zone": {clé de zone de référence: [clés classées], None: tous les classés du bassin, du meilleur au moins bon},
    "bassin": {clé: rang dans le bassin}, "fiches": {clé: {note, libelle, confiance, forts}} (points forts : groupes notés 8 et plus)}."""
    mots = donnees.libelles(d.get("bassin") or donnees.B)  # le bassin des données reçues (D109 : un classement par bassin)
    ici = (mots["nom"], mots["url"])
    notes = {k: s["note"] for k, s in scores.items() if s and s["note"] is not None}
    classes = {k: s for k, s in scores.items() if eligible(s)}
    par_cle = {x["ext_key"]: x for x in d["lieux"]}
    compte = Counter(z for k in classes for z in _ancetres(d, par_cle[k]["zone_key"]))
    membres = defaultdict(list)
    for k in classes:
        ref = next((z for z in _ancetres(d, par_cle[k]["zone_key"]) if d["par_cle"][z]["niveau"] in NIVEAUX and compte[z] >= MIN_ZONE), None)
        membres[ref].append(k)
    # Une zone qui ne garde pas MIN_ZONE membres (ses mouillages partis vers une sous-zone de référence) rend les siens au bassin.
    for z in [z for z, cles in membres.items() if z and len(cles) < MIN_ZONE]:
        membres[None].extend(membres.pop(z))
    membres[None] = list(classes)  # le bassin classe tous les mouillages : l'accueil y lit le top du bassin
    rangs, par_zone, bassin = {}, {}, {}
    for z, cles in sorted(membres.items(), key=lambda zc: zc[0] is None):
        valeur = {k: (classes[k]["note"], classes[k]["part_connue"]) for k in cles}
        ordre = sorted(cles, key=lambda k: (-valeur[k][0], -valeur[k][1], par_cle[k]["nom"]))
        par_zone[z] = ordre
        n = len(ordre)
        seuil = TOP_LARGE if n >= MIN_LARGE else TOP
        zone = d["par_cle"][z] if z else None
        # Les genres classés ensemble dans la zone : un champ de bouées reste au classement des mouillages, nommé à part (30/12/2026)
        quoi = "ports" if genre == "port" else " et ".join(donnees.COMPTES[g][1] for g in ("mouillage", donnees.BOUEES)
                                                           if any(donnees.genre_compte(par_cle[a]) == g for a in ordre))
        for k in ordre:
            rang = 1 + sum(1 for a in ordre if valeur[a] > valeur[k])
            if z is None:
                bassin[k] = rang
            if k in rangs:
                continue  # déjà classé dans son île : un seul rang affiché
            rangs[k] = {"rang": rang, "n": n, "ex_aequo": sum(1 for a in ordre if valeur[a] == valeur[k]) > 1, "top": rang <= seuil,
                        "zone": z, "zone_nom": donnees.nom_zone(zone) if zone else ici[0], "genre": genre,
                        "quoi": quoi, "bouee": donnees.genre_compte(par_cle[k]) == donnees.BOUEES,
                        # D058 : les meilleurs spots de la zone ; les ports n'ont pas encore de palmarès de zone : le hub des ports
                        "url": (d["chemins"][z] + "#palmares" if zone else ici[1] + "mouillages/") if genre == "mouillage" else ici[1] + "ports/"}
    fiches = {k: {"note": s["note"], "libelle": s["libelle"], "confiance": s["confiance"],
                  "forts": [g["libelle"] for g in s["groupes"] if g["note"] is not None and g["note"] >= 8]} for k, s in classes.items()}
    # Le palmarès (« Les meilleurs spots ») : toutes les notes admissibles, classées ou estimées, du mieux noté au moins bon.
    admissibles = [k for k, s in scores.items() if s and s["note"] is not None and not s["interdit"] and not avis_officiels.hors_classement(s)
                   and usage_avere(s)]
    ordre_palmares = list(par_zone.get(None, [])) + sorted((k for k in admissibles if k not in rangs), key=lambda k: (-notes[k], par_cle[k]["nom"]))
    return {"notes": notes, "rangs": rangs, "par_zone": par_zone, "bassin": bassin, "fiches": fiches, "palmares": ordre_palmares}


def fusionner(classements):
    """Les classements de plusieurs bassins (D109) en un, pour les fiches et l'itinéraire : notes, rangs et points forts (clés
    distinctes d'un bassin à l'autre). Le classement du bassin entier (`par_zone[None]`, `bassin`, `palmares`) reste propre à
    chaque bassin : les pages qui le montrent reçoivent celui de leur bassin."""
    if len(classements) == 1:
        return classements[0]
    res = {"notes": {}, "rangs": {}, "par_zone": {}, "bassin": {}, "fiches": {}, "palmares": [],
           "ports": {"notes": {}, "rangs": {}, "par_zone": {}}}
    for c in classements:
        for cle in ("notes", "rangs", "fiches"):
            res[cle].update(c[cle])
        res["par_zone"].update((z, v) for z, v in c["par_zone"].items() if z is not None)
        for cle in ("notes", "rangs"):
            res["ports"][cle].update(c["ports"][cle])
        res["ports"]["par_zone"].update((z, v) for z, v in c["ports"]["par_zone"].items() if z is not None)
    return res


def classes(lieux, c):
    """Les clés des mouillages classés parmi `lieux`, du mieux noté au moins bon (l'ordre du bassin, qui les classe tous)."""
    cles = {x["ext_key"] for x in lieux} & set(c["rangs"])
    return [k for k in c["par_zone"].get(None, []) if k in cles]


def palmares(lieux, c):
    """Les escales notées parmi `lieux` : d'abord les classées (ordre du bassin, leurs rangs), puis les estimées du mieux noté au moins bon."""
    cles = {x["ext_key"] for x in lieux}
    return [k for k in c["palmares"] if k in cles]


def libelle(r):
    """« N° 2 ex æquo sur 33 mouillages classés · Martinique » (ou « ports classés », « mouillages et champs de bouées classés »)."""
    return f"N° {r['rang']}{' ex æquo' if r['ex_aequo'] else ''} sur {r['n']} {r['quoi']} classés · {r['zone_nom']}"


def top(r):
    """Le nom du badge d'un top : « Top mouillage », « Top port » (D052), « Top champ de bouées » (classé avec les mouillages)."""
    return "Top " + ("port" if r.get("genre") == "port" else "champ de bouées" if r.get("bouee") else "mouillage")
