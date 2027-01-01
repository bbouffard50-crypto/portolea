"""Données du générateur d'itinéraire (D040, docs/ITINERAIRE.md) : deux JSON, lus par site/assets/itineraire.js et sa page.

assets/itineraire.json, le moteur : les escales qui ont une page sur le site, et elles seules (fondateur, 25/11/2026 : un
programme ne propose pas une étape que le site ne montre pas ; un repère ou un chantier sans fiche n'en est pas une), avec
leur nœud du graphe de navigation, leur note, leurs notes par usage, les attributs des filtres, la part des programmes qui y
font étape (escale classique) et le niveau d'avitaillement ; graphe (site/contenu/passages.json) ; ponts, clearance,
formalités et vent (site/passages.py).
assets/itineraire-fiches.json, le contenu des étapes, chargé à côté : nom court, photos et leur crédit, vidéos, accroche, « à
terre », activités, à voir, services, critères de nature, rang ; avitaillement détaillé des ports ; monnaie et langues des îles.
Tout est déjà public sur les fiches : aucune source, aucune provenance ici (CLAUDE.md §5), hors crédits photo exigés par les
licences. Une escale ajoutée au guide après le dernier calcul du graphe (etl/portes_passage.py) est rattachée au nœud le plus
proche, en attendant.
"""
import heapq
import json
import math
import re
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent / "etl"))
import attributs_mouillage  # noqa: E402
import donnees as donnees_site  # noqa: E402
import evaluation  # noqa: E402
import evenements  # noqa: E402
import fiche_auto  # noqa: E402
import i18n  # noqa: E402
import passages  # noqa: E402
import referentiel  # noqa: E402
import reperes  # noqa: E402
from meteo import FUSEAUX  # noqa: E402

GRAPHE = ICI / "contenu/passages.json"  # Antilles ; les autres bassins : contenu/passages-<bassin>.json (D116)
COUVERTURES = ICI / "contenu/itineraire-couvertures.json"  # photos qui montrent l'escale, choisies à l'œil, dans l'ordre voulu
TYPES = {"mouillage": "m", "port_marina": "p", "reparation": "r", "poi": "m"}  # un repère retenu est un mouillage pour le moteur
GUIDES = "guides-gp-vc-gd/"  # guides détaillés : un passage par lieu, donc des faits qui valent pour ce lieu précis
RATTACHE_MAX = 3.0  # milles : au-delà, une escale absente du graphe n'est pas rattachée
BUREAU_MAX = 1.5  # milles : un bureau de clearance ou les commerces d'un port servent aussi les escales voisines du même pays
# Entrer dans un pays qui veut qu'on aille droit au port d'entrée : devant le bureau seulement. Milles : collé au bureau ;
# sinon à vol d'oiseau et par la mer, les deux (la même baie, pas l'anse d'à côté ni l'autre versant de l'île).
MEME_BAIE = (0.35, 0.75, 1.3)
LONGUEUR_MIN = 6  # mètres : une « longueur maximale » plus courte est une erreur de lecture du guide, on l'ignore
# Fuseau d'une région quand ce n'est pas celui du pays (FUSEAUX de etl/meteo.py, un par pays) : heures du jour et des bureaux (D116).
FUSEAUX_ZONES = {"AU/region:Australie-Occidentale": "Australia/Perth", "AU/region:Territoire du Nord": "Australia/Darwin",
                 "AU/region:Nouvelle-Galles du Sud": "Australia/Sydney", "AU/region:Tasmanie": "Australia/Hobart",
                 "ID/region:Papouasie du Sud-Ouest": "Asia/Jayapura", "US/region:Hawaï": "Pacific/Honolulu",
                 "ES/region:Îles Canaries": "Atlantic/Canary", "PT/region:Açores": "Atlantic/Azores", "PT/region:Madère": "Atlantic/Madeira"}
# Saisons cycloniques hors des Antilles (D116), mois de début et de fin : Atlantique nord (comme aux Antilles, juin à novembre)
# au Cap-Vert, où naissent les ouragans, et aux Açores, qu'ils atteignent en fin de saison (Canaries et Madère : tempêtes rares,
# pas d'alerte) ; sud-ouest de l'océan Indien et Pacifique sud, de novembre à avril ; nord de
# l'océan Indien, deux saisons (avril-juin, octobre-décembre) ; Pacifique central (Hawaï), juin à novembre. Méditerranée, Manche,
# côtes atlantiques de l'Europe et du Maroc, Australie du sud : aucune. Les Antilles gardent juin à novembre (moteur).
CYCLONES = {"CV": [[6, 11]], "PT/region:Açores": [[6, 11]],
            "MU": [[11, 4]], "RE": [[11, 4]], "YT": [[11, 4]], "SC": [[11, 4]], "LK": [[4, 6], [10, 12]], "MV": [[4, 6], [10, 12]],
            "ID/region:Bali": [[11, 4]], "ID/region:Petites îles de la Sonde occidentales": [[11, 4]],
            "ID/region:Petites îles de la Sonde orientales": [[11, 4]], "AU/region:Queensland": [[11, 4]], "AU/region:Territoire du Nord": [[11, 4]],
            "NC": [[11, 4]], "VU": [[11, 4]], "FJ": [[11, 4]], "TO": [[11, 4]], "WS": [[11, 4]], "AS": [[11, 4]], "NU": [[11, 4]], "CK": [[11, 4]],
            "SB": [[11, 4]], "PG": [[11, 4]], "US/region:Hawaï": [[6, 11]]}
