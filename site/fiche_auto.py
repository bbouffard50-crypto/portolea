"""Fiches automatiques des escales, assemblées à partir des guides, des données et d'OpenStreetMap.

Chaque escale placée (mouillage, port ou marina) qui n'a pas de fiche rédigée dans site/contenu/lieux/ reçoit une fiche
tirée de son passage dans les guides : la ligne du tableau qui la décrit et le texte de sa section.
  - Volumes 1 à 4 : la n-ième fiche d'un secteur de l'index GPS (points-gps.csv) est la n-ième ligne des tableaux de ce
    secteur. Si les nombres ne concordent pas, l'escale n'a pas de passage plutôt qu'un passage faux.
  - Guadeloupe et Grenadines : la ligne qui porte le nom de l'escale (clé du lieu).
Rien n'est déduit du texte (fond, abri, tarifs) : une section sans source n'apparaît pas sur la fiche.
"""
import csv
import hashlib
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

import attributs_mouillage
import textes_uniques  # noqa: E402
import donnees
import reperes
from composants import degres_minutes

ICI = Path(__file__).resolve().parent
GUIDES = donnees.imp.RAW / "guides"  # les guides du bassin (D101)
INDEX_GPS = donnees.imp.CSV_POINTS
FONDS = ICI / "assets/carte"
REPARTITION = ICI / "contenu/fonds.json"  # {lieu : archive}, écrit par etl/fond_carte.py
PHOTOS_VALIDEES = ICI / "contenu/photos-escales.json"  # {lieu : [photo]}, photos libres validées par le fondateur
VIDEOS_VALIDEES = ICI / "contenu/videos-escales.json"  # {lieu : [vidéo]}, vidéos YouTube validées par le fondateur
VERIFIE_LE = "2026-11-20"  # vérification des guides (CLAUDE.md §12)
TYPES = ("mouillage", "port_marina")
ARTICLE = {"Marina": "une marina", "Champ de bouées": "un champ de bouées", "Mouillage": "un mouillage", "Port": "un port",
           "Mouillage à l’ancre": "un mouillage à l’ancre", "Mouillage sur bouées": "un mouillage sur bouées",
           "Ancre ou bouées": "un mouillage sur ancre ou bouées", "Port de plaisance public": "un port de plaisance public",
           "Port de commerce": "un port de commerce", "Port de pêche": "un port de pêche", "Quai, ponton": "un quai"}


def article(genre):
    return ARTICLE.get(genre, "un mouillage")


def sans_redite(texte):
    """Le texte sans les phrases répétées mot pour mot (volume 4 : « Anse La Raye : fonds de 5 à 10 m… » écrit deux fois)."""
    vues, res = set(), []
    for phrase in re.split(r"(?<=[.!?])\s+", texte):
        if phrase not in vues:
            vues.add(phrase)
            res.append(phrase)
    return " ".join(res)


def lire_guide(chemin):
    """Sections ## et ### d'un guide : titre, paragraphes et lignes de tableau dont la première cellule est en gras."""
    sections, entetes = [], None
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        ligne = ligne.strip()
        m = re.match(r"^(#{2,3}) (.+)", ligne)
        if m:
            sections.append({"niveau": len(m.group(1)), "titre": m.group(2).strip(), "texte": [], "lignes": []})
            entetes = None
            continue
        if not sections:
            continue
        if ligne.startswith("|"):
            cellules = [c.strip() for c in ligne.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cellules):
                continue
            if entetes is None:
                entetes = cellules
                continue
            m = re.fullmatch(r"\*\*(.+?)\*\*(.*)", cellules[0])
            if m:
                colonnes = list(zip(entetes[1:], cellules[1:]))
                suite = m.group(2).strip()
                if colonnes and re.match(r"[A-ZÀ-Ý*]", suite):  # « **Grand Anse / …** Grand Anse : fonds… » : complète la première colonne
                    colonnes[0] = (colonnes[0][0], sans_redite(f"{colonnes[0][1]} {suite}"))
                sections[-1]["lignes"].append({"nom": m.group(1).strip(), "colonnes": colonnes})
            continue
        entetes = None
        if ligne:
            sections[-1]["texte"].append(ligne)
    return sections


