"""Données du site : chemins d'URL (D003), comptages et index de recherche.

Tout vient de etl/import_points_gps.load() : les pages n'affichent aucun chiffre saisi à la main.
"""
import json
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))
import bassin  # noqa: E402
import completude  # noqa: E402  (D130 : verrou des fiches admises en production)
import import_points_gps as imp  # noqa: E402
import reperes  # noqa: E402  (D115 : le genre affiché suit le repère)
from corrections import ACTIVITES  # noqa: E402,F401 : catalogue des activités cochées dans l'admin

LANGUE = "fr"
# Le bassin courant (D101, data/bassins/<slug>.json) : slug d'URL, nom, étendue et compléments de nom (« du bassin », « au bassin »).
B = bassin.courant()
BASSIN = B["slug"][LANGUE]
NOM_BASSIN = B["nom"][LANGUE]
DU_BASSIN = B["complement"][LANGUE]["de"]
AU_BASSIN = B["complement"][LANGUE]["a"]
ETENDUE = B["etendue"][LANGUE]
ETENDUE_MAJ = ETENDUE[:1].upper() + ETENDUE[1:]
DATE_DONNEES = "20 novembre 2026"  # date de vérification des guides
DATE_DONNEES_ISO = "2026-11-20"
SEUIL_AUTRES = 3  # D058 : l'accueil cite les autres zones à partir de 3 escales
# type en base -> (segment d'URL des pages du bassin, singulier, pluriel)
TYPES = {
    "mouillage": ("mouillages", "mouillage", "mouillages"),
    "port_marina": ("ports", "port", "ports"),
}
# Genre sous lequel une escale est comptée -> (singulier, pluriel), dans l'ordre des phrases. Un champ de bouées (ancre interdite)
# garde le type « mouillage » (pages, adresses, classement) mais ne compte plus dans « N mouillages » (30/12/2026).
BOUEES = "bouees"
COMPTES = {"mouillage": ("mouillage", "mouillages"), BOUEES: ("champ de bouées", "champs de bouées"), "port_marina": ("port", "ports")}

# Destinations de l'accueil, du nord au sud : (région, présentation, zones), lues dans le bassin. Clé de zone : le pays, ou une île
# quand le pays ISO n'est qu'un regroupement administratif (Pays-Bas caribéens, États-Unis).
REGIONS = [(x["nom"], x["texte"], x["zones"]) for x in B["regions"]]
# Ces deux tables réunissent tous les bassins (D109) ; un pays présent dans deux bassins (D114) y figure une fois.
HORS_ACCUEIL = {c for b in bassin.tous() for c in b["hors_accueil"]}  # pays présents dans les données mais absents de l'accueil (La Navasse : refuge fermé au public)
PAYS_COURT = {c: v for b in bassin.tous() for c, v in b["pays_court"].items()}  # pour départager deux zones de même nom sans allonger le lien
EXEMPLES = B["exemples"]  # lieux proposés sous le champ de recherche (clés d'import)

REPERE_ILE = "Repère d’île / îlot"
LIBELLE_SOUS_TYPE = {
    "Marina": "Marina",
    "Champ de bouées": "Champ de bouées",
    REPERE_ILE: "Île",
    "Repère de baie / plan d’eau": "Baie",
}
LIBELLE_TYPE = {"mouillage": "Mouillage", "port_marina": "Port", "reparation": "Chantier", "poi": "Repère"}
CATEGORIE = {"mouillage": "mouillage", "port_marina": "port", "reparation": "chantier", "poi": "repere"}
NIVEAU = {"pays": "Pays", "region": "Région", "archipel": "Archipel", "ile": "Île"}
# Noms des zones dans les langues du site (etl/noms_zones.py, Wikidata CC0), cherchés comme le nom affiché.
NOMS_ZONES = RACINE / "data/raw/wikidata/noms-zones.json"
ALIAS_ZONES = {  # sigles et noms d'usage que Wikidata n'a pas ou que etl/noms_zones.py écarte comme codes
    "VG": ["BVI"], "VI": ["USVI"], "SX": ["SXM"], "MF": ["SXM"], "TT/ile:Trinidad": ["Trinité"],
}