# Pays sans ligne dans formalites-pays.csv (D116) : valeurs prudentes, « à confirmer » ; leurs ports passent pour ports d'entrée
# (toutes leurs escales s'ils n'ont pas de port sur le site), bureau supposé ouvert 9 h-12 h en semaine, DUREE_INCONNUE heures.
DUREE_INCONNUE = 2
NOTE_INCONNUE = "Formalités de ce pays à confirmer auprès de ses autorités avant le départ : ports d'entrée, heures et démarches supposés."
# Zones qu'une destination souhaitée entraîne avec elle : pour un équipage, les Tobago Cays font partie des Grenadines.
LIEES = {"VC/archipel:Grenadines": ["VC/archipel:Tobago Cays"],
         # Qui clique « Grenadines », même celles de la Grenade, veut les Grenadines (fondateur, 03/12/2026, D090).
         "GD/archipel:Grenadines": ["VC/archipel:Grenadines", "VC/archipel:Tobago Cays"]}
# Destination qui en vaut une autre : « Saint-Vincent-et-les-Grenadines » choisi, c'est aux Grenadines qu'on veut aller, pas à
# Saint-Vincent (fondateur, 03/12/2026, D090). La liste des destinations ne la propose pas à part.
VAUT = {"VC": "VC/archipel:Grenadines"}
# D116 suite : l'article des zones sans texte de zone (nom_article), surtout celles des autres bassins : « Autour de la Corse »,
# pas « Autour de Corse ». Les noms sans article (Majorque, Capri, Madère) n'y sont pas.
ARTICLES = {
    "la ": ["France", "Corse", "Bretagne", "Provence-Alpes-Côte d’Azur", "Catalogne", "Communauté valencienne", "Galice", "Région de Murcie",
            "Grande Canarie", "Cornouailles", "Papouasie du Sud-Ouest", "Campanie", "Toscane", "Nouvelle-Calédonie", "Grande Terre",
            "Papouasie-Nouvelle-Guinée", "Région Centre", "Région Nord", "Turquie", "Nouvelle-Galles du Sud", "Tasmanie", "Grande-Terre",
            "Petite-Terre", "Floride"],
    "le ": ["Cap-Vert", "Royaume-Uni", "Devon", "Hampshire", "Parc national de Komodo", "Comté de Cork", "Comté de Dublin", "Comté de Kerry",
            "Latium", "Sri Lanka", "Maroc", "Portugal", "Vanuatu", "Queensland", "Territoire du Nord"],
    "les ": ["Samoa américaines", "Îles Cook", "Îles de Barlavento", "Îles de Sotavento", "Îles Cíes", "Îles Baléares", "Îles Canaries", "Fidji",
             "Îles Mamanuca", "Îles de Lérins", "Îles d’Hyères", "Petites îles de la Sonde occidentales", "Petites îles de la Sonde orientales",
             "Îles Pontines", "Maldives", "Açores", "Îles Salomon", "Seychelles", "Tonga", "Samoa", "États-Unis"],
    "l’": ["Australie", "Australie-Occidentale", "Espagne", "Andalousie", "Archipel des Glénan", "Île de Bréhat", "Île de Groix", "Île de Wight",
           "Indonésie", "Irlande", "Italie", "Archipel toscan", "Île d'Elbe", "Oriental", "Atoll Haa Alifu", "Atoll d'Addu", "Atoll de Malé Nord",
           "Île des Pins", "Archipel des Louisiades", "Alentejo", "Algarve"],
}
ARTICLES = {nom: article + nom for article, noms in ARTICLES.items() for nom in noms}
CRITERES = ("approche", "roulis", "tenue", "abri_vent", "avitaillement", "paysage", "eau", "plage", "debarquement")  # notes sur 10 lues par les filtres et les règles ; eau, plage, débarquement : les styles (D071)
NATURE = ("paysage", "plage", "fonds_marins", "eau")  # critères montrés sur une étape, par leur valeur en clair
PHOTOS, VIDEOS, A_VOIR, TEXTE, A_TERRE = 3, 2, 4, 240, 320  # au plus par escale : médias, faits, caractères des textes
EV_RAYON = 3  # milles entre une escale et le site d'un événement pour qu'il compte cette nuit-là (comme la page, D074)
CADRE = (1.2, 2.1)  # largeur sur hauteur d'une photo montrée en grand : ni portrait ni panorama, que le cadrage couperait
FIABLE = {"officiel": 0, "pratique": 1, "non_verifie": 2}  # 2 : affiché « à confirmer », et ne compte pas pour le moteur
_NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")
_GENERIQUE = re.compile(r"^(?:Un|Une) (?:mouillage|marina|port|champ de bouées) d")  # résumé par défaut d'une fiche sans texte
_DISTANCE = re.compile(r"\(\D*\d+(?:,\d+)? k?m\)$")  # fait du web qui ne dit qu'une distance : « Bequia (île, 0,7 km) »
_LIEN = re.compile(r"\s*\(?https?://\S+\)?")
# Formule d'une fiche qui renvoie à une source sans la nommer : le texte ne se recopie pas dans un programme (D036).
_RENVOI = re.compile(r"\bmes sources\b|\bsources (?:consultées|lues)\b|\brapports? non datés?\b|\bun guide (?:mentionne|signale|rapporte)\b|"
                     r"\brelevée? (?:à|le|du)\b|\bnotée?s? (?:au|le) \d|\(GTA\b", re.I)  # … ou une date de relevé (CLAUDE.md §8)
_PRESTATAIRE = re.compile(r"accident|\btours\b|catamaran|charters?\b", re.I)  # « à voir » : ni fait divers ni loueur
# Titre d'une photo de sujet rapproché ou d'intérieur : elle illustre la fiche, pas l'escale vue du bateau.
_HORS_SUJET = re.compile(r"goat|heron|egret|iguana|kuhreiher|\bbird|fish|crab|shrimp|oyster|shell|coral|polyp|flower|\bband\b|graveyard|cemetery|"
                         r"seating|inside|airbus|airport|school|library|prison|syndicat|megablock|eruption|container ship|building|mus[eé]e|museum|"
                         r"memorial|monument|rhumerie|palais|maison|[eé]glise|\(olivier|cessna|boeing|havilland|citizen|\bduck|baguette|satellite|ISS0|"
                         r"\b[A-Z][a-z]+us [a-z]+(?:ii|us|is|um|a)\b", re.I)


