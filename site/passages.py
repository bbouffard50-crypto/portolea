"""Tables des itinéraires (D040, docs/ITINERAIRE.md §5 et §7) : ponts à horaires, points de clearance, formalités par pays,
avitaillement par port, escales classiques, vent moyen. Fichiers de data/raw/passages/, tenus à la main (sources et date de vérification dans chaque ligne, usage
interne) sauf climatologie-vent.csv (etl/climatologie_vent.py). Le graphe de navigation est dans site/contenu/passages.json
(etl/portes_passage.py).
"""
import csv
import hashlib
import re
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent / "data/raw/passages"
JOURS = ("lun", "mar", "mer", "jeu", "ven", "sam", "dim")
# hors_service : panne ou travaux, réouverture attendue ; ferme : plus de passage ; incertain : état non attesté, ne pas compter dessus
ETATS = ("ouvert", "incertain", "hors_service", "ferme")
# officiel : lu sur un site d'autorité ; pratique : rapporté par un port, un guide ou des équipages ; non_verifie : source non lue
FIABILITES = ("officiel", "pratique", "non_verifie")
INTERNES = ("", "permis", "port")  # entre ports du même pays : rien, un permis pris à l'entrée, une formalité à chaque port
# « conseil » : le mot de Portolea sur le port (colonne note) ; « rien » : ce qu'on n'y trouve pas
AVITAILLEMENTS = ("conseil", "supermarche", "epicerie", "marche", "boulangerie", "eau", "carburant", "glace", "gaz", "laverie", "livraison",
                  "drive", "vendeurs_barque", "rien")  # livraison : courses apportées au bateau ; drive : commandées en ligne, retirées au magasin
_PLAGE = re.compile(r"^(\d\d):(\d\d)-(\d\d):(\d\d)$")
_HEURE = re.compile(r"^(\d\d):(\d\d)$")


def _lire(nom):
    with (DOSSIER / nom).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def heures(texte):
    """[minutes depuis minuit] depuis « 08:30,10:30,16:00 » : les ouvertures d'un pont."""
    sortie = []
    for h in filter(None, (x.strip() for x in texte.split(","))):
        m = _HEURE.match(h)
        if not m or int(m[1]) > 23 or int(m[2]) > 59:
            raise ValueError(f"heure illisible : {h!r}")
        sortie.append(int(m[1]) * 60 + int(m[2]))
    return sortie


def jours(texte):
    """Jours 0 (lundi) à 6 depuis « tlj », « lun-sam » ou « sam,dim »."""
    if texte == "tlj":
        return list(range(7))
    sortie = []
    for bloc in texte.split(","):
        debut, _, fin = bloc.partition("-")
        if debut not in JOURS or (fin and fin not in JOURS):
            raise ValueError(f"jours illisibles : {texte!r}")
        sortie += range(JOURS.index(debut), JOURS.index(fin or debut) + 1)
    return sortie


def horaires(texte):
    """{jour : [(début, fin) en minutes]} depuis « lun-ven 08:00-12:00,13:00-16:00; sam 08:00-12:00 ». Vide : inconnu."""
    sortie = {}
    for groupe in filter(None, (g.strip() for g in texte.split(";"))):
        quand, _, plages = groupe.partition(" ")
        creneaux = []
        for p in plages.split(","):
            m = _PLAGE.match(p.strip())
            if not m or not int(m[1]) * 60 + int(m[2]) < int(m[3]) * 60 + int(m[4]) <= 24 * 60:
                raise ValueError(f"horaires illisibles : {groupe!r}")
            creneaux.append((int(m[1]) * 60 + int(m[2]), int(m[3]) * 60 + int(m[4])))
        for j in jours(quand):
            sortie[j] = creneaux
    return sortie


def ponts():
    """Ponts mobiles : position, tirant d'air fermé, ouvertures par sens (entrée = de la mer vers le plan d'eau fermé), état."""
    sortie = []
    for r in _lire("ponts.csv"):
        if r["etat"] not in ETATS:
            raise ValueError(f"état inconnu : {r['cle']} {r['etat']!r}")
        sortie.append(dict(r, lat=float(r["lat"]), lon=float(r["lon"]), tirant_air_ferme_m=float(r["tirant_air_ferme_m"] or 0) or None,
                           entree=heures(r["entree"]), sortie=heures(r["sortie"]), jours=jours(r["jours"]) if r["jours"] else []))
    return sortie


