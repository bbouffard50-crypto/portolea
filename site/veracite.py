"""Véracité des faits (D148) : la table des sources de chaque fait affiché et son grade, calculés par code, sans LLM.

Usage : python3 site/veracite.py amorcer            réécrit data/review/faits-sources.csv depuis les sources connues
        python3 site/veracite.py mesurer [--json F]  grades de tous les faits affichés (toutes fiches, et Antilles à part)

Un fait = (lieu, champ du référentiel, valeur affichée). Ses sources sont les lignes de `faits-sources.csv` (lieu ; champ ;
valeur ; type ; url ; date ; vu_le ; concorde), une par page ou par témoignage, jamais leur texte. Types, du plus sûr au moins
sûr : O officiel (État, douane, port autonome, préfecture, parc), E exploitant (marina, chantier, bouées, association pro,
registre CSSN), P publication nautique, D données ouvertes (OSM, Wikidata), C communauté (forum, vidéo, annuaire), M membre
Portolea (avis). Ne comptent jamais : la connaissance d'un modèle (ligne sans adresse), le guide Portolea lui-même, et les
sources interdites (Navily, Noonsite, NoForeignLand, Active Captain, Waterway Guide : CLAUDE.md §6).
Grade : A deux sources indépendantes concordantes dont une O/E ; B une seule O/E, ou deux P/D/C/M indépendantes et récentes ;
C une seule P/D/C/M, ou une O/E trop ancienne pour un fait périssable ; X contradiction non résolue (une O/E plus récente
concordante tranche) ; 0 aucune source. Deux pages d'un même domaine valent une source ; pour un fait périssable (prix, horaires,
bouées, clearance, places, VHF…), une source de plus de 24 mois ne compte plus, sauf page O/E revue depuis.
Amorçage : adresses des propositions d'agents (attributs-ia, attributs-ports-ia ; type déduit du domaine, aidé de
sources-reference.csv), adresses entre parenthèses des cellules des guides (pour les champs que la cellule produit), OSM (D),
faits des avis des membres (M). Les lignes d'agent venues d'une source interdite ne donnent aucune source : leur fait tombe en 0 et
l'admin les liste (« Véracité »), elles restent dans les CSV d'agents pour garder la trace de l'origine.
"""
import csv
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path
from urllib.parse import urlsplit

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(ICI))
import referentiel  # noqa: E402

FAITS = RACINE / "data/review/faits-sources.csv"
SOURCES_REFERENCE = RACINE / "data/review/sources-reference.csv"
IA = (RACINE / "data/review/attributs-ia.csv", RACINE / "data/review/attributs-ports-ia.csv")
COLONNES = ("lieu", "champ", "valeur", "type", "url", "date", "vu_le", "concorde")
GRADES = ("A", "B", "C", "X", "0")
FRAICHEUR_MOIS = 24

INTERDITS = ("noonsite.com", "navily.com", "noforeignland.com", "activecaptain.com", "waterwayguide.com", "waterwayguide-data.com")
OUVERTES = ("openstreetmap.org", "wikipedia.org", "wikidata.org", "wikimedia.org", "geonames.org")
EXPLOITANTS = ("thecssn.org", "safetyandsecuritynet.org", "igymarinas.com", "yachtingstmaarten.com", "abyma.ag", "paysdominica.com", "portstmaarten.com",
               "marinaguadeloupe.com", "sudnautique.fr", "portdegustavia.fr", "antiguaslipway.com", "spiceislandmarine.com",
               "clarkescourtmarina.com", "pricklybaymarina.com", "antigua-marina.com", "bahamasmarinas.com", "dockwa.com")
# annuaires et agrégateurs : des pages engendrées pour chaque port du monde, à lire comme une source communautaire (C), jamais E
ANNUAIRES = ("marinelink.com", "marinas.com", "portbooker.com", "harba.co", "navionics.com", "sailingeurope.com")
PUBLICATIONS = ("doyleguides.com", "imray.com", "yachtingworld.com", "sail-world.com", "allatsea.net", "southernboating.com",
                "bateaux.com", "figaronautisme.meteoconsult.fr", "voilesetvoiliers.ouest-france.fr", "cruisingworld.com",
                "theca.org.uk", "oceancruisingclub.org", "worldcruising.com", "dockwalk.com", "tyha.co.uk", "caribbeancompass.com",
                "yachtingmonthly.com", "sailmagazine.com", "boatinternational.com", "superyachttimes.com", "cruisingclub.org",
                "journaldesaintbarth.com")