def _nombre(texte):
    """Premier nombre d'un attribut (« 4–10 », « 2,5 m ») ou None."""
    m = _NOMBRE.search(str(texte or ""))
    return float(m[0].replace(",", ".")) if m else None


def graphe_monde():
    """Les graphes de navigation de tous les bassins réunis (D116) : nœuds à la suite, arêtes et lieux renumérotés."""
    sortie = {"noeuds": [], "aretes": [], "lieux": {}}
    for chemin in [GRAPHE] + sorted(GRAPHE.parent.glob("passages-*.json")):
        g, n = json.loads(chemin.read_text(encoding="utf-8")), len(sortie["noeuds"])
        sortie["noeuds"] += g["noeuds"]
        sortie["aretes"] += [[a + n, b + n] + reste for a, b, *reste in g["aretes"]]
        sortie["lieux"].update({cle: [nd + n, ec] for cle, (nd, ec) in g["lieux"].items()})
    return sortie


def continu(lieu, b):
    """La longitude du lieu dans le cadre continu de son bassin : au-delà de 180° dans le Pacifique, comme son graphe (D116)."""
    lo, hi = b["emprise"]["lon"]
    return lieu["lon"] + 360 if hi > 180 and lieu["lon"] < lo else lieu["lon"]


def _milles(a, b):
    """Milles entre deux escales du moteur, à plat (elles sont voisines)."""
    return math.hypot((a["lo"] - b["lo"]) * math.cos(math.radians(b["la"])), a["la"] - b["la"]) * 60


def fiches_publiees(d, a_construire=None):
    """{clé du lieu : (nom de fiche, fiche)} des escales qui ont une page. `a_construire` : la liste (nom, fiche automatique
    ou None, …) de site/build.py ; sans elle, on la refait comme lui (fiches rédigées, puis une fiche par autre escale)."""
    import page_lieu
    if a_construire is None:
        dossier = ICI / "contenu/lieux"
        a_construire = [(p.stem, None) for p in sorted(dossier.glob("*.json"))]
        redigees = {json.loads((dossier / f"{nom}.json").read_text(encoding="utf-8"))["lieu"] for nom, _ in a_construire}
        photos, videos = fiche_auto.photos_validees(), fiche_auto.videos_validees()
        for lieu in fiche_auto.escales(d, redigees):
            proches = [(v, page_lieu.distance(lieu, v)) for v in page_lieu.voisins(d, lieu)]
            a_construire.append((fiche_auto.nom_fiche(d, lieu), fiche_auto.construire(
                d, lieu, proches, photos.get(lieu["ext_key"], []), videos.get(lieu["ext_key"], []))))
    sortie = {}
    for nom, fiche, *_ in a_construire:
        fiche = page_lieu.charger_fiche(nom, fiche)
        sortie[fiche["lieu"]] = (nom, fiche)
    return sortie


def escales_possibles(d, textes=None, fiches=None):
    """[(lieu, attributs de mouillage ou None)] : les lieux où un programme peut faire étape, coordonnées connues.
    Mouillages, ports et chantiers ; plus les repères des guides détaillés dont le texte décrit un amarrage (ancre, bouée,
    quai) et qui ne sont pas interdits : des mouillages que le site range encore parmi les repères (Tobago Cays, Young
    Island, îlets Pigeon…). La liste sert au graphe de navigation (etl/portes_passage.py) comme au moteur. Avec `fiches`
    (fiches_publiees), les attributs d'un mouillage sont ceux de sa page : même note ici et là."""
    textes = fiche_auto.passages() if textes is None else textes
    sortie = []
    for x in d["lieux"]:
        if x.get("lat") is None or x["type"] not in TYPES:
            continue
        a = None
        if x["type"] == "mouillage" and fiches and x["ext_key"] in fiches:
            import page_lieu
            a = page_lieu.attributs_du_lieu(x, fiches[x["ext_key"]][1])
        elif x["type"] == "mouillage" or (x["type"] == "poi" and x["ext_key"].startswith(GUIDES)):
            a = attributs_mouillage.attributs(x["ext_key"], textes.get(x["ext_key"]))
        if x["type"] == "poi" and not (a and a.get("amarrage") and a.get("statut") != "interdit"):
            continue
        sortie.append((x, a))
    return sortie


COURANTS = ICI.parent / "data" / "courants" / "zones.json"


def ports_commerce(fondateur=None, ia=None):
    """{clé : visiteurs ("non", "oui", "reservation"… ou "" inconnu)} des ports de commerce (nature « commerce »). Chaque champ :
    colonne du fondateur (« - » efface), sinon ligne de l'agent non écartée (relu ≠ non, attributs-ports-ia.csv), sinon valeur
    automatique. Le moteur ne fait dormir que dans ceux qui acceptent les plaisanciers (D129) : `visiteurs` « non » seul exclut."""
    import attributs_port
    import csv
    faits = {}
    if attributs_port.CORRECTIONS.exists():
        with attributs_port.CORRECTIONS.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                faits[r["lieu"]] = {c: (r.get(c + "_auto") or "").strip() for c in ("nature", "visiteurs")}
    if ia is None and attributs_port.IA.exists():
        with attributs_port.IA.open(encoding="utf-8") as f:
            ia = [r for r in csv.DictReader(f) if r["champ"] in ("nature", "visiteurs") and (r.get("relu") or "").strip() != "non"]
    for r in ia or []:
        if r["valeur"].strip():
            faits.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"].strip()
    for cle, champs in (attributs_port.corrections() if fondateur is None else fondateur).items():
        for c in ("nature", "visiteurs"):
            if c in champs:
                faits.setdefault(cle, {})[c] = "" if champs[c] == "-" else champs[c]
    return {cle: v.get("visiteurs", "") for cle, v in faits.items() if v.get("nature") == "commerce"}