def acces_ponts():
    """{clé du lieu : [suite de ponts à franchir depuis la mer]}, les suites dans l'ordre de préférence."""
    return {r["lieu"]: [suite.split(">") for suite in r["ponts"].split("|")] for r in _lire("acces-ponts.csv")}


def _fiable(r, cle):
    if r["fiabilite"] not in FIABILITES:
        raise ValueError(f"fiabilité inconnue : {r[cle]} {r['fiabilite']!r}")


def clearance():
    """Points de clearance ; `lieu` est la clé de l'escale Nootic, vide si elle n'existe pas ; `horaires` vide : heures
    inconnues ; `fiabilite` porte sur les heures. `sens` : « sortie » pour un bureau où l'on ne fait que la sortie du pays.
    `aussi` : clés des escales de la même baie, d'où l'on entre aussi dans le pays (séparées par « | »)."""
    sortie = []
    for r in _lire("clearance.csv"):
        _fiable(r, "cle")
        if r["sens"] not in ("", "sortie", "marina"):  # marina : seulement pour les bateaux amarrés à la marina (Fort Louis)
            raise ValueError(f"sens inconnu : {r['cle']} {r['sens']!r}")
        sortie.append(dict(r, horaires=horaires(r["horaires"]), duree_h=float(r["duree_h"]), aussi=[c.strip() for c in r["aussi"].split("|") if c.strip()]))
    return sortie


def formalites():
    """{pays : ligne}. `territoire` : deux pays de même territoire s'enchaînent sans formalité. `sortie` : oui, non ou vide
    (inconnu, à traiter comme oui). `groupee_h` : entrée et sortie faites en une fois si le séjour ne dépasse pas ce nombre
    d'heures. `interne` : voir INTERNES. `preavis_h` : délai de la déclaration avant l'arrivée. `depart_sous_h` : heures
    laissées pour quitter le pays une fois la clearance de sortie faite (une dernière nuit au mouillage tient dans 24 h).
    `entree_directe` : oui quand il faut aller droit à un port d'entrée avant tout mouillage (partout, sauf là où la
    déclaration se fait en ligne ou par application : on mouille, puis on va au bureau)."""
    sortie = {}
    for r in _lire("formalites-pays.csv"):
        _fiable(r, "pays")
        if r["entree"] != "oui" or r["sortie"] not in ("oui", "non", "") or r["interne"] not in INTERNES or r["entree_directe"] not in ("oui", "non"):
            raise ValueError(f"formalités illisibles : {r['pays']}")
        sortie[r["pays"]] = dict(r, groupee_h=int(r["groupee_h"]) if r["groupee_h"] else None, preavis_h=int(r["preavis_h"]) if r["preavis_h"] else None,
                                 depart_sous_h=int(r["depart_sous_h"]) if r["depart_sous_h"] else None)
    return sortie


STATUTS_FORMULAIRE = ("obligatoire", "conseille", "hors_schengen")  # hors_schengen : seulement en venant d'un pays hors Schengen ou en y allant
# bateau_equipage : déclaration du bateau et de l'équipage avant l'arrivée ; personne : fiche d'entrée de chaque personne ; port : déclaration du port
TYPES_FORMULAIRE = ("bateau_equipage", "personne", "port")


def formulaires():
    """Formulaires de clearance en ligne (D099), une ligne par formulaire officiel. `lieu` vide : vaut pour tout le pays ;
    sinon clé d'un bureau de clearance.csv dont le port a son propre formulaire (Gustavia). `profil` : oui quand le service
    garde le bateau et l'équipage d'une fois sur l'autre. Pays sans ligne : aucun formulaire en ligne connu, tout se fait au bureau."""
    bureaux = {c["cle"] for c in _lire("clearance.csv")}
    sortie = _lire("formulaires-clearance.csv")
    for r in sortie:
        _fiable(r, "nom")
        if r["statut"] not in STATUTS_FORMULAIRE or r["type"] not in TYPES_FORMULAIRE or r["profil"] not in ("oui", "non", ""):
            raise ValueError(f"formulaire illisible : {r['pays']} {r['nom']}")
        if not r["url"].startswith("https://") or (r["lieu"] and r["lieu"] not in bureaux):
            raise ValueError(f"adresse ou bureau inconnu : {r['pays']} {r['nom']}")
    return sortie