def passage(ligne, section, h2):
    contexte = [(section["titre"], section["texte"])]
    if h2 is not section and h2["texte"]:
        contexte.insert(0, (h2["titre"], h2["texte"]))
    return {"titre": ligne["nom"], "colonnes": ligne["colonnes"], "contexte": [c for c in contexte if c[1]]}


# D138 : une ligne de guide qui réunit plusieurs escales est découpée par escale. Une phrase étiquetée du nom d'une escale
# (« Grand Anse : … », « Grand Anse et Morne Rouge : … ») ne va qu'à celle-là ; les phrases sans étiquette restent le tronc
# commun du secteur, sur chaque page. Rien n'est déduit : une escale sans phrase à elle n'a qu'un texte de secteur.
GENERIQUES_ALIAS = {"bay", "baie", "anse", "marina", "harbour", "harbor", "island", "islands", "isla", "cay", "cays", "cayo", "cayos",
                    "cove", "beach", "point", "pointe", "port", "puerto", "bahia", "ensenada", "ile", "ilet", "archipielago", "sound",
                    "lagoon", "reef", "yacht", "club", "marine", "park", "basin", "bluff", "town", "mooring", "field", "rock", "the", "of"}
ARTICLES = re.compile(r"\b(?:de|du|des|la|le|les|las|los|el|del|a)\b|\b[ld]'")  # « Anse du Colombier » = « Anse de Colombier »
SEGMENT = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀ-ÝÎÔ«(*])")  # une phrase : jusqu'au point suivi d'une majuscule
ETIQUETTE = re.compile(r"^([A-ZÀ-ÝÎÔ][^:;.]{0,70}?)[\s\u00a0\u202f]?:\s+(\S.*)$")  # « Grand Anse : la baie… »
SEPARATEURS = re.compile(r"\s+et\s+|\s*/\s*|\s*,\s*|\s+ou\s+|\s+&\s+")


def _norme(texte):
    texte = unicodedata.normalize("NFKD", texte.lower().replace("’", "'").replace("-", " "))
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", ARTICLES.sub(" ", re.sub(r"\bsainte?\b", "st", texte))).strip()


def alias(nom):
    """Les formes sous lesquelles un guide étiquette une escale, normalisées : « Grand Anse Bay » → grand anse bay, grand anse ;
    « Saint David’s Harbour » → st david's harbour, st david's. Les mots génériques tombent par les bouts, un mot au moins reste."""
    mots = _norme(re.sub(r"\s*\([^)]*\)|,.*$", "", nom)).split()
    res = {" ".join(mots)}
    while len(mots) > 1 and (mots[0] in GENERIQUES_ALIAS or mots[-1] in GENERIQUES_ALIAS):
        court = mots[1:] if mots[0] in GENERIQUES_ALIAS else mots[:-1]
        if len(court) == 1 and court[0] in GENERIQUES_ALIAS:
            break  # « Marina Cay » ne devient pas « cay » ; « Marina Puerto Bahía » s'arrête à « puerto bahia »
        mots = court
        res.add(" ".join(mots))
    return res


def lieu_etiquette(etiquette, lieux):
    """Les escales de la ligne que nomme une étiquette : forme exacte (« Grand Anse »), début de nom (« Santiago » pour la marina et
    la baie de Santiago de Cuba), nom suivi d'une précision (« Sombrero au large »), fin de nom (« Camanoe » pour Great Camanoe),
    ou complément de lieu (« Quai et services à Puerto Bahía »)."""
    n = _norme(etiquette)
    if len(n) < 3:
        return set()
    for regle in (lambda a: a == n,
                  lambda a: a.startswith(n) and a[len(n)] in " '",
                  lambda a: len(a) >= 4 and n.startswith(a + " "),
                  lambda a: len(a) >= 4 and (" " + a).endswith(" " + n),
                  lambda a: len(a) >= 5 and n.endswith(" " + a)):
        vise = {l for l in lieux if any(regle(a) for a in alias(l))}
        if vise:
            return vise
    return set()