def courants(toutes=False):
    """Zones de courant validées par le fondateur (D123) : [id, vers, nœuds, lon min, lat min, lon max, lat max, nom, type, max,
    mois de début, mois de fin], dans l'ordre du fichier (la première qui contient le point ce mois-là l'emporte). Type g : courant
    établi, appliqué à la vitesse ; m (marée) et v (variable) : conseil seul. 0 pour une valeur absente."""
    zones = json.loads(COURANTS.read_text(encoding="utf-8"))["zones"] if COURANTS.exists() else []
    return [[z["id"], z.get("vers") or 0, z.get("nd") or 0, *z["boite"], z["nom"], z.get("type", "g"), z.get("max") or 0,
             *(z.get("mois") or [0, 0])] for z in zones if toutes or z.get("valide")]


def maree_escale(a):
    """D118 : ce que le moteur sait de la marée d'une escale, d'après ses faits validés (fondateur ou fiche) :
    « as » assèche (oui, partiel), « ac » [seuil ou ecluse, heures de part et d'autre de la pleine mer ou 0], « co » courant."""
    if not a:
        return {}
    o = {}
    if a.get("assechement") in ("oui", "partiel"):
        o["as"] = a["assechement"]
    if a.get("acces_maree") in ("seuil", "ecluse"):
        o["ac"] = [a["acces_maree"], attributs_mouillage.fenetre_acces(a) or 0]
    if a.get("courant") == "oui":
        o["co"] = 1
    return o


def escale(lieu, noeud, url, a, score=None):
    """Une escale pour le moteur. Un port n'a pas d'attributs de mouillage : ni note ni filtre, il passe pour abrité."""
    e = {"k": lieu["ext_key"], "n": lieu["nom"], "t": TYPES[lieu["type"]], "p": lieu["zone_key"][:2], "z": lieu["zone_key"],
         "la": round(lieu["lat"], 4), "lo": round(lieu["lon"], 4), "nd": noeud[0], "ec": noeud[1]}
    if url:
        e["u"] = url
    e["r"] = reperes.cle(lieu) or ("ancre" if e["t"] == "m" else "port")  # repère de carte (D112), le même que sur les cartes de zone
    if lieu["type"] == "poi":
        e["rep"] = 1  # un repère où l'on mouille : étape de nuit seulement si les faits le disent (moteur : refusNuit)
    if lieu["ext_key"].startswith("osm/"):
        e["osm"] = 1  # connue par son seul nom (port de pêche, quai de commerce…) : le moteur ne la choisit qu'à défaut
    if a is None:
        return e
    s = score or evaluation.evaluer(a)
    notes = {c["cle"]: c["note"] for c in s["criteres"]}
    e.update({"note": s["note"], "pc": s["part_connue"], "nuit": s["nuit"], "us": {u["cle"]: u["note"] for u in s["usages"] if u["note"] is not None},
              "ex": {u["cle"]: u["exclu"] for u in s["usages"] if u["exclu"]},
              "cr": {c: notes[c] for c in CRITERES if notes.get(c) is not None},
              "te": _nombre(a.get("tirant_max")), "pr": _nombre(a.get("profondeur")),
              "lg": next((n for n in [_nombre(a.get("longueur_max"))] if n and n >= LONGUEUR_MIN), None),
              "st": a.get("statut"), "hd": [h for h in (a.get("houle_de") or "").split(";") if h],
              "act": len([x for x in (a.get("activites") or "").split(";") if x]),
              "eau": int(a.get("svc_eau_quai") in evaluation.PRESENT), "gaz": int(a.get("svc_gazole") in evaluation.PRESENT),
              # « nf » : la nuit est un fait dit par le guide ou le fondateur (champ nuit), pas une déduction des notes de roulis et de tenue
              "nf": int(a.get("nuit") in ("agreable", "calme", "jour")) or None})
    return {k: v for k, v in e.items() if v not in (None, [], {}, "")}


def _voisines(lieux, sieges):
    """{clé d'escale : (clé du siège, milles)} : chaque siège lui-même, puis les escales du même pays à moins de BUREAU_MAX
    milles du siège le plus proche (on y va en annexe ou à pied)."""
    par_cle, sortie, par_pays = {e["k"]: e for e in lieux}, {}, {}
    for e in lieux:  # seules les escales du pays du siège sont candidates : on ne mesure que celles-là
        par_pays.setdefault(e["p"], []).append(e)
    for cle in sieges:
        siege = par_cle.get(cle)
        if not siege:
            continue
        for e in par_pays.get(siege["p"], ()):
            ecart = 0.0 if e is siege else _milles(e, siege)
            if ecart <= BUREAU_MAX and ecart < sortie.get(e["k"], (None, 99))[1]:
                sortie[e["k"]] = (cle, ecart)
    for cle in sieges:  # le bureau ou le port de sa propre escale passe avant celui d'une voisine
        if cle in par_cle:
            sortie[cle] = (cle, 0.0)
    return sortie


def _par_mer(graphe, source, borne):
    """{nœud : milles par la mer depuis le nœud `source`}, jusqu'à `borne` milles : plus courts chemins du graphe de navigation."""
    if "_voisins" not in graphe:
        n, v = graphe["noeuds"], [[] for _ in graphe["noeuds"]]
        for a, b, *_ in graphe["aretes"]:
            nm = math.hypot((n[a][0] - n[b][0]) * math.cos(math.radians(n[a][1])), n[a][1] - n[b][1]) * 60
            v[a].append((b, nm))
            v[b].append((a, nm))
        graphe["_voisins"] = v
    dist, tas = {source: 0.0}, [(0.0, source)]
    while tas:
        d, a = heapq.heappop(tas)
        if d > dist[a]:
            continue
        for b, nm in graphe["_voisins"][a]:
            if d + nm <= borne and d + nm < dist.get(b, borne + 1):
                dist[b] = d + nm
                heapq.heappush(tas, (d + nm, b))
    return dist