def formulaires_du_lieu(pays, bureau="", table=None):
    """Les formulaires d'un spot : ceux de son pays, puis ceux du bureau de clearance où il fait ses formalités."""
    return [r for r in (formulaires() if table is None else table) if r["pays"] == pays and r["lieu"] in ("", bureau)]


def avitaillement():
    """Avitaillement par port : une ligne par service. `lieu` : l'escale où l'on débarque (ses voisines en profitent, voir
    site/itineraire_donnees.py) ; `type` : voir AVITAILLEMENTS ; `fiabilite` porte sur le service lui-même ; `detail` et
    `source` restent internes. `note` : le conseil du port (type conseil), ou ce qu'il faut savoir d'un service livré ou d'un
    drive (public) ; `site` : l'adresse où commander, quand c'est le site du service lui-même."""
    sortie = _lire("avitaillement.csv")
    for r in sortie:
        _fiable(r, "cle")
        if r["type"] not in AVITAILLEMENTS:
            raise ValueError(f"avitaillement inconnu : {r['cle']} {r['type']!r}")
        if r["site"] and not r["site"].startswith("https://"):
            raise ValueError(f"adresse illisible : {r['cle']} {r['site']!r}")
    return sortie


def classiques():
    """{clé d'escale : part des programmes publics du secteur qui y passent la nuit, de 0 à 1} : les escales classiques."""
    return {r["lieu"]: int(r["programmes"]) / int(r["sur"]) for r in _lire("escales-classiques.csv")}


def code_reference(identifiant):
    """Le nom d'un programme de référence hors de sa table : un code neutre. L'identifiant de la table porte le nom de
    l'opérateur et les données du moteur sont publiques ; les programmes ne sont jamais nommés sur le site (ITINERAIRE.md §12)."""
    return "r" + hashlib.sha1(identifiant.encode("utf-8")).hexdigest()[:7]


def croisieres_reference():
    """[{id, de, re, n, sk, e}] : les programmes publics de croisière du secteur (D147, `croisieres-reference.csv`), une entrée
    d'`e` par nuit dans l'ordre : clé d'escale, "MER" (nuit en mer) ou None (mouillage que la page ne nomme pas). `sk` : skipper
    professionnel à bord (croisière à la cabine ou avec skipper). `id` : le code neutre de la ligne (`code_reference`). Les lignes
    `ecarte-*` (sites écartés) et sans escale sont ignorées."""
    chemin = DOSSIER / "croisieres-reference.csv"
    if not chemin.exists():
        return []
    sortie = []
    for r in _lire("croisieres-reference.csv"):
        escales = [x.strip() for x in r["escales"].split(";") if x.strip()]
        if not escales or not r["nuits"].strip():
            continue
        sortie.append({"id": code_reference(r["id"]), "de": r["depart"], "re": r["retour"] or r["depart"], "n": int(r["nuits"]),
                       "sk": int(r["skipper"].strip() == "pro"), "e": [None if x == "?" else x for x in escales]})
    return sortie


def classiques_deux_nuits():
    """{clé d'escale : part des mêmes programmes qui y passent deux nuits ou plus} (Bequia 7 sur 20, Tobago Cays 4)."""
    return {r["lieu"]: int(r["deux_nuits"]) / int(r["sur"]) for r in _lire("escales-classiques.csv") if int(r["deux_nuits"])}


def territoire(pays, table=None):
    ligne = (table if table is not None else formalites()).get(pays)
    return ligne["territoire"] if ligne else pays


def vent():
    """{(lat, lon du centre de la case de 2°, mois) : (direction d'où vient le vent, force en nœuds)}."""
    return {(float(r["lat"]), float(r["lon"]), int(r["mois"])): (int(r["direction"]), float(r["force_nd"])) for r in _lire("climatologie-vent.csv")}