def slug(texte):
    """Segment d'URL : minuscules ASCII et tirets. Les noms propres gardent tous leurs mots."""
    t = re.sub(r"[’'](?=s\b)", "", texte)  # possessif anglais : Nelson’s -> nelsons
    t = re.sub(r"[’']", "-", t)  # élision : L’Esterre -> l-esterre
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")


def nom_court(nom):
    """« Grand Bay / Jew Bay, Carriacou » -> « Grand Bay » : le premier nom d'un libellé des guides, pour les listes."""
    tete = re.split(r" / | : |, ", nom)[0]
    if tete.count("(") > tete.count(")"):  # virgule entre parenthèses : « Cayos Limón (Banedup, Nuinudup) » reste entier
        tete = re.split(r" / | : ", nom)[0]
    return tete


def nom_url(x):
    """Le nom qui fait l'adresse : celui des sources, même si l'admin a renommé le lieu ou la zone (etl/corrections.py)."""
    return x.get("nom_url", x["nom"])


def nom_zone(zone):
    return imp.PAYS[zone["pays"]] if zone["niveau"] == "pays" else zone["nom"]


def chemins_zones(zones):
    """{clé de zone: chemin}. Le slug d'une zone est unique dans son pays.

    Une île qui porte le nom de son pays partage la page du pays : /fr/dominique/, pas /fr/dominique/dominique/.
    """
    par_cle = {z["ext_key"]: z for z in zones}
    homonymes = Counter((z["pays"], slug(nom_url(z))) for z in zones if z["niveau"] != "pays")
    chemins, pris = {}, set()
    for z in zones:  # les parents précèdent leurs enfants
        racine = f"/{LANGUE}/{slug(imp.PAYS[z['pays']])}/"
        if z["niveau"] == "pays":
            chemins[z["ext_key"]] = racine
            continue
        s = slug(nom_url(z))
        parent = par_cle[z["parent"]]
        if parent["niveau"] == "pays" and racine.endswith(f"/{s}/"):
            chemins[z["ext_key"]] = racine
            continue
        if homonymes[(z["pays"], s)] > 1 and parent["niveau"] != "pays":
            # même nom ailleurs dans le pays : on précise par le parent, ou par le niveau si le parent porte ce nom
            s = f"{s}-{z['niveau']}" if slug(nom_url(parent)) == s else f"{s}-{slug(nom_url(parent))}"
        if (z["pays"], s) in pris:
            raise ValueError(f"chemin de zone en double : {racine}{s}/")
        pris.add((z["pays"], s))
        chemins[z["ext_key"]] = f"{racine}{s}/"
    return chemins


def est_la_zone(lieu, zone):
    """Le repère d'île qui désigne l'île elle-même : il n'a pas de page à lui. Devenu mouillage (D047), il garde une fiche."""
    return lieu.get("type", "poi") == "poi" and lieu["sous_type"] == REPERE_ILE and slug(nom_url(lieu)) == slug(nom_url(zone))


def chemins_lieux(lieux, chemins, par_cle):
    """{clé de lieu: chemin}, sous le chemin de sa zone."""
    res, vus, pris = {}, Counter(), set(chemins.values())
    for lieu in lieux:
        if est_la_zone(lieu, par_cle[lieu["zone_key"]]):
            res[lieu["ext_key"]] = chemins[lieu["zone_key"]]
            continue
        zone = par_cle[lieu["zone_key"]]
        propre = slug(nom_url(lieu))
        if propre == slug(nom_url(zone)) and lieu.get("type") in ("mouillage", "port_marina"):  # porte le nom de son île : sous sa page
            propre = "mouillage" if lieu["type"] == "mouillage" else "port"
        base = chemins[lieu["zone_key"]] + propre
        vus[base] += 1
        chemin = f"{base}/" if vus[base] == 1 else f"{base}-{vus[base]}/"
        if chemin in pris:
            raise ValueError(f"chemin en double : {chemin}")
        pris.add(chemin)
        res[lieu["ext_key"]] = chemin
    return res