def bureaux(lieux, graphe):
    """{clé d'escale : bureau de clearance} : l'escale du bureau, et ses voisines (« a » : milles jusqu'au bureau), où l'on
    mouille pour aller faire les formalités en annexe ou à pied. « n » : ce qu'il faut savoir du bureau. « en » : 0 quand on
    n'entre pas dans le pays par cette escale : bureau de sortie seulement, ou pays où l'on va droit au port d'entrée et
    escale hors de la baie du bureau (MEME_BAIE, ou nommée par la table : colonne aussi). La sortie, elle, se fait en voisin."""
    par_lieu = {c["lieu"]: c for c in passages.clearance() if c["lieu"]}
    par_cle = {e["k"]: e for e in lieux}
    # Bureau de marina (sens « marina », Fort Louis) : il ne sert que son escale, les voisines vont au bureau du port.
    marinas = {cle for cle, c in par_lieu.items() if c["sens"] == "marina"}
    directe = {pays for pays, r in passages.formalites().items() if r["entree_directe"] == "oui"}
    colle, vol, mer = MEME_BAIE
    sortie, mers = {}, {}
    voisines = _voisines(lieux, [cle for cle in par_lieu if cle not in marinas])
    voisines.update({cle: (cle, 0.0) for cle in marinas if cle in par_cle})
    for cle, (siege, ecart) in voisines.items():
        c, e, s = par_lieu[siege], par_cle[cle], par_cle[siege]
        sortie[cle] = {"nom": c["nom"], "h": {str(j): plages for j, plages in c["horaires"].items()}, "d": c["duree_h"], "f": c["fiabilite"],
                       "b": c["cle"]}  # D099 : le bureau, pour ses formulaires en ligne propres (Marigot, Gustavia)
        if c["note"]:
            sortie[cle]["n"] = c["note"]
        if ecart:
            sortie[cle]["a"] = round(ecart, 1)
        entree = c["sens"] != "sortie"
        if entree and ecart > colle and e["p"] in directe and cle not in c["aussi"]:
            if siege not in mers:
                mers[siege] = _par_mer(graphe, s["nd"], mer)
            entree = ecart <= vol and mers[siege].get(e["nd"], 99) + e["ec"] + s["ec"] <= mer
        if not entree:
            sortie[cle]["en"] = 0
    connus, par_pays = {c["pays"] for c in passages.clearance()}, {}
    for e in lieux:  # D116 : pays sans bureau connu, ses ports passent pour ports d'entrée, à confirmer
        par_pays.setdefault(e["p"], []).append(e)
    for pays, escales_ in sorted(par_pays.items()):
        if pays not in connus:
            for e in [e for e in escales_ if e["t"] == "p"] or escales_:
                sortie[e["k"]] = {"nom": e["n"], "h": {}, "d": DUREE_INCONNUE, "f": "non_verifie"}
    return sortie


def avitaillements(lieux, graphe):
    """({clé d'escale : (clé du port, [vivres 0 à 2, eau 0 ou 1, carburant 0 ou 1], milles)}, {clé du port : détail public}).
    Un service « non_verifie » s'affiche « à confirmer » et ne compte pas pour le moteur (docs/ITINERAIRE.md §5.2). Une voisine
    hors de la baie du port (MEME_BAIE) en garde les commerces, à pied ou en taxi, pas l'eau ni le carburant (quai, barge).
    Détail d'un port : son nom, conseil, services [type, nom, horaires, délai, fiabilité] ; un service livré ou un drive ajoute
    [ce qu'il faut en savoir, adresse où commander sans son « https:// », comme la page du crédit d'une photo]."""
    par_port, sieges = {}, {}
    for r in passages.avitaillement():
        par_port.setdefault(r["cle"], []).append(r)
        sieges[r["lieu"]] = r["cle"]
    par_cle, ports, niveaux = {e["k"]: e for e in lieux}, {}, {}
    for siege, cle in sieges.items():
        if siege not in par_cle:
            continue
        lignes = par_port[cle]

        def a(genre, fiable=True):
            return any(r["type"] == genre and (r["fiabilite"] != "non_verifie") == fiable for r in lignes)
        vivres = 2 if a("supermarche") or (a("epicerie") and a("marche")) else int(any(a(g) for g in ("epicerie", "marche", "boulangerie")))
        niveaux[cle] = [vivres, int(a("eau")), int(a("carburant"))]
        ports[cle] = {"n": lignes[0]["port"], "t": next((r["note"] for r in lignes if r["type"] == "conseil"), ""),  # le port, pas son escale (« Bourg »)
                      "s": [[r["type"], r["nom"], r["horaires"], r["delai"], FIABLE[r["fiabilite"]]]
                            + ([r["note"], (r.get("site") or "").removeprefix("https://")] if r["type"] in ("livraison", "drive") and (r["note"] or r.get("site")) else [])
                            for r in lignes if r["type"] != "conseil"]}
    colle, vol, mer = MEME_BAIE
    par_escale, mers = {}, {}
    for cle, (siege, ecart) in _voisines(lieux, list(sieges)).items():
        niveau, e, s = niveaux[sieges[siege]], par_cle[cle], par_cle[siege]
        if ecart > colle:
            if siege not in mers:
                mers[siege] = _par_mer(graphe, s["nd"], mer)
            if not (ecart <= vol and mers[siege].get(e["nd"], 99) + e["ec"] + s["ec"] <= mer):
                niveau = [niveau[0], 0, 0]  # Friendship Bay n'a pas la barge d'Admiralty Bay
        par_escale[cle] = (sieges[siege], niveau, round(ecart, 1))
    return par_escale, ports