def decouper(cellule, lieux):
    """[(phrase, escales visées ou None)] : les phrases d'une cellule, l'étiquette retirée quand elle nomme des escales de la ligne."""
    res = []
    for seg in SEGMENT.split(cellule):
        m = ETIQUETTE.match(seg.replace("**", ""))
        vise = None
        if m:
            parts = [p for p in SEPARATEURS.split(re.sub(r"\s*\([^)]*\)", "", m.group(1))) if p.strip()]
            vise = {l for p in parts for l in lieu_etiquette(p, lieux)} or None
            if vise:
                texte = m.group(2)
                seg = f"{texte[0].upper()}{texte[1:]}"
        res.append((seg, vise))
    return res


def pour_lieu(ligne, lieu, lieux):
    """(colonnes de la ligne pour une escale, a-t-elle des phrases à elle) : ses phrases et le tronc commun, dans l'ordre."""
    colonnes, propre = [], False
    for titre, cellule in ligne["colonnes"]:
        morceaux = decouper(cellule, lieux)
        if all(vise is None for _, vise in morceaux):
            colonnes.append((titre, cellule))  # rien d'étiqueté : la cellule telle quelle, ses empreintes ne bougent pas
            continue
        gardes = [seg for seg, vise in morceaux if vise is None or lieu in vise]
        propre = propre or any(vise and lieu in vise for _, vise in morceaux)
        colonnes.append((titre, " ".join(gardes)))
    return colonnes, propre


TECHNIQUE = re.compile(r"^services|eau|carburant|technique|chantier|accastillage|mise à sec|approvisionnement", re.I)  # colonne de services
DESCRIPTIONS = Path(__file__).resolve().parent.parent / "data/review/descriptions.csv"
COLONNES_DESC = ["lieu", "nom", "mouillage", "terre", "source", "date", "relu"]


def empreinte(p):
    """Empreinte du passage des guides : une description réécrite ne vaut que pour le texte dont elle est tirée (§3.7)."""
    return hashlib.sha1("\n".join(x for _, x in p["colonnes"]).encode("utf-8")).hexdigest()[:12]


def lire_descriptions(chemin=DESCRIPTIONS):
    """{lieu : ligne} de data/review/descriptions.csv : descriptions réécrites (D025), relues par le fondateur."""
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: r for r in csv.DictReader(f)}


@lru_cache(maxsize=None)
def descriptions():
    return lire_descriptions()


def ecrire_descriptions(lignes, chemin=DESCRIPTIONS):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with chemin.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, COLONNES_DESC, extrasaction="ignore")
        w.writeheader()
        w.writerows(sorted(lignes.values(), key=lambda r: r["lieu"]))


def reecrit(p, ligne):
    """Le passage tel que la fiche l'affiche : la description réécrite remplace la cellule d'amarrage et celle d'à terre,
    sauf si le fondateur l'a refusée (relu = non) ou si le guide a changé depuis (empreinte différente)."""
    if not p or not ligne or ligne.get("relu") == "non" or ligne.get("source") != empreinte(p):
        return p
    colonnes = list(p["colonnes"])
    if ligne.get("mouillage"):
        colonnes[0] = (colonnes[0][0], ligne["mouillage"])
    terre = next((i for i, (t, _) in enumerate(colonnes) if i and not TECHNIQUE.search(t)),
                 1 if len(colonnes) > 1 else None)  # guides à deux colonnes « services et vie à terre » : la seconde
    if ligne.get("terre") and terre is not None:
        colonnes[terre] = (colonnes[terre][0], ligne["terre"])
    return {**p, "colonnes": colonnes}