def libelles(b):
    """Les mots d'un bassin dans la langue des pages (D109) : nom, « des … », « aux … », étendue, adresse de ses pages."""
    etendue = b["etendue"][LANGUE]
    return {"nom": b["nom"][LANGUE], "du": b["complement"][LANGUE]["de"], "au": b["complement"][LANGUE]["a"], "etendue": etendue,
            "etendue_maj": etendue[:1].upper() + etendue[1:], "url": bassin.chemin(b, LANGUE)}


def vue(d, b):
    """Les données réduites au bassin `b` (D109) : ses zones et ses lieux. Chemins, comptes et tables de recherche restent ceux du
    site entier : une page du bassin peut toujours nommer un voisin d'un autre bassin."""
    lieux = [x for x in d["lieux"] if bassin_du_lieu(d, x) == b["cle"]]
    cles = set()
    for x in lieux:  # les zones du bassin : celles qui contiennent un de ses lieux, et leurs parents (D114 : un pays peut
        cle = x["zone_key"]  # avoir une côte dans deux bassins, la France en Méditerranée et dans l'Atlantique)
        while cle:
            cles.add(cle)
            cle = d["par_cle"][cle]["parent"]
    return {**d, "bassin": b, "zones": [z for z in d["zones"] if z["ext_key"] in cles], "lieux": lieux}


def bassin_du_lieu(d, x):
    """La clé du bassin d'un lieu : celle de son dossier source (import), sinon celle que sa position donne (lieu ajouté dans l'admin)."""
    return x.get("bassin") or bassin.du_lieu(d["par_cle"][x["zone_key"]]["pays"], x.get("lat"), x.get("lon"))


def bassins_publies(d):
    """Les bassins qui ont au moins un lieu publié, dans l'ordre de data/bassins/ (D109). `d` : les données du site entier."""
    cles = {bassin_du_lieu(d, x) for x in d["lieux"]}
    return [b for b in bassin.tous() if b["cle"] in cles]


def genre_compte(lieu):
    """Le genre sous lequel un lieu est compté (COMPTES) : son type, sauf le champ de bouées, compté à part des mouillages."""
    return BOUEES if lieu["type"] == "mouillage" and lieu.get("sous_type") == "Champ de bouées" else lieu["type"]


def compter(par_cle, lieux):
    """Nombre de lieux par zone, sous-zones comprises : au total et par genre compté (genre_compte)."""
    total, par_type = Counter(), Counter()
    for lieu in lieux:
        cle = lieu["zone_key"]
        while cle:
            total[cle] += 1
            par_type[(cle, genre_compte(lieu))] += 1
            cle = par_cle[cle]["parent"]
    return total, par_type


def charger(brouillons=False):
    """`brouillons` : les fiches en brouillon en plus des publiées (l'agent de complétion sur une fiche de l'admin, D077)."""
    zones, lieux = imp.load()
    garder = ("publie", "brouillon") if brouillons else ("publie",)
    lieux = [x for x in lieux if x["statut_publication"] in garder]  # brouillons et archives restent dans l'admin
    lieux = completude.filtrer(lieux)  # D130 : en production, seules les fiches admises (les autres restent sur dev)
    par_cle = {z["ext_key"]: z for z in zones}
    chemins = chemins_zones(zones)
    total, par_type = compter(par_cle, lieux)
    return {
        "bassin": B, "zones": zones, "lieux": lieux, "par_cle": par_cle, "lieux_par_cle": {x["ext_key"]: x for x in lieux},
        "chemins": chemins, "chemins_lieux": chemins_lieux(lieux, chemins, par_cle),
        "total": total, "par_type": par_type,
    }