def rattacher(lieu, noeuds):
    """[nœud, écart en milles] du nœud du graphe le plus proche d'une escale que le graphe ne connaît pas encore, ou None."""
    cos = math.cos(math.radians(lieu["lat"]))
    ecart, n = min((math.hypot((p[0] - lieu["lon"]) * cos, p[1] - lieu["lat"]) * 60, n) for n, p in enumerate(noeuds))
    return [n, round(ecart, 2)] if ecart <= RATTACHE_MAX else None


def hors_graphe(d):
    """Clés des escales possibles que le graphe ne connaît pas : relancer etl/portes_passage.py quand il y en a."""
    connues = graphe_monde()["lieux"]
    return [x["ext_key"] for x, _ in escales_possibles(d) if x["ext_key"] not in connues]


def _photo(p, dims):
    """[identifiant, largeur, hauteur, auteur, licence, page du crédit sans « https:// »] : de quoi réserver la place de
    l'image et écrire le crédit qu'exige la licence (le script refait les liens, comme page_lieu.credit)."""
    auteur = _LIEN.sub("", p["auteur"]).strip()
    if not auteur:  # auteur connu par sa seule adresse (flickr.com/people/jeffgunn/) : son pseudonyme, le crédit reste nominatif
        auteur = p["auteur"].strip(" ()").rstrip("/").rsplit("/", 1)[-1]
    return [p["id"], dims["largeur"], dims["hauteur"], auteur, p["licence"], re.sub(r"^https?://", "", p["page"])]


def vues(cle, photos, dims, choisies):
    """Les photos d'une escale à montrer en grand, la meilleure d'abord : celles de la table des couvertures quand l'escale
    y figure ; sinon celles de la fiche qui tiennent dans le cadre et dont le titre ne dit pas un sujet rapproché."""
    par_id = {p["id"]: p for p in photos if p["id"] in dims}
    if cle in choisies:
        return [par_id[i] for i in choisies[cle] if i in par_id][:PHOTOS]
    return [p for p in par_id.values() if CADRE[0] <= dims[p["id"]]["largeur"] / dims[p["id"]]["hauteur"] <= CADRE[1]
            and not _HORS_SUJET.search(p.get("alt", "").split(" : ", 1)[-1])][:PHOTOS]  # « Escale : titre de la photo »


def contenu(lieu, fiche, a, score, rangs, dims, web, choisies=None):
    """Le contenu d'une étape à cette escale, ce que sa fiche montre déjà : clés courtes, absentes quand on ne sait pas.
    Un repère ou un chantier n'a pas de page : on en garde les faits (amarrage, fond, activités), pas le texte du guide,
    qui n'est pas réécrit (D036)."""
    import contacts
    import page_lieu
    import services_port
    cle, o = lieu["ext_key"], {}
    nom, f = fiche or (None, {})
    court = f["nom"] if fiche else donnees_site.nom_court(lieu["nom"])
    if court != lieu["nom"]:
        o["c"] = court
    photos = vues(cle, f.get("photos", []), dims, choisies or {})
    if photos:
        o["ph"] = [_photo(p, dims[p["id"]]) for p in photos]
    if f.get("videos"):
        o["vi"] = [[v["id"], int(v["format"] == "short"), v["duree"], v["titre"], v["chaine"], v["langue"]] for v in f["videos"][:VIDEOS]]
    # D036 : un texte encore identique à celui du guide (réécriture en attente) ne se recopie pas ici ; il viendra avec elle.
    brutes = [x for _, x in (f.get("guide_source") or {}).get("colonnes") or []]
    resume = (f.get("resume") or "").split("\n")[0].strip()
    plat = lambda x: " ".join(x.split())  # la fiche pose des espaces insécables, le guide non
    du_guide = bool(brutes) and plat(resume) == plat((attributs_mouillage.intro(f["guide_source"], f["nom"]) or "").split("\n")[0])
    if resume and not _GENERIQUE.match(resume) and not du_guide and not _RENVOI.search(resume):
        o["tx"] = fiche_auto.couper(resume, TEXTE)
    colonnes = (f.get("guide") or {}).get("colonnes") or []
    if len(colonnes) > 1 and not (len(brutes) > 1 and colonnes[1][1] == brutes[1]):  # la vie à terre : services, balades, adresses
        terre = re.sub(r"\*\*", "", page_lieu.sans_references(colonnes[1][1])).strip()
        if terre and not _RENVOI.search(terre):
            o["te"] = fiche_auto.couper(terre, A_TERRE)
    activites = list(f.get("activites") or lieu.get("activites") or [])
    activites += [c for c in ((a or {}).get("activites") or "").split(";") if c and c not in activites]
    if activites:
        o["ac"] = activites
    voir = [i["nom"] for i in f.get("a_voir") or []] or [referentiel.sans_source(v) for v, _ in web.get(cle, {}).get("voir", [])]
    voir = [v for v in voir if v and not _DISTANCE.search(v) and not _PRESTATAIRE.search(v)][:A_VOIR]
    if voir:
        o["vo"] = voir
    if a is not None:
        sur = [c for c in referentiel.SERVICES if a.get(f"svc_{c}") == "sur_place"]
        pres = [c for c in referentiel.SERVICES if a.get(f"svc_{c}") == "proximite"]
        valeurs = {c["cle"]: c["valeur"] for c in score["criteres"] if c["cle"] in NATURE and c["valeur"] is not None}
        pictos = {c: v for c, _, _, v, niveau in attributs_mouillage.pictos(a) if niveau != "inconnu"}
        o.update({"sv": sur, "sx": pres, "cv": valeurs, "am": pictos.get("amarrage"), "fd": pictos.get("fond"),
                  "px": None if _RENVOI.search(pictos.get("prix") or "") else pictos.get("prix"), "cd": a.get("clearance_detail")})
    elif fiche:
        services = services_port.services(cle, f.get("guide"), nom)
        code = "".join("1" if v == "oui" else "0" if v == "non" else "?" for _, _, _, v, _ in services)
        if code.strip("?"):
            o["po"] = code  # essence, gazole, eau, douches, toilettes
    rang = rangs["rangs"].get(cle)
    if rang:
        o["rg"] = [rang["rang"], rang["n"], rang["zone_nom"], int(rang["top"]) * (2 if rang.get("bouee") else 1)]  # 2 : top, champ de bouées
    o["fo"] = rangs["fiches"].get(cle, {}).get("forts")
    source = f.get("guide_source") or f.get("guide")
    o["vhf"] = [v for genre, _, v, _ in contacts.contacts(source) if genre == "vhf"] if source else None
    return {k: v for k, v in o.items() if v not in (None, [], {}, "")}