# genre d'une ligne de sources-reference.csv → type ; None : le domaine décide
GENRE_TYPE = {"port": "E", "plongee": "E", "zmel": "O", "douane": "O", "administration": "O", "prefecture": "O", "reglementation": "O",
              "commune": "O", "parc": "O", "mer": "O", "sante": "O", "document": "O", "meteo": "O", "tourisme": "O", "evenements": "P",
              "web": None, "ile": None}
OFFICIEL = re.compile(r"(\.|^)(gov|gouv|mil)(\.[a-z]{2,3})?$|\.gov\.|\.gouv\.")
EXPLOITANT = re.compile(r"marina|^ports?[-.]|[-.]ports?\.|yacht-?club|boatyard|chantier|capitainerie")

# champs dont la valeur change (prix, horaires, règles, bureaux) : la fraîcheur compte
PERISSABLES = {"prix_montant", "prix_devise", "prix_detail", "prix_unite", "prix_inclus", "bouees", "clearance", "clearance_detail",
               "places", "places_visiteurs", "vhf", "pont", "disponibilite", "statut", "statut_detail", "reservation", "saison_pleine",
               "affluence_periode", "surete_note", "surete", "visiteurs"}
# champs de décision (D148 §3) : publiés selon le grade, jamais en 0
DECISION = {"clearance", "clearance_detail", "profondeur", "tirant_max", "tirant_entree", "tirant_poste", "longueur_max", "statut",
            "statut_detail", "amarrage", "bouees", "nature", "prix_montant", "prix_devise", "prix_detail", "prix_unite", "vhf", "pont",
            "chenal", "places", "places_visiteurs", "maree", "courant", "assechement", "acces_maree", "acces_fenetre", "abri_cyclonique",
            "politique_cyclone", "visiteurs"}
NUMERIQUES = {"profondeur", "tirant_max", "tirant_entree", "tirant_poste", "longueur_max", "places", "places_visiteurs", "prix_montant",
              "amperage", "aeroport_min", "acces_fenetre"}
NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")
# valeurs permises d'un champ à choix (les deux grilles réunies) : une source qui écrit « bouees » pour « bouee » dit la même chose
PERMISES = {}
for _genre in ("mouillage", "port"):
    for _cle, _, _valeurs in referentiel.champs(_genre):
        if _valeurs:
            PERMISES.setdefault(_cle, set()).update(_valeurs)


# ---- Sources : domaine, type, indépendance ----

def domaine(url):
    """Le domaine enregistré d'une adresse, sans « www. » : deux pages du même domaine valent une source."""
    hote = (urlsplit(url).netloc if "//" in url else url).lower().split(":")[0].removeprefix("www.")
    parties = hote.split(".")
    if len(parties) >= 3 and parties[-2] in ("gov", "gouv", "co", "com", "org", "ac", "edu", "net"):
        return ".".join(parties[-3:])
    return ".".join(parties[-2:]) if len(parties) >= 2 else hote


def _dans(hote, liste):
    return any(hote == x or hote.endswith("." + x) for x in liste)