def totaux(d):
    return {
        "lieux": len(d["lieux"]),
        "pays": sum(z["niveau"] == "pays" for z in d["zones"]),
        "iles": sum(z["niveau"] == "ile" for z in d["zones"]),
        "mouillages": sum(genre_compte(lieu) == "mouillage" for lieu in d["lieux"]),
        "bouees": sum(genre_compte(lieu) == BOUEES for lieu in d["lieux"]),
        "ports": sum(lieu["type"] == "port_marina" for lieu in d["lieux"]),
    }


def nombre(n, genre):
    """« 1 mouillage », « 6 mouillages », « 2 champs de bouées », « 3 ports »."""
    singulier, pluriel = COMPTES[genre]
    return f"{n} {singulier if n == 1 else pluriel}"


def decompte(n):
    """« 12 mouillages, 3 champs de bouées et 4 ports » : `n` = {genre compté: nombre} ; un genre à zéro est omis, « » si rien."""
    parts = [nombre(n[g], g) for g in COMPTES if n.get(g)]
    return " et ".join(filter(None, [", ".join(parts[:-1]), *parts[-1:]]))


def destinations(d):
    """[(région, présentation, [{nom, url, n}])] pour l'annuaire de l'accueil."""
    res = []
    for region, texte, cles in ((x["nom"], x["texte"], x["zones"]) for x in d["bassin"]["regions"]):
        res.append((region, texte, [{"nom": nom_zone(d["par_cle"][c]), "url": d["chemins"][c], "n": d["total"][c]} for c in cles]))
    return res


def situation(d, zone):
    """Où se trouve l'île, en un mot : son archipel, sinon son pays."""
    parent = d["par_cle"][zone["parent"]]
    return parent["nom"] if parent["niveau"] != "pays" else imp.PAYS[zone["pays"]]


def iles_phares(d, combien=8):
    """Les îles qui comptent le plus de mouillages (champs de bouées compris : l'ordre n'a pas changé), puis de ports."""
    iles = [z for z in d["zones"] if z["niveau"] == "ile" and a_sa_page(d, z)]
    cle = lambda z: (-d["par_type"][(z["ext_key"], "mouillage")] - d["par_type"][(z["ext_key"], BOUEES)],
                     -d["par_type"][(z["ext_key"], "port_marina")], -d["total"][z["ext_key"]], z["nom"])
    res = []
    for z in sorted(iles, key=cle)[:combien]:
        types = [{"type": t, "n": d["par_type"][(z["ext_key"], t)], "texte": nombre(d["par_type"][(z["ext_key"], t)], t)}
                 for t in COMPTES if d["par_type"][(z["ext_key"], t)]]
        res.append({"cle": z["ext_key"], "nom": z["nom"], "url": d["chemins"][z["ext_key"]],
                    "situation": situation(d, z), "types": types})
    return res


def a_sa_page(d, zone):
    """Vrai pour une zone affichable à l'accueil qui ne partage pas la page de son pays."""
    return zone["pays"] not in HORS_ACCUEIL and d["chemins"][zone["ext_key"]] != d["chemins"][zone["pays"]]


def autres_zones(d, sauf):
    """Îles, archipels et régions absents de `sauf` qui comptent au moins SEUIL_AUTRES escales : lien vers leur page,
    les plus fournis d'abord (D058 : plus de hub de type par zone)."""
    res = []
    for z in d["zones"]:
        if z["niveau"] == "pays" or z["ext_key"] in sauf or not a_sa_page(d, z):
            continue
        n = {t: d["par_type"][(z["ext_key"], t)] for t in COMPTES}
        if sum(n.values()) < SEUIL_AUTRES:
            continue
        res.append({"cle": z["ext_key"], "nom": z["nom"], "pays": PAYS_COURT.get(z["pays"], imp.PAYS[z["pays"]]), "n": sum(n.values()),
                    "url": d["chemins"][z["ext_key"]], "texte": decompte(n)})
    homonymes = Counter(nom for nom, _ in {(h["nom"], h["cle"]) for h in res})
    for h in res:  # deux archipels « Grenadines » : on précise le pays
        h["libelle"] = f"{h['nom']}, {h['pays']}" if homonymes[h["nom"]] > 1 else h["nom"]
    return sorted(res, key=lambda h: (-h["n"], h["libelle"]))