def formalites(lieux):
    """{pays : règles} de formalites-pays.csv ; un pays des escales sans ligne a des valeurs prudentes, montrées « à confirmer »
    (D116) : sortie à faire, pas de court séjour ni de formalité interne, départ dans les 24 h."""
    sortie = {pays: {"t": r["territoire"], "s": r["sortie"], "g": r["groupee_h"], "i": r["interne"], "d": r["declaration"],
                     "pr": r["preavis_h"], "v": r["depart_sous_h"], "frais": r["frais"], "note": r["note"], "f": r["fiabilite"],
                     "sec": r.get("securite") or None, "ed": 0 if r.get("entree_directe") == "non" else 1}
              for pays, r in passages.formalites().items()}
    for pays in sorted({e["p"] for e in lieux} - set(sortie)):
        sortie[pays] = {"t": pays, "s": "oui", "g": None, "i": "", "d": "", "pr": None, "v": None, "frais": "", "note": NOTE_INCONNUE,
                        "f": "non_verifie", "sec": None, "ed": 1}
    return sortie


def libelles():
    """Libellés que le script affiche pour les codes des escales : critères de nature, services, activités (libellé, icône)."""
    return {"cv": {c: [nom, {v: l for v, l, _ in valeurs}] for c, nom, _, _, valeurs in referentiel.CRITERES if c in NATURE},
            "sv": dict(referentiel.LIBELLE_SERVICE), "ac": {c: list(v) for c, v in donnees_site.ACTIVITES.items()}}