def genres_reference(chemin=SOURCES_REFERENCE):
    """{domaine : genre} des sites de référence (le premier genre vu par domaine, les plus sûrs d'abord)."""
    if not Path(chemin).exists():
        return {}
    ordre = {g: i for i, g in enumerate(("douane", "prefecture", "reglementation", "zmel", "administration", "parc", "mer", "commune",
                                          "port", "plongee", "tourisme", "sante", "document", "meteo", "evenements", "ile", "web"))}
    res = {}
    with open(chemin, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("statut") == "ecarte":
                continue
            d, g = domaine(r["url"]), r["genre"]
            if d not in res or ordre.get(g, 99) < ordre.get(res[d], 99):
                res[d] = g
    return res


def typer(url, genres=None):
    """Le type O/E/P/D/C d'une adresse, None pour une source interdite ou une ligne sans adresse (connaissance du modèle)."""
    if not url or not url.startswith("http"):
        return None
    hote = urlsplit(url).netloc.lower().split(":")[0].removeprefix("www.")
    if _dans(hote, INTERDITS):
        return None
    if _dans(hote, OUVERTES):
        return "D"
    if _dans(hote, ANNUAIRES):
        return "C"
    if _dans(hote, EXPLOITANTS):  # listes tenues à la main d'abord : plus sûres que le genre d'une ligne de sources-reference
        return "E"
    if _dans(hote, PUBLICATIONS):
        return "P"
    t = GENRE_TYPE.get((genres or {}).get(domaine(url), ""))
    if t:
        return t
    if OFFICIEL.search(hote):
        return "O"
    if EXPLOITANT.search(hote):
        return "E"
    return "C"


def independants(lignes):
    """Nombre de sources indépendantes : un domaine = une source ; chaque témoignage de membre (M) compte pour un."""
    cles = set()
    for i, l in enumerate(lignes):
        cles.add(("M", l.get("date"), i) if l["type"] == "M" else domaine(l["url"]) if l.get("url") else ("?", i))
    return len(cles)


# ---- Valeurs : comparaison d'une source à la valeur affichée ----

def _nombres(v):
    return tuple(float(x.replace(",", ".")) for x in NOMBRE.findall(v))


def normaliser(champ, valeur):
    """Forme comparable d'une valeur : nombres pour les champs chiffrés, ensemble pour les champs multiples, texte replié sinon."""
    v = str(valeur or "").strip().lower().replace("–", "-").replace("—", "-")
    v = re.sub(r"\s+", " ", v)
    if champ in NUMERIQUES:
        n = _nombres(v)
        return n or v
    permises = PERMISES.get(champ)
    if champ in referentiel.MULTIPLES:
        return frozenset(_permise(x.strip(), permises) for x in v.split(";") if x.strip())
    return _permise(v, permises)


def _permise(v, permises):
    """La valeur permise que désigne `v` : elle-même, ou son singulier (« bouees » → « bouee »)."""
    if not permises or v in permises:
        return v
    return v[:-1] if v.endswith("s") and v[:-1] in permises else v


def concorde(champ, affichee, source):
    """« oui » quand la source dit la valeur affichée, « non » quand elle la contredit, « » quand les deux textes ne se comparent
    pas (champ libre : une autre formulation n'est pas une contradiction)."""
    a, s = normaliser(champ, affichee), normaliser(champ, source)
    if a == s:
        return "oui"
    chiffres = champ in NUMERIQUES and isinstance(a, tuple) and isinstance(s, tuple) and len(a) <= 2 and len(s) <= 2  # une valeur ou une plage
    if champ in referentiel.TEXTES and not chiffres:
        return ""
    return "non"


# ---- Grade ----

def _concorde(champ, affichee, ligne):
    """Le verdict d'une ligne : celui qu'a noté qui a relu la page (`vu_le` rempli : lot 1 à la main, lot 4 par le modèle), sinon la
    comparaison des valeurs par code ; sur un champ libre, seule une relecture peut dire qu'une page contredit la fiche."""
    if ligne.get("vu_le") and ligne.get("concorde") in ("oui", "non"):
        return ligne["concorde"]
    return concorde(champ, affichee, ligne["valeur"])


def _mois(depuis, aujourdhui):
    """Mois écoulés depuis une date « AAAA-MM » ou « AAAA-MM-JJ » ; None sans date lisible."""
    m = re.match(r"(\d{4})-(\d{2})", depuis or "")
    if not m:
        return None
    return (aujourdhui.year - int(m.group(1))) * 12 + aujourdhui.month - int(m.group(2))


def recente(ligne, aujourdhui):
    """Source de moins de 24 mois (date de la page, ou dernier passage pour une page O/E) ; None sans date."""
    ages = [a for a in (_mois(ligne.get("date"), aujourdhui), _mois(ligne.get("vu_le"), aujourdhui) if ligne["type"] in "OE" else None)
            if a is not None]
    return None if not ages else min(ages) <= FRAICHEUR_MOIS


def grade(champ, affichee, lignes, aujourdhui=None):
    """(grade, détail) d'un fait affiché d'après ses lignes de sources : détail = {concordantes, discordantes, officiel} où
    « officiel » est la valeur de la source O/E la plus récente qui contredit (à prendre pour résoudre un X)."""
    aujourdhui = aujourdhui or date.today()
    lignes = [l for l in lignes if l.get("type") in ("O", "E", "P", "D", "C", "M")]
    perissable = champ in PERISSABLES
    valides, anciennes = [], []
    for l in lignes:
        (anciennes if perissable and recente(l, aujourdhui) is False else valides).append(l)
    conc = [l for l in valides if _concorde(champ, affichee, l) == "oui"]
    disc = [l for l in valides if _concorde(champ, affichee, l) == "non"]
    detail = {"concordantes": len(conc), "discordantes": len(disc), "officiel": None}
    if disc:
        oe_conc = max((l.get("date") or l.get("vu_le") or "" for l in conc if l["type"] in "OE"), default=None)
        oe_disc = [l for l in disc if l["type"] in "OE"]
        plus_recente = max(oe_disc, key=lambda l: l.get("date") or l.get("vu_le") or "", default=None)
        if plus_recente is not None:
            detail["officiel"] = plus_recente["valeur"]
        if oe_conc is None or (plus_recente is not None and (plus_recente.get("date") or plus_recente.get("vu_le") or "") > oe_conc):
            return "X", detail
    if not conc:
        return ("C" if any(_concorde(champ, affichee, l) == "oui" for l in anciennes) else "0"), detail
    n, officielle = independants(conc), any(l["type"] in "OE" for l in conc)
    if officielle:
        return ("A" if n >= 2 else "B"), detail
    if n >= 2 and sum(recente(l, aujourdhui) is True for l in conc) >= 2:
        return "B", detail
    return "C", detail


# ---- Table des faits : lecture, amorçage ----

def lire(chemin=FAITS):
    """{(lieu, champ) : [ligne]} de la table des sources ; {} sans fichier."""
    res = {}
    if not Path(chemin).exists():
        return res
    with open(chemin, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            res.setdefault((r["lieu"], r["champ"]), []).append(r)
    return res


def ecrire(lignes, chemin=FAITS):
    lignes = sorted(lignes, key=lambda l: (l["lieu"], l["champ"], l["type"], l["url"], l["date"]))
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, COLONNES, lineterminator="\n")
        w.writeheader()
        w.writerows({c: l.get(c, "") for c in COLONNES} for l in lignes)


def lignes_agents(chemins=IA, genres=None):
    """(lignes de sources typées, lignes interdites) tirées des propositions d'agents qui citent une adresse ; une proposition
    refusée (relu = non) ne compte pas. Interdites : [{lieu, champ, valeur, domaine}]."""
    genres = genres_reference() if genres is None else genres
    sources, interdites = [], []
    for chemin in chemins:
        if not Path(chemin).exists():
            continue
        with open(chemin, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                url, valeur = (r.get("url") or "").strip(), (r.get("valeur") or "").strip()
                if (r.get("relu") or "").strip() == "non" or not valeur or not url.startswith("http"):
                    continue
                t = typer(url, genres)
                if t is None:
                    interdites.append({"lieu": r["lieu"], "champ": r["champ"], "valeur": valeur, "domaine": domaine(url)})
                    continue
                sources.append({"lieu": r["lieu"], "champ": r["champ"], "valeur": valeur, "type": t, "url": url,
                                "date": (r.get("date") or "").strip(), "vu_le": ""})
    return sources, interdites


URL_GUIDE = re.compile(r"https?://[^\s)\]>]+")


def lignes_guides(passages, types, genres=None):
    """Lignes de sources des adresses citées dans les cellules des guides : une cellule qui cite une page documente les champs
    qu'elle produit à la lecture automatique (`types` : {lieu : mouillage | port_marina})."""
    import attributs_mouillage
    import attributs_port
    genres = genres_reference() if genres is None else genres
    out = []
    for cle, p in passages.items():
        genre = types.get(cle)
        if not genre:
            continue
        for titre, texte in p.get("colonnes", []):
            urls = [u.rstrip(".,;") for u in URL_GUIDE.findall(texte or "")]
            if not urls:
                continue
            cellule = {"titre": p.get("titre", ""), "contexte": p.get("contexte", []), "colonnes": [(titre, texte)]}
            try:
                faits = attributs_mouillage.automatique(cellule) if genre == "mouillage" else attributs_port.selon_guide(cellule, p.get("titre", ""))
            except Exception:  # une cellule seule peut manquer à un lecteur : la page, elle, se construit sur le passage entier
                continue
            for url in urls:
                t = typer(url, genres)
                if t is None:
                    continue
                for champ, valeur in faits.items():
                    if not champ.startswith("_") and valeur:
                        out.append({"lieu": cle, "champ": champ, "valeur": str(valeur), "type": t, "url": url, "date": "", "vu_le": "",
                                    "_guide": True})
    return out


def lignes_osm(d, lieux):
    """Lignes D : ce qu'OpenStreetMap dit d'un port (plan du port) ou d'un mouillage (attributs-web.csv, services à moins de 1,2 km)."""
    import attributs_mouillage
    import attributs_port
    import fiche_auto
    out, osm = [], "https://www.openstreetmap.org/copyright"
    for l in lieux:
        if l["type"] == "port_marina":
            for champ, valeur in attributs_port.selon_osm(attributs_port.plan(fiche_auto.nom_fiche(d, l))).items():
                out.append({"lieu": l["ext_key"], "champ": champ, "valeur": str(valeur), "type": "D", "url": osm, "date": "", "vu_le": ""})
    web, rubriques = attributs_mouillage.web(), attributs_mouillage.web_rubriques()
    for lieu, champs in web.items():
        for champ, valeur in referentiel.depuis_ancien(champs).items():
            if valeur != "-":
                out.append({"lieu": lieu, "champ": champ, "valeur": str(valeur), "type": "D", "url": osm, "date": "", "vu_le": ""})
    for lieu, rub in rubriques.items():
        textes = [v for r in ("services", "terre") for v, _ in rub.get(r, [])]
        for champ, valeur in referentiel.services_du_web(textes).items():
            out.append({"lieu": lieu, "champ": champ, "valeur": str(valeur), "type": "D", "url": osm, "date": "", "vu_le": ""})
    return out


def lignes_membres(avis_par_lieu):
    """Lignes M : un fait constaté par un avis publié (fond, amarrage, trajet en annexe, profondeur, prix par nuit), daté du séjour."""
    out = []
    for lieu, avis in avis_par_lieu.items():
        for a in avis:
            f, quand = a.get("faits") or {}, (a.get("visite") or a.get("cree_le") or "")[:10]
            faits = {}
            for champ in ("fond", "amarrage", "trajet_annexe"):
                v = f.get(champ)
                if v:
                    faits[champ] = ";".join(sorted(v)) if isinstance(v, list) else str(v)
            p = f.get("profondeur_m")
            if isinstance(p, (int, float)) and p > 0:
                faits["profondeur"] = f"{float(p):g}"
            m = f.get("prix_montant")
            if isinstance(m, (int, float)) and f.get("prix_unite") in (None, "nuit"):
                faits["prix_montant"], faits["prix_devise"] = f"{m:g}", f.get("prix_devise") or "EUR"
            for champ, valeur in faits.items():
                out.append({"lieu": lieu, "champ": champ, "valeur": valeur, "type": "M", "url": "", "date": quand, "vu_le": ""})
    return out


def affiches(d, lieux):
    """{lieu : attributs affichés} de chaque escale, comme la page les montre (guides, web, agent, fiche rédigée, fondateur)."""
    import attributs_mouillage
    import attributs_port
    import fiche_auto
    import json
    passages = fiche_auto.passages()
    redigees = {}
    for chemin in sorted((RACINE / "site/contenu/lieux").glob("*.json")):
        fiche = json.loads(chemin.read_text(encoding="utf-8"))
        redigees[fiche["lieu"]] = fiche
    relus = attributs_mouillage.champs_relus_par_lieu()
    res = {}
    for l in lieux:
        cle = l["ext_key"]
        fiche = redigees.get(cle) or {}
        passage = fiche.get("guide_source") or passages.get(cle)
        if l["type"] == "mouillage":
            a = attributs_mouillage.attributs(cle, passage or fiche.get("guide"), redige=fiche.get("criteres"), relus=relus)
        else:
            import donnees
            a = attributs_port.attributs(cle, passage, l, fiche_auto.nom_fiche(d, l), nom=donnees.nom_court(l["nom"]))
        res[cle] = {k: str(v) for k, v in a.items() if not k.startswith("_") and v not in (None, "", "-", False)}
    return res


def amorcer(d, chemin=FAITS):
    """Réécrit la table des sources depuis tout ce qu'on sait ; renvoie (nombre de lignes, lignes interdites). Les lignes déjà
    vérifiées (`vu_le` rempli : page relue par quelqu'un, D148 lot 1, lot 4 à venir) sont gardées telles quelles."""
    import evaluation
    import fiche_auto
    lieux = list(fiche_auto.escales(d, set()))
    genres = genres_reference()
    verifiees = [l for lignes_ in lire(chemin).values() for l in lignes_ if l.get("vu_le")]
    agents, interdites = lignes_agents(genres=genres)
    lignes = agents + lignes_guides(fiche_auto.passages(), {l["ext_key"]: l["type"] for l in lieux}, genres) \
        + lignes_osm(d, lieux) + lignes_membres(evaluation.lire_avis())
    deja = {(l["lieu"], l["champ"], l["url"], l["valeur"]) for l in verifiees}
    lignes = verifiees + [l for l in lignes if (l["lieu"], l["champ"], l["url"], l["valeur"]) not in deja]
    vues = affiches(d, lieux)
    for l in lignes:
        v = vues.get(l["lieu"], {}).get(l["champ"])
        l["concorde"] = concorde(l["champ"], v, l["valeur"]) if v else ""
    # une cellule de guide dont la lecture automatique dit autre chose que la fiche (le fondateur a corrigé la lecture) : sa page
    # ne contredit pas la fiche, c'est la lecture qui était fausse
    lignes = [l for l in lignes if not (l.pop("_guide", False) and l["concorde"] == "non")]
    ecrire(lignes, chemin)
    return len(lignes), interdites


# ---- Mesure : le grade de chaque fait affiché, pour l'admin et le rapport ----

def pays_antilles():
    import bassin
    return {c for b in bassin.tous() if b["slug"]["fr"] == "antilles" for c in b["pays"]}


def _compter(fiches):
    tot = {"fiches": len(fiches), "faits": 0, "grades": Counter(), "decision": Counter(), "x": 0, "zero_decision": 0, "interdites": 0}
    for f in fiches:
        tot["faits"] += f["faits"]
        tot["grades"].update(f["grades"])
        tot["decision"].update(f["decision"])
        tot["x"] += len(f["x"])
        tot["zero_decision"] += len(f["zero_decision"])
        tot["interdites"] += len(f["interdites"])
    tot["grades"], tot["decision"] = {g: tot["grades"][g] for g in GRADES}, {g: tot["decision"][g] for g in GRADES}
    return tot


def calculer(lieux, vues, table, interdites, aujourdhui, pays_de=None, chemins=None, pays_noms=None, antilles=()):
    """Tout ce que l'admin montre : une ligne par fiche (grades, X à arbitrer, faits de décision sans source, valeurs venues de
    sources interdites) et les indicateurs, pour toutes les fiches et pour les Antilles."""
    pays_de, chemins, pays_noms = pays_de or {}, chemins or {}, pays_noms or {}
    par_lieu_interdites = {}
    for i in interdites:
        par_lieu_interdites.setdefault(i["lieu"], []).append(i)
    fiches = []
    for l in lieux:
        cle, a = l["ext_key"], vues.get(l["ext_key"], {})
        grades, decision, x, zero = Counter(), Counter(), [], []
        for champ, valeur in sorted(a.items()):
            lignes = table.get((cle, champ), [])
            g, detail = grade(champ, valeur, lignes, aujourdhui)
            grades[g] += 1
            if champ in DECISION:
                decision[g] += 1
                if g == "0":
                    zero.append(champ)
            if g == "X":
                x.append({"champ": champ, "valeur": valeur, "officiel": detail["officiel"],
                          "sources": [{"type": s["type"], "valeur": s["valeur"], "url": s.get("url", ""), "date": s.get("date", "")}
                                      for s in lignes]})
        mauvaises = [i for i in par_lieu_interdites.get(cle, []) if concorde(i["champ"], a.get(i["champ"]), i["valeur"]) == "oui"]
        pays = pays_de.get(cle, "")
        fiches.append({"k": cle, "nom": l["nom"], "type": l["type"], "pays": pays, "pays_nom": pays_noms.get(pays, pays),
                       "url": chemins.get(cle), "publie": l.get("statut_publication", "publie") == "publie", "antilles": pays in antilles,
                       "faits": sum(grades.values()), "grades": {g: grades[g] for g in GRADES}, "decision": {g: decision[g] for g in GRADES},
                       "x": x, "zero_decision": zero, "interdites": [{"champ": i["champ"], "valeur": i["valeur"], "domaine": i["domaine"]} for i in mauvaises]})
    return {"date": aujourdhui.isoformat(), "indicateurs": _compter(fiches), "antilles": _compter([f for f in fiches if f["antilles"]]),
            "fiches": fiches}


def mesurer(d, aujourdhui=None, chemin=FAITS):
    """Sur les données du site (`d` : donnees.charger()) et la table des sources telle qu'elle est."""
    import fiche_auto
    import import_points_gps as imp
    aujourdhui = aujourdhui or date.today()
    lieux = list(fiche_auto.escales(d, set()))
    _, interdites = lignes_agents(genres=genres_reference())
    pays_de = {l["ext_key"]: d["par_cle"][l["zone_key"]]["pays"] for l in lieux}
    return calculer(lieux, affiches(d, lieux), lire(chemin), interdites, aujourdhui, pays_de, d["chemins_lieux"], imp.PAYS, pays_antilles())


def rapport(res):
    for titre, i in (("Toutes les fiches", res["indicateurs"]), ("Zone pilote", res["antilles"])):
        print(f"{titre} : {i['fiches']} fiches, {i['faits']} faits affichés")
        print("  grades  " + " · ".join(f"{g} {i['grades'][g]}" for g in GRADES))
        print("  décision " + " · ".join(f"{g} {i['decision'][g]}" for g in GRADES))
        print(f"  X à arbitrer {i['x']} · faits de décision sans source {i['zero_decision']} · valeurs issues de sources interdites {i['interdites']}")


def ecrire_json(res, chemin):
    """Le rapport de `mesurer`, compact : servi tel quel par l'admin en ligne (/api/veracite), recalculé chaque nuit par
    surveillance-sources.yml sur la branche `donnees` (veracite/veracite.json), et à chaque déploiement (instantané)."""
    import json
    Path(chemin).write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    import donnees
    d = donnees.charger()
    if "amorcer" in sys.argv:
        n, interdites = amorcer(d)
        print(f"{n} lignes de sources écrites dans {FAITS.relative_to(RACINE)} ; {len(interdites)} propositions d'agents venues de sources interdites, sans source")
    res = mesurer(d)
    rapport(res)
    if "--json" in sys.argv:
        ecrire_json(res, sys.argv[sys.argv.index("--json") + 1])


if __name__ == "__main__":
    main()


# ---- Publication selon le grade (D148 lot 3) : ce que la page montre, ce que le score compte ----

import lecture  # noqa: E402

SOURCES_DIVERGENTES = "Sources divergentes, se renseigner sur place"
# Faits de sécurité jamais retirés par le grade (CLAUDE.md §8-9 : une restriction cachée coûte plus qu'une restriction à confirmer) :
# un statut restrictif, son détail, les bouées, la consigne cyclonique restent affichés « à confirmer ».
SECURITE = {"statut", "statut_detail", "bouees", "politique_cyclone"}
PORT_ENTREE = re.compile(r"port d[’']entrée|clearance sur place|douane sur place|formalités sur place", re.I)


def table():
    """La table des sources, lue une fois tant que le fichier ne change pas."""
    return lecture.une_fois(lire)


def interdites_par_lieu():
    """{lieu : [(champ, valeur)]} des valeurs proposées par un agent depuis une source interdite (lues une fois)."""
    o = {}
    for r in lignes_agents()[1]:
        o.setdefault(r["lieu"], []).append((r["champ"], r["valeur"]))
    return o


def gemini_par_lieu():
    """{lieu : {champ : valeur}} des fichiers Gemini du fondateur (lignes « gemini » des CSV d'agents, D109), lues une fois."""
    o = {}
    for chemin in IA:
        if Path(chemin).exists():
            with open(chemin, newline="", encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r.get("source") == "gemini" and (r.get("relu") or "").strip() != "non" and (r.get("valeur") or "").strip():
                        o.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"].strip()
    return o


def grades_fiche(cle, a, aujourdhui=None, table_=None, interdites=None, gemini=None):
    """{champ : grade} de chaque fait affiché d'une fiche (ses attributs `a`, clés sans « _ »).
    Règle transitoire (fondateur, 29/12, jusqu'au lot 4) : un fait sans aucune source (0) vaut C, le guide et les colonnes du
    fondateur étant une source propre mais unique ; il reste 0 quand il vient d'une source interdite ou d'une proposition
    d'agent non relue (« _web »), sauf si le guide donne la même valeur (« _auto » d'un port, « _guide » d'un mouillage).
    Hors des Antilles, le fichier Gemini du fondateur tient lieu de guide (D109, « à confirmer » le 15/12) : ses faits valent C."""
    table_ = table() if table_ is None else table_
    interdites = lecture.une_fois(interdites_par_lieu, *IA).get(cle, []) if interdites is None else interdites
    gemini = lecture.une_fois(gemini_par_lieu, *IA).get(cle, {}) if gemini is None else gemini
    o = {}
    for k, v in a.items():
        if k.startswith("_") or v in (None, "", "-", False):
            continue
        g = grade(k, str(v), table_.get((cle, k), []), aujourdhui)[0]
        du_guide = k in a.get("_auto", ()) or k in a.get("_guide", ())  # le guide donne aussi cette valeur : source propre
        du_fichier = k in gemini and concorde(k, str(v), gemini[k]) != "non"  # fichier Gemini du fondateur : source propre aussi
        if g == "0" and (k not in a.get("_web", ()) or du_fichier) and (du_guide or not any(c == k and concorde(k, str(v), x) == "oui" for c, x in interdites)):
            g = "C"
        o[k] = g
    return o


def incoherences(a, texte=""):
    """{champ : raison} des faits qu'une fiche contredit elle-même (D148 §3, comptés X) : ancre affichée là où les bouées sont
    obligatoires, clearance « non » quand le texte dit port d'entrée, service « sur place » que le texte nie (« pas de pompe »)."""
    o = {}
    if "ancre" in str(a.get("amarrage", "")).split(";") and a.get("statut") == "bouees":
        o["amarrage"] = "ancre affichée, bouées obligatoires"
    if a.get("clearance") == "non" and PORT_ENTREE.search(texte or ""):
        o["clearance"] = "le texte dit port d'entrée"
    for k, v in referentiel.services_du_texte(texte or "").items():
        if v == "absent" and a.get(k) == "sur_place":
            o[k] = "le texte nie ce service"
    return o


def publier(a, cle=None, texte="", aujourdhui=None, grades=None):
    """Les attributs tels que la page les montre (D148 §3) : A et B tels quels ; C gardé et marqué « à confirmer » (« _web ») et
    compté dans le score avec une confiance plafonnée (« _c », règle transitoire du 29/12) ; un fait de sécurité (SECURITE) jamais retiré ; X d'un fait de décision retiré et marqué « _x » (la page dit « sources divergentes ») ; les autres X et
    tous les 0 retirés. Les ensembles d'origine (« _fondateur », « _auto »…) perdent les champs retirés."""
    if a is None:
        return None
    grades = dict(grades_fiche(cle, a, aujourdhui) if grades is None else grades)
    for k in incoherences(a, texte):
        grades[k] = "X"
    o = dict(a)
    o["_web"], o["_c"], o["_x"], o["_grades"] = set(), set(), set(), grades
    retires = set()
    for k, g in grades.items():
        if g in ("A", "B"):
            continue
        if g == "C":
            o["_web"].add(k)
            o["_c"].add(k)
        elif g == "X" and k in DECISION:
            o["_x"].add(k)
            retires.add(k)
        else:
            retires.add(k)
    for k in retires & SECURITE:  # D148 : la sécurité reste visible, à confirmer
        retires.discard(k)
        o["_x"].discard(k)
        o["_web"].add(k)
        o["_c"].add(k)
    for k in retires:
        o.pop(k, None)
    for ens in ("_fondateur", "_auto", "_avis"):
        if isinstance(o.get(ens), set):
            o[ens] = o[ens] - retires
    return o


def divergent(picto, a, champs_picto):
    """Un picto dont un fait de décision est en X le dit : « Sources divergentes, se renseigner sur place »."""
    cle, icone, libelle, valeur, niveau = picto
    if niveau == "inconnu" and any(c in a.get("_x", ()) for c in champs_picto.get(cle, ())):
        return cle, icone, libelle, SOURCES_DIVERGENTES, "moyen"
    return picto