def exemples(d):
    par_cle = {lieu["ext_key"]: lieu for lieu in d["lieux"]}
    return [{"nom": par_cle[c]["nom"], "url": d["chemins_lieux"][c]} for c in EXEMPLES]


def alias_zone(noms, nom):
    """Les autres noms d'une zone (libellés de Wikidata dans chaque langue, puis ses alias), sans doublon du nom affiché."""
    vus, res = {slug(nom)}, []
    for v in list(noms.get("libelles", {}).values()) + noms.get("alias", []):
        if slug(v) not in vus:
            vus.add(slug(v))
            res.append(v)
    return res


def index_recherche(d, publiees=(), zones_carte=None, extras=None):
    """Index du champ de recherche : zones puis lieux. Clés courtes, le fichier part sur le réseau.
    « f » marque les lieux et les zones dont la page existe (publiees) : seuls eux sont proposés par « Chercher un lieu ».
    `zones_carte` : {clé de zone: champs de la mini-fiche de la carte de l'accueil} (page_zone.zones_carte).
    `extras` : {chemin d'une fiche: {q: Portolea score, g: usages adaptés et services}} (page_lieu.construire).
    « a » : autres noms de la zone (toutes langues) ; « ph » : rang des îles phares, proposées au champ vide ;
    « k » : clé d'un port publié, pour ajouter une base dans l'espace membre (D066)."""
    noms = json.loads(NOMS_ZONES.read_text(encoding="utf-8")) if NOMS_ZONES.exists() else {}
    phares = {z["cle"]: i for i, z in enumerate(iles_phares(d, 5), 1)}
    items = []
    for z in d["zones"]:
        cle = z["ext_key"]
        if z["niveau"] != "pays" and d["chemins"][cle] == d["chemins"][z["pays"]]:
            continue  # l'île principale partage la page du pays : une seule entrée
        precision = NIVEAU[z["niveau"]] if z["niveau"] == "pays" else f"{NIVEAU[z['niveau']]} · {imp.PAYS[z['pays']]}"
        item = {"n": nom_zone(z), "s": precision, "u": d["chemins"][cle], "t": "zone", **(zones_carte or {}).get(cle, {})}
        if item["u"] in publiees:
            item["f"] = 1
        alias = alias_zone(noms.get(cle, {}), item["n"]) + ALIAS_ZONES.get(cle, [])
        if alias:
            item["a"] = alias
        if cle in phares:
            item["ph"] = phares[cle]
        items.append(item)
    for lieu in d["lieux"]:
        zone = d["par_cle"][lieu["zone_key"]]
        if est_la_zone(lieu, zone):
            continue  # l'île elle-même : déjà présente comme zone
        libelle = reperes.libelle(lieu) or LIBELLE_SOUS_TYPE.get(lieu["sous_type"], LIBELLE_TYPE[lieu["type"]])
        ou = nom_zone(zone) if zone["niveau"] == "pays" else f"{zone['nom']}, {imp.PAYS[zone['pays']]}"
        item = {"n": lieu["nom"], "s": f"{libelle} · {ou}", "u": d["chemins_lieux"][lieu["ext_key"]], "t": CATEGORIE[lieu["type"]]}
        if item["u"] in publiees:
            item["f"] = 1
            item.update((extras or {}).get(item["u"], {}))
            if lieu["type"] == "port_marina":
                item["k"] = lieu["ext_key"]  # la base d'un loueur, ajoutée à la main, est un port du générateur (D066, compte.js)
        if lieu.get("autres_noms"):
            item["a"] = [x.strip() for x in lieu["autres_noms"].split(";") if x.strip()]
        if lieu["lat"] is not None:
            item["la"], item["lo"] = round(lieu["lat"], 5), round(lieu["lon"], 5)
            if lieu["type"] in reperes.PAR_DEFAUT:
                item["r"] = reperes.cle(lieu)  # repère de carte (D112) : la carte du monde pose les escales de l'index
        items.append(item)
    return items