def construire(d, a_construire=None, rangs=None):
    """(moteur, fiches) : les deux dictionnaires écrits dans assets/itineraire.json et assets/itineraire-fiches.json.
    `d` vient de donnees.charger() ; `a_construire` et `rangs` (classement.calculer) viennent de site/build.py, refaits sans eux."""
    import classement
    import page_lieu
    import page_zone
    graphe = graphe_monde()
    fiches = fiches_publiees(d, a_construire)
    possibles = escales_possibles(d, fiches=fiches)
    scores = {x["ext_key"]: evaluation.evaluer(a) for x, a in possibles if a is not None}
    if rangs is None:
        rangs = classement.calculer(d, {cle: scores.get(cle) for cle in fiches})
    classiques, deux_nuits, lieux, gardes = passages.classiques(), passages.classiques_deux_nuits(), [], []
    import attributs_port
    ports_fondateur, marees = attributs_port.corrections(), page_lieu.constantes_marees()  # D118 : faits validés des ports, constantes
    commerce = ports_commerce(ports_fondateur)
    for x, a in possibles:
        cle = x["ext_key"]
        if cle not in fiches or cle not in d["chemins_lieux"]:
            continue  # pas de page sur le site : pas une étape (Tobago Cays, Young Island… tant qu'ils restent des repères)
        b = donnees_site.bassin.charger(donnees_site.bassin_du_lieu(d, x))
        xc = dict(x, lon=continu(x, b))
        noeud = graphe["lieux"].get(cle) or rattacher(xc, graphe["noeuds"])
        if not noeud:
            continue
        e = escale(xc, noeud, d["chemins_lieux"][cle], a, scores.get(cle))
        if b["cle"] != donnees_site.bassin.DEFAUT:
            e["bs"] = b["cle"]  # hors des Antilles : ni canal renforcé par l'alizé ni courant portant à l'ouest (moteur)
        fz = next((f for z, f in FUSEAUX_ZONES.items() if x["zone_key"] == z or x["zone_key"].startswith(z + "/")), None)
        if fz:
            e["fz"] = fz
        cy = next((m for z, m in CYCLONES.items() if x["zone_key"] == z or x["zone_key"].startswith(z + "/")), None)
        if b["cle"] != donnees_site.bassin.DEFAUT:
            e["cy"] = cy or []  # mois de la saison cyclonique ([] : aucune) ; sans `cy`, celle des Antilles
        if commerce.get(cle) == "non":
            e["cm"] = 1  # port de commerce fermé aux plaisanciers (D129) : clearance, repère, jamais une nuit (moteur : refusNuit)
        e.update(maree_escale(a if a is not None else ports_fondateur.get(cle)))
        if e.get("ac", [0, 0])[1] and cle in marees:  # fenêtre d'accès : le moteur calcule les pleines mers (maree.js)
            e["mc"] = {k: marees[cle][k] for k in ("c", "z0")}
        if cle in classiques:
            e["cl"] = round(classiques[cle], 2)
        if cle in deux_nuits:
            e["cl2"] = round(deux_nuits[cle], 2)  # part des programmes qui y passent deux nuits
        lieux.append(e)
        gardes.append((x, a))
    par_escale, ports = avitaillements(lieux, graphe)
    dims, web, contenus = page_lieu.index_photos(), attributs_mouillage.web_rubriques(), {}
    choisies = json.loads(COUVERTURES.read_text(encoding="utf-8"))["escales"] if COUVERTURES.exists() else {}
    for e, (x, a) in zip(lieux, gardes):
        cle = e["k"]
        if cle in par_escale:
            e["ap"], e["av"], ecart = par_escale[cle]
            if ecart:
                e["ad"] = ecart
        c = contenu(x, fiches.get(cle), a, scores.get(cle), rangs, dims, web, choisies)
        if a is None and "po" in c:  # port : eau et gazole au quai, pour le moteur comme pour un mouillage
            e.update({k: 1 for k, v in (("gaz", c["po"][1]), ("eau", c["po"][2])) if v == "1"})
        if c:
            contenus[cle] = c
    presents = {e["k"] for e in lieux}
    # Événements du calendrier (D074) : la liste publique, et pour chaque escale ceux dont le site est à EV_RAYON milles au plus.
    agenda = evenements.publics(evenements.lire(), d["chemins_lieux"])
    for e in lieux:
        proches = [x for x, ev in enumerate(agenda) if _milles(ev, e) <= EV_RAYON]
        if proches:
            e["ev"] = proches
    # D116 : les cases voisines d'une escale ou d'un nœud du graphe (le moteur lit la case du milieu d'une étape, ou une voisine) ; dans le
    # Pacifique, une case à l'ouest de -145° vaut aussi en longitude continue, au-delà de 180° (comme les escales)
    vent, pres = {}, {(round(la / 2), round(lo / 2)) for la, lo in [(e["la"], e["lo"]) for e in lieux] + [(n[1], n[0]) for n in graphe["noeuds"]]}
    for (lat, lon, mois), (direction, force) in sorted(passages.vent().items()):
        for lo in (lon, lon + 360) if lon < -145 else (lon,):
            if any((round(lat / 2) + a, round(lo / 2) + o) in pres for a in (-1, 0, 1) for o in (-1, 0, 1)):
                vent.setdefault(f"{lat:g},{lo:g}", [None] * 12)[mois - 1] = [direction, force]
    zones, textes = {}, {}  # pays, archipels et îles qui ont une escale : ce que l'équipage peut vouloir visiter
    for e in lieux:
        morceaux = e["z"].split("/")
        for n in range(1, len(morceaux) + 1):
            cle = "/".join(morceaux[:n])
            if cle in d["par_cle"] and cle not in zones:
                zones[cle] = d["par_cle"][cle]["nom"]
                z = page_zone.contenu_zone(d["chemins"][cle]) if cle in d["chemins"] else {}
                texte = {k: z[source] for k, source in (("n", "nom_article"), ("m", "monnaie"), ("l", "langues")) if z.get(source)}
                if "n" not in texte and zones[cle] in ARTICLES:
                    texte["n"] = ARTICLES[zones[cle]]
                if texte:
                    textes[cle] = texte
    moteur = {
        "lieux": lieux, "zones": dict(sorted(zones.items())),
        # noms des pays et des zones dans les autres langues (Wikidata), quand ils diffèrent du français :
        # « Clearance out of Grenada », pas « of de la Grenade » ; « Kurs na Grenadyny », pas « na Grenadines »
        # (D116 suite : à défaut, le nom de la page de zone, « Florida » pour la Floride qui nomme une croisière)
        "np": {c: n for c in sorted(zones) for n in [{lg: v for lg in i18n.AUTRES
                                                      for v in [i18n.libelle(c, lg) or page_zone.NOM_PAGE_LG.get(c, {}).get(lg)] if v and v != zones[c]}] if n},
        "liees": {z: l for z, l in LIEES.items() if z in zones},
        "vaut": {z: v for z, v in VAUT.items() if z in zones and v in zones},
        "noeuds": graphe["noeuds"], "aretes": graphe["aretes"],
        "ponts": {p["cle"]: {"nom": p["nom"], "e": p["entree"], "s": p["sortie"], "j": p["jours"], "etat": p["etat"]} for p in passages.ponts()},
        "acces": {lieu: suites for lieu, suites in passages.acces_ponts().items() if lieu in presents},
        "clearance": bureaux(lieux, graphe),
        # D099 : formulaires en ligne (p : pays, b : bureau qui a le sien, s : 1 obligatoire, t : type, o : 1 service officiel)
        "formulaires": [{"n": f["nom"], "u": f["url"], "p": f["pays"], "b": f["lieu"], "s": int(f["statut"] == "obligatoire"),
                         "t": f["type"], "o": int(f["fiabilite"] == "officiel")} for f in passages.formulaires()],
        "formalites": formalites(lieux),
        # D147 : croisières de référence du secteur, une par ligne de la table, les escales sans page du site mises à None
        "refs": [dict(r, e=[k if k in presents or k == "MER" else None for k in r["e"]]) for r in passages.croisieres_reference()
                 if r["de"] in presents and r["re"] in presents],
        "ev": [{k: ev[k] for k in ("i", "g", "m", "p", "j") if k in ev} for ev in agenda],
        "vent": vent, "courants": courants(), "fuseaux": {pays: FUSEAUX[pays] for pays in sorted({e["p"] for e in lieux})},
        # Repères de carte (D112) : les images des repères présents, avec (`cle`) et sans (`cle-s`) rose des vents, pour la carte du tracé
        "reperes": {c: s for c, s in reperes.images().items() if c.split("-")[0] in {e["r"] for e in lieux}},
    }
    return moteur, {"escales": contenus, "ports": ports, "zones": textes, "lib": libelles()}


def donnees(d):
    """Le dictionnaire du moteur seul (assets/itineraire.json)."""
    return construire(d)[0]


if __name__ == "__main__":
    for nom, contenu_ in zip(("itineraire.json", "itineraire-fiches.json"), construire(donnees_site.charger())):
        texte = json.dumps(contenu_, ensure_ascii=False, separators=(",", ":"))
        print(f"{nom} : {len(texte.encode('utf-8')) // 1024} Ko")