@lru_cache(maxsize=None)
def passages():
    """{clé du lieu : passage des guides}."""
    res = {}
    secteurs = {}
    for chemin in sorted(GUIDES.glob("0[1-5]-*.md")):
        h2 = None
        for s in lire_guide(chemin):
            if s["niveau"] == 2:
                h2 = s
                secteurs[s["titre"]] = {"propres": [], "sous": []}
            if h2:
                secteurs[h2["titre"]]["propres" if s is h2 else "sous"] += [(ligne, s, h2) for ligne in s["lignes"]]
    fiches = {}
    with INDEX_GPS.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            fiches.setdefault(r["secteur"], {}).setdefault(r["fiche"], []).append(r["spot"])
    for secteur, par_fiche in fiches.items():
        s = secteurs.get(secteur, {"propres": [], "sous": []})
        lignes = s["propres"] + s["sous"]
        if len(lignes) != len(par_fiche):
            lignes = s["sous"]  # un tableau de budget en tête de secteur ne décrit pas d'escale
        if len(lignes) != len(par_fiche):
            continue
        for (numero, spots), (ligne, section, h2) in zip(par_fiche.items(), lignes):
            for spot in spots:
                p = passage(ligne, section, h2)
                if len(spots) > 1:  # D138 : à chaque escale ses phrases, le reste est le tronc commun du secteur
                    p["colonnes"], propre = pour_lieu(ligne, spot, spots)
                    p["partage"] = {"cles": [f"{donnees.imp.DATASET}/{numero}/{s}" for s in spots], "propre": propre}
                res[f"{donnees.imp.DATASET}/{numero}/{spot}"] = p
    for chemin in sorted(GUIDES.glob("[gm]*.md")):  # Guadeloupe, Grenadines, Martinique
        h2 = None
        for s in lire_guide(chemin):
            h2 = s if s["niveau"] == 2 or h2 is None else h2
            for ligne in s["lignes"]:
                res.setdefault(f"{donnees.imp.DATASET_GUIDES}/{chemin.name}/{ligne['nom']}", passage(ligne, s, h2))
    for b in donnees.bassin.tous():  # D114 : guides des autres bassins, data/raw/<bassin>/guides/<guide>.md, même format
        if b["cle"] == donnees.B["cle"]:
            continue
        for chemin in sorted((donnees.imp.ROOT / b["sources"]["dossier"] / "guides").glob("*.md")):
            h2 = None
            for s in lire_guide(chemin):
                h2 = s if s["niveau"] == 2 or h2 is None else h2
                for ligne in s["lignes"]:  # clé des lieux : <jeu_guides>/<guide>/<escale> (georef-*.csv, colonne guide)
                    res.setdefault(f"{b['sources']['jeu_guides']}/{chemin.stem}/{ligne['nom']}", passage(ligne, s, h2))
    return res


@lru_cache(maxsize=None)
def archives():
    """({lieu : archive de son groupe}, {archive hors groupe : emprise}) ; une archive en cours d'écriture est ignorée."""
    import page_lieu
    repartition = json.loads(REPARTITION.read_text(encoding="utf-8")) if REPARTITION.exists() else {}
    groupes = set(repartition.values())
    autres = {c.stem: page_lieu.emprise_fond(c.stem) for c in sorted(FONDS.glob("*.pmtiles"))
              if c.stem not in groupes and c.stem != donnees.B["fond"] and not c.stem.startswith("relief-") and c.stat().st_size >= 127}
    # le fond du bassin : celui de l'accueil, trop peu détaillé ; relief-* : les altitudes du cinéma 3D (D086), pas un fond de carte
    return {k: v for k, v in repartition.items() if (FONDS / f"{v}.pmtiles").exists()}, autres


def fond(lieu):
    """L'archive de fond de carte de l'escale : celle de son groupe, sinon une archive hors groupe qui l'entoure largement.

    Une archive de groupe n'a de tuiles détaillées qu'autour des escales de ce groupe.
    """
    repartition, autres = archives()
    if lieu["ext_key"] in repartition:
        return repartition[lieu["ext_key"]]
    for nom, (o, s, e, n) in autres.items():
        if o + 0.05 <= lieu["lon"] <= e - 0.05 and s + 0.05 <= lieu["lat"] <= n - 0.05:
            return nom
    return None


def nom_fiche(d, lieu):
    """Nom de fichier de la fiche, tiré de son chemin : « grenade-carriacou-tyrrel-bay »."""
    return "-".join(d["chemins_lieux"][lieu["ext_key"]].strip("/").split("/")[1:])


def etiquette(lieu):
    """Le genre affiché de l'escale : celui de son repère de carte une fois ses attributs lus (reperes.enregistrer, D115),
    sinon d'après son sous-type."""
    if lieu["type"] == "port_marina" and reperes.connu(lieu):  # un mouillage reste « Mouillage » : ses phrases sont déjà traduites
        return reperes.libelle(lieu)
    if lieu["sous_type"] in ("Marina", "leisure=marina"):
        return "Marina"
    if lieu["sous_type"] == "Champ de bouées":
        return "Champ de bouées"
    return "Mouillage" if lieu["type"] == "mouillage" else "Port"


def couper(texte, longueur):
    if len(texte) <= longueur:
        return texte
    return texte[:longueur - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"


def de(ou):
    """« d’Anguilla », « des Îles Vierges britanniques », « de Carriacou, Grenade »."""
    if ou.startswith(("Îles ", "États-Unis")):
        return f"des {ou}"
    return f"d’{ou}" if ou[:1] in "AEIOUYÉÈÊÎÔ" else f"de {ou}"


def de_zone(zone, ou):
    """« du Kvarner, Croatie », « de la côte sud du Sri Lanka, Sri Lanka » : une zone renommée en nom de navigation (D128)
    prend son article (site/contenu/articles-zones.json) ; les autres gardent de(ou)."""
    import i18n
    article_ = articles_zones().get(zone["ext_key"]) if zone["ext_key"] in i18n.NAVIGATION else None
    if not article_ or not ou.startswith(zone["nom"]):
        return de(ou)
    reste = ou[len(zone["nom"]):]
    for a, b in (("les ", "des "), ("le ", "du "), ("la ", "de la "), ("l’", "de l’")):
        if article_.startswith(a):
            return b + re.sub(r" et (les|le) ", lambda m: " et des " if m.group(1) == "les" else " et du ", article_[len(a):]) + reste
    return de(article_ + reste)  # « Athènes et le golfe Saronique » : pas d'article en tête


@lru_cache(maxsize=None)
def articles_zones():
    return json.loads((Path(__file__).resolve().parent / "contenu/articles-zones.json").read_text(encoding="utf-8"))


def resume(nom, genre, ou, p, de_ou=None):
    """Ce qu'est l'escale et, quand la ligne du guide en réunit plusieurs, laquelle la décrit.

    La première phrase du guide n'est pas reprise : dans une ligne qui couvre plusieurs baies, elle parle souvent d'une autre.
    """
    texte = f"{article(genre)[0].upper()}{article(genre)[1:]} {de_ou or de(ou)}"
    if p and nom.lower() not in p["titre"].lower():
        texte += f", que nos guides traitent avec « {p['titre']} »"
    return texte + "."


def nom_affiche(d, lieu):
    """Le nom court de l'escale, ou son libellé jusqu'au premier « / » quand une autre escale du pays porte le même
    nom court : « Fort-de-France, Étang Z’Abricots » plutôt que trois fiches « Fort-de-France »."""
    court = donnees.nom_court(lieu["nom"])
    pays = d["par_cle"][lieu["zone_key"]]["pays"]
    homonymes = [x for x in d["lieux"] if x["type"] in TYPES and x["lat"] is not None
                 and d["par_cle"][x["zone_key"]]["pays"] == pays and donnees.nom_court(x["nom"]) == court]
    if len(homonymes) < 2:
        return court
    precis = lieu["nom"].split(" / ")[0]
    return precis if precis != court else lieu["nom"]  # « Baie-Mahault / port du bourg » : le « / » sépare déjà les deux


def ou_chercher(zone):
    """Le lieu entre parenthèses dans le titre : on cherche « le marin martinique », pas « côte sud » (D084, Planificateur
    Google Ads) ; une région prend donc le nom de son pays, sauf un État américain, cherché par son nom (« Floride »)."""
    return donnees.imp.PAYS[zone["pays"]] if zone["niveau"] == "region" and zone["pays"] != "US" else zone["nom"]


def construire(d, lieu, voisins, photos, videos=()):
    nom = nom_affiche(d, lieu)
    zone = d["par_cle"][lieu["zone_key"]]
    pays = donnees.imp.PAYS[zone["pays"]]
    ou = pays if zone["niveau"] == "pays" or zone["nom"] == pays else f'{zone["nom"]}, {pays}'  # pas « Anguilla, Anguilla »
    de_ou = de_zone(zone, ou)
    genre = etiquette(lieu)
    source = passages().get(lieu["ext_key"])
    p = reecrit(source, descriptions().get(lieu["ext_key"])) if lieu["type"] == "mouillage" else source
    p = textes_uniques.passage(p)  # D036 : aucun texte des guides publié tel quel
    commun = bool(p and p.get("partage") and not p["partage"]["propre"])  # D138 : un texte de secteur ne présente pas l'escale
    texte_resume = (lieu.get("description")  # rédigée par le fondateur dans l'admin (D015)
                    or (not commun and attributs_mouillage.intro(p, nom)) or resume(nom, genre, ou, p, de_ou))  # le guide dit plus que « un mouillage de »
    entre = ou_chercher(zone) if ou_chercher(zone) != nom else pays  # pas « Sandy Island (Sandy Island) »
    titre = next(t for t in (f"{nom} ({entre}) : {genre.lower()} | Portolea", f"{nom} : {genre.lower()} | Portolea",
                             f"{nom} | Portolea") if len(t) <= 60 or t.endswith(f"{nom} | Portolea"))
    if len(titre) > 60:  # nom trop long même seul : coupé au dernier mot entier
        titre = f"{nom[:60 - len(' … | Portolea')].rsplit(' ', 1)[0]} … | Portolea"
    faq = [{"q": f"Où se trouve {nom} ?",
            "r": f"{nom} est {article(genre)} {de_ou}, par {degres_minutes(lieu['lat'], lieu['lon'])}. "
                 "Ce repère situe l’escale ; ce n’est pas un point d’approche."}]
    if voisins:
        liste = ", ".join(f"{donnees.nom_court(v['nom'])} ({dist})" for v, dist in voisins)
        faq.append({"q": f"Quelles escales sont proches de {nom} ?", "r": f"À moins de 10 milles : {liste}."})
    if lieu["type"] == "mouillage":
        faq = []  # les cinq questions communes d'un mouillage sont posées par page_lieu.faq_mouillage (D024)
    bref = []  # type, zone et coordonnées : déjà en tête
    if voisins:
        bref.append(["Escale la plus proche", f"{donnees.nom_court(voisins[0][0]['nom'])}, {voisins[0][1]}"])
    return {
        "lieu": lieu["ext_key"], "nom": nom, "verifie_le": VERIFIE_LE, "etiquette": genre, "titre_page": titre,
        "description": couper(f"{nom}, {article(genre)} {de_ou} : amarrage, fond, prix et services d’après les guides Portolea, "
                              "vérifiés en 2026.", 155), "description_auto": True, "resume": texte_resume, "photos": photos,
        "regles": [], "arriver": [], "attributs": [], "services": [], "a_terre": [], "a_voir": [], "videos": list(videos),
        "activites": lieu.get("activites") or [],
        "en_bref": bref, "faq": faq, "guide": p, "guide_source": source, "carte": {"fond": fond(lieu), "points": [], "noms": []},
    }


def escales(d, redigees):
    """Les escales placées qui n'ont pas de fiche rédigée, dans l'ordre de leurs chemins."""
    return sorted((l for l in d["lieux"] if l["type"] in TYPES and l["lat"] is not None and l["ext_key"] not in redigees),
                  key=lambda l: d["chemins_lieux"][l["ext_key"]])


def photos_validees():
    return json.loads(PHOTOS_VALIDEES.read_text(encoding="utf-8")) if PHOTOS_VALIDEES.exists() else {}


ID_YOUTUBE = re.compile(r"[A-Za-z0-9_-]{11}")  # la seule forme admise dans href, data-video et aria-labelledby de la page


def videos_validees():
    """{lieu : [vidéo]} ; une vidéo dont l'identifiant n'a pas la forme YouTube est écartée : il vient d'un robot
    (videos-jour.yml) et finit tel quel dans le HTML (audit du 13/12/2026)."""
    if not VIDEOS_VALIDEES.exists():
        return {}
    brut = json.loads(VIDEOS_VALIDEES.read_text(encoding="utf-8"))
    return {lieu: [v for v in videos if ID_YOUTUBE.fullmatch(str(v.get("id", "")))] for lieu, videos in brut.items()}
