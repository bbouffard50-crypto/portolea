"""Ce qu'un marin veut savoir d'un mouillage, en un coup d'œil (D016) : amarrage, houle, fond, bateaux, prix, sécurité,
ambiance, affluence, et trois pastilles (nuit, zone réglementée, débarquement en annexe).

Quatre sources, de la plus sûre à la moins sûre (D024) :
  1. data/review/attributs-mouillages.csv, colonnes sans suffixe : la connaissance du fondateur (formulaire de
     etl/attributs_mouillages.py, qui pré-remplit les colonnes « _auto ») ; « - » efface une valeur des sources suivantes ;
  2. la fiche rédigée (site/contenu/lieux/<nom>.json, bloc « criteres », mêmes clés que le CSV) ;
  3. data/review/attributs-web.csv : faits relevés sur des sources ouvertes par etl/completer_web.py, chacun avec sa source,
     son URL et sa date ; la fiche les affiche « à confirmer » tant que le fondateur ne les a pas relus ;
  4. le passage des guides qui décrit l'escale, lu phrase par phrase : un mot-clé compte sauf s'il est nié (« pas de
     bouée ») ; un doute (« éventuelle », « à confirmer ») donne « ? ».
Sécurité, ambiance et affluence ne viennent que du fondateur (puis des avis) : les guides n'en parlent presque pas.
La provenance reste interne (CLAUDE.md §5) : la fiche n'affiche que la valeur.
"""
import csv
import re
from pathlib import Path

ICI = Path(__file__).resolve().parent
CORRECTIONS = ICI.parent / "data/review/attributs-mouillages.csv"
WEB = ICI.parent / "data/review/attributs-web.csv"  # lieu, champ, valeur, source, url, date, relu

# (clé, libellé du formulaire, valeurs permises ; None = texte libre)
CHAMPS = [
    ("amarrage", "Amarrage (ancre, bouee, quai, aussiere ; « ? » après un mode à confirmer)", None),
    ("nuit", "Nuit", ("oui", "non", "?")),
    ("houle", "Houle", ("abrite", "variable", "rouleur")),
    ("houle_de", "Houle venant de (N, NE, E, SE, S, SO, O, NO)", None),
    ("abri_de", "Secteurs abrités (N, NE, E, SE, S, SO, O, NO)", None),
    ("fond", "Fond (sable, herbier, vase, corail, roche, gravier)", None),
    ("profondeur", "Profondeur (m, ex. 3–8)", None),
    ("tirant_max", "Tirant d'eau max (m)", None),
    ("longueur_max", "Longueur max (m)", None),
    ("multicoque", "Catamaran", ("oui", "non", "?")),
    ("prix", "Prix", ("gratuit", "payant")),
    ("prix_detail", "Détail du prix", None),
    ("securite", "Sécurité", ("sur", "vigilance", "risque")),
    ("securite_note", "Note sécurité", None),
    ("ambiance", "Ambiance", ("calme", "anime", "bruyant")),
    ("ambiance_note", "Note ambiance", None),
    ("affluence", "Affluence", ("faible", "moyenne", "forte")),
    ("affluence_periode", "Période de forte affluence", None),
    ("annexe", "Ponton d'annexe", ("oui", "non", "?")),
    ("reglemente", "Zone réglementée", ("oui", "non")),
    ("reglemente_detail", "Restriction (texte)", None),
    ("acces", "Accès", ("facile", "delicat", "?")),
    ("plage", "Plage accessible en annexe", ("oui", "non", "?")),
    ("activites", "Activités (plongee, snorkeling, plage, randonnee, glisse, peche, observation, visite)", None),
]
MODES = {"ancre": "Ancre", "bouee": "Bouée", "quai": "Quai", "aussiere": "Aussière à terre"}
FONDS = {"sable": r"sable", "herbier": r"herbier", "vase": r"vas(e|eux)", "corail": r"corail|coraux|coralli",
         "roche": r"roche|rocheu", "gravier": r"gravier|galet"}
DIRECTIONS = [("NO", r"nord[- ]ouest|\bNO\b|\bNW\b"), ("NE", r"nord[- ]est|\bNE\b"), ("SO", r"sud[- ]ouest|\bSO\b|\bSW\b"),
              ("SE", r"sud[- ]est|\bSE\b"), ("N", r"nord|\bN\b"), ("S", r"sud|\bS\b"), ("O", r"ouest|\bO\b|\bW\b"),
              ("E", r"\best\b|\bE\b|atlantique")]

NEGATION = r"(pas d['’e]|pas de |pas un |aucune? |ni |sans |ne pas (utiliser|prendre|compter sur) )(\w+['’ ]){0,3}"
DOUTE = re.compile(r"éventuel|envisageable|conditionnel|évoqu|confirmer\b|à vérifier|non vérifi|non confirm|peut[- ]être|"
                   r"selon|projet|parfois|privée?s?", re.I)
MOTS = {
    "ancre": r"\bancre|ancrage|anchor",
    "bouee": r"bou[ée]es?|mooring",
    "quai": r"\bà quai|\bquai (sur|et|ou|payant)|quai/ponton|pontons? visiteurs?|\bou (un )?quai\b",  # un quai proposé, pas cité
    "aussiere": r"aussi[èe]re|amarr\w* à terre|cul à (terre|quai)",
}
PAS_QUAI = re.compile(r"ponton (d['’]|pour (l['’])?)annexe|quai (de|des) pêch|quai (des|de la) (navettes?|ferr)|appontement de pêche", re.I)
FERME = re.compile(r"fermée?s?|interdite?s?|hors service", re.I)
NUIT_NON = re.compile(r"pas de nuit|pas (un|une|d['’]e?) ?(\w+ ){0,2}de nuit|de jour (seulement|uniquement)|(arrêt|ancre|halte|escale|"
                      r"bou[ée]es?|stop) de jour|jour uniquement|ni (de )?nuit|aucune nuit", re.I)
NUIT_OUI = re.compile(r"bou[ée]es? de nuit|nuit (possible|autorisée)|pour la nuit|de nuit (possible|autorisé)", re.I)
ROULEUR = re.compile(r"rouleu|exposée?s? (à la houle|au ressac|à la mer)|côte exposée|baie ouverte|mauvaise option si la houle|"
                     r"houle (rentre|entre)|ressac|pas un abri", re.I)
VARIABLE = re.compile(r"houles?\b|\broule(r)?\b|clapot|mer calme|beau temps|temps calme|bonnes conditions|fenêtre", re.I)
ABRITE = re.compile(r"bien abrit|très abrit|abri sûr|bon abri|abrité de|protégée? (de la|des) houle", re.I)
HOULE_DE = re.compile(r"houles? (?:de |du |d['’])((?:nord|sud)(?:[- ](?:est|ouest))?|est|ouest|atlantique|N[OEW]?|S[OEW]?|E|O|W)\b", re.I)
PROFONDEUR = re.compile(r"(\d+(?:[,.]\d+)?)\s?(?:–|-|à)\s?(\d+(?:[,.]\d+)?)\s?m\b|(?:fonds? de|par)\s(\d+(?:[,.]\d+)?)\s?m\b|"
                        r"(\d+(?:[,.]\d+)?)\s?m (?:de fond|d['’]eau)|(?:vers|autour de|environ)\s(\d+(?:[,.]\d+)?)\s?m\b", re.I)
CONTEXTE_PROF = re.compile(r"fond|sable|roche|vase|herbier|profond|indicatif|rapporté|sonde|d['’]eau", re.I)
PAS_PROF = re.compile(r"navire|bateaux? (de|jusqu)|longueur|\blong\b|LOA|tirant|\d\s?t\b|largeur|pieds", re.I)
TIRANT = re.compile(r"(\d+(?:[,.]\d+)?)\s?m (?:de )?tirant d['’]eau|tirant d['’]eau (?:\w+ ){0,3}?(\d+(?:[,.]\d+)?)\s?m\b", re.I)
LONGUEUR = re.compile(r"jusqu['’]à (\d+(?:[,.]\d+)?)\s?m\b|(\d+(?:[,.]\d+)?)\s?m (?:maximum|max\b|de long)|"
                      r"navires? de \d+\s?[–-]\s?(\d+(?:[,.]\d+)?)\s?m\b", re.I)
GRATUIT = re.compile(r"gratuit|aucune redevance|pas de redevance|sans redevance|\bfree\b", re.I)
PAYANT = re.compile(r"\d\s?(€|EUR|USD|US\$|EC\$|XCD|BSD|\$)|(€|US\$|EC\$|\$)\s?\d|payant|redevance|frais de mouillage|"
                    r"droit d['’]ancr|mooring fee|par nuit", re.I)
FORTE = re.compile(r"très fréquent|\bfréquenté|bondé|souvent plein|charters?\b|beaucoup de bateaux|prisé|populaire", re.I)
FAIBLE = re.compile(r"peu fréquent|isolée?|sauvages?", re.I)
ANIME = re.compile(r"navettes?|ferry|ferries|jet[- ]?ski|port de commerce|industriel", re.I)
CALME = re.compile(r"tranquille|paisible", re.I)
BRUYANT = re.compile(r"discoth|boîte de nuit|musique|sound system|party|fête", re.I)
REGLEMENTE = re.compile(r"interdi|(?<!sous )(?<!même )réserve|\bparc\b|périmètre|protégée?\b|ZMO|ZMEL|arrêté|plan de balisage", re.I)
ANNEXE_OUI = re.compile(r"ponton (d['’]|pour (l['’])?)annexes?|dinghy dock|ponton (public|du bourg|municipal)|débarcadère", re.I)
ANNEXE_NON = re.compile(r"débarquement (\w+ ){0,2}(difficile|délicat|impossible)|pas de débarquement|par ressac", re.I)
ACCES_DELICAT = re.compile(r"passe\b|récifs?|hauts?[- ]fonds?|cayes?\b|approche (délicate|difficile|serrée|à faire de jour)|"
                           r"(entrée|accès|approche) de jour|de jour (seulement|uniquement)|non balis|balisage (absent|incertain|à vérifier)|"
                           r"dangereu|roches? affleurant|barre\b", re.I)
ACCES_FACILE = re.compile(r"(approche|accès|entrée) (facile|aisée?|dégagée?|sans difficulté|franche)|baie ouverte et saine|sans danger|"
                          r"bien balisée?|sans obstacle", re.I)
PLAGE_NON = re.compile(r"pas de plage|sans plage|plage (\w+ ){0,2}(privée|interdite|fermée|inaccessible)|"
                       r"débarquement (\w+ ){0,2}(difficile|délicat|impossible|interdit)|pas de débarquement", re.I)
PLAGE_OUI = re.compile(r"plages?\b|débarquement (\w+ ){0,2}(facile|aisé|possible)|débarquer (sur|à) la plage", re.I)
ACTIVITES = {  # clés du catalogue de l'admin (etl/corrections.py) ; cherchées dans tout le passage
    "plongee": r"plongée|plongeurs?|dive\b|diving|club de plongée|épaves?",
    "snorkeling": r"snorkel|\bPMT\b|palmes[- ]masque|tortues?",
    "randonnee": r"randonn|sentiers?|balades?|trace\b|marche (à|jusqu)",
    "glisse": r"kite|planche à voile|windsurf|surf\b|paddle|kayak",
    "peche": r"pêche (à|au|sportive|en mer)|sortie pêche",
    "observation": r"observation|oiseaux|baleines?|dauphins?|iguanes?|mangrove",
    "visite": r"musée|distillerie|\bforts?\b|batterie|habitation|histori|visites?\b|cathédrale|église|ruines?|phare|carnaval",
    "excursion": r"excursions?|sorties? en mer|catamaran de (jour|croisière)|tour de l['’]île|journée en mer|navette (vers|pour) l",
}
ORDRE = {"oui": 2, "non": 2, "?": 1, "": 0}


def nettoyer(texte):
    """Texte d'une cellule de guide, sans liens, gras ni références entre parenthèses."""
    texte = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", texte).replace("**", "")
    texte = re.sub(r"\s+", " ", re.sub(r"\s?\((?:[^()]|\([^)]*\))*\)", "", texte))
    return re.sub(r"\s+([.,])", r"\1", texte).strip()  # « ; » et « : » gardent leur espace française


def phrases(texte):
    return [p.strip() for p in re.split(r"(?<=[.;!?])\s|\s—\s", nettoyer(texte)) if p.strip()]


def colonne_amarrage(passage):
    """La cellule qui décrit l'amarrage : la première colonne du tableau, dans tous les guides."""
    return passage["colonnes"][0][1] if passage and passage["colonnes"] else ""


def nombre(texte):
    return texte.replace(".", ",")


def _mode(phrase, cle):
    motif = MOTS[cle]
    if cle == "quai":
        phrase = PAS_QUAI.sub("", phrase)  # un ponton d'annexe ou un quai de pêche n'est pas un poste
    if not re.search(motif, phrase, re.I):
        return ""
    if re.search(NEGATION + f"({motif})", phrase, re.I) or re.search(f"({motif})\\S*\\s(\\w+ ){{0,3}}(?:{FERME.pattern})", phrase, re.I):
        return "non"
    return "?" if DOUTE.search(phrase) else "oui"


def automatique(passage):
    """{champ : valeur} d'après le passage des guides ; un champ inconnu est absent."""
    if not passage:
        return {}
    amarrage = colonne_amarrage(passage)
    res, modes = {}, {}
    for phrase in phrases(amarrage):
        for cle in MOTS:
            v = _mode(phrase, cle)
            if ORDRE[v] > ORDRE[modes.get(cle, "")] or (v == "oui" and modes.get(cle) == "non"):
                modes[cle] = v
        if NUIT_NON.search(phrase):
            res["nuit"] = "non"
        elif NUIT_OUI.search(phrase) and "nuit" not in res:
            res["nuit"] = "oui"
    liste = [m for m in MOTS if modes.get(m) == "oui"] + [f"{m}?" for m in MOTS if modes.get(m) == "?"]
    if liste:
        res["amarrage"] = ";".join(liste)

    texte = nettoyer(amarrage)
    if ROULEUR.search(texte):
        res["houle"] = "rouleur"
    elif VARIABLE.search(texte):
        res["houle"] = "variable"
    elif ABRITE.search(texte):
        res["houle"] = "abrite"
    sources = [m.group(1) for m in HOULE_DE.finditer(texte)]
    directions = [d for d, motif in DIRECTIONS if any(re.fullmatch(motif, s, re.I) for s in sources)]
    if directions:
        res["houle_de"] = ";".join(directions)

    fonds = [f for f, motif in FONDS.items() if re.search(motif, texte, re.I)]
    if fonds:
        res["fond"] = ";".join(fonds)
    for phrase in phrases(amarrage):
        if PAS_PROF.search(phrase) or not CONTEXTE_PROF.search(phrase):
            continue
        m = PROFONDEUR.search(phrase)
        if m:
            res["profondeur"] = nombre(f"{m.group(1)}–{m.group(2)}" if m.group(1) else (m.group(3) or m.group(4) or m.group(5)))
            break
    m = TIRANT.search(texte)
    if m:
        res["tirant_max"] = nombre(m.group(1) or m.group(2))
    m = LONGUEUR.search(texte)
    if m:
        res["longueur_max"] = nombre(next(g for g in m.groups() if g))

    if GRATUIT.search(texte):
        res["prix"] = "gratuit"
    elif PAYANT.search(texte):
        res["prix"] = "payant"
    elif modes.get("ancre") == "oui" and not modes.get("bouee") and any(
            re.search(r"aucune redevance", " ".join(lignes), re.I) for _, lignes in passage["contexte"]):
        res["prix"] = "gratuit"  # « pour un mouillage sur ancre autorisé, aucune redevance repérée sauf mention »

    if FORTE.search(texte):
        res["affluence"] = "forte"
    elif FAIBLE.search(texte):
        res["affluence"] = "faible"
    if BRUYANT.search(texte):
        res["ambiance"] = "bruyant"
    elif ANIME.search(texte):
        res["ambiance"] = "anime"
    elif CALME.search(texte):
        res["ambiance"] = "calme"
    if REGLEMENTE.search(texte):
        res["reglemente"] = "oui"
        res["reglemente_detail"] = next(p for p in phrases(amarrage) if REGLEMENTE.search(p)).rstrip(" ;.")
    if ANNEXE_NON.search(texte):
        res["annexe"] = "non"
    elif ANNEXE_OUI.search(texte):
        res["annexe"] = "oui"
    if ACCES_DELICAT.search(texte):
        res["acces"] = "delicat"
    elif ACCES_FACILE.search(texte):
        res["acces"] = "facile"
    tout = " ".join(nettoyer(t) for _, t in passage["colonnes"] if t)
    if PLAGE_NON.search(tout):
        res["plage"] = "non"
    elif PLAGE_OUI.search(tout):
        doute = any(DOUTE.search(p) for p in phrases(tout) if PLAGE_OUI.search(p))
        res["plage"] = "?" if doute or res.get("annexe") == "non" else "oui"
    activites = [k for k, motif in ACTIVITES.items() if re.search(motif, tout, re.I)]
    if activites:
        res["activites"] = ";".join(activites)
    return res


def corrections(chemin=CORRECTIONS):
    """{lieu : {champ : valeur}} des colonnes du fondateur remplies."""
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: {k: v.strip() for k, v in r.items() if v and v.strip() and not k.endswith("_auto") and k not in ("lieu", "nom", "zone")}
                for r in csv.DictReader(f)}


def web(chemin=WEB):
    """{lieu : {champ : valeur}} des faits relevés sur le web (etl/completer_web.py) ; une ligne « relu = non » est écartée."""
    if not chemin.exists():
        return {}
    res = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("relu", "").strip() != "non" and r["valeur"].strip() and r["champ"] in {c for c, _, _ in CHAMPS}:
                res.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"].strip()
    return res


def attributs(lieu, passage, fondateur=None, redige=None, faits_web=None):
    """{champ : valeur} : guides, complétés (jamais contredits) par le web, puis fiche rédigée (`redige`), puis fondateur ;
    « - » efface une valeur des sources précédentes. « _web » nomme les champs qui ne tiennent qu'au web : affichés « à confirmer »."""
    res = automatique(passage)
    res["_web"] = set()
    for k, v in (web() if faits_web is None else faits_web).get(lieu, {}).items():
        if k not in res:  # le web complète les guides, il ne les contredit pas
            res[k] = v
            res["_web"].add(k)
    for source in (redige or {}, (corrections() if fondateur is None else fondateur).get(lieu, {})):
        for k, v in source.items():
            res["_web"].discard(k)
            if v == "-":
                res.pop(k, None)
            else:
                res[k] = v
    return res


ROSE = ["N", "NE", "E", "SE", "S", "SO", "O", "NO"]
RUBRIQUES_WEB = ("services", "terre", "voir")  # lignes d'attributs-web.csv qui ne sont pas des critères mais des listes


def tri(secteurs):
    return [s for s in ROSE if s in secteurs]


def web_rubriques(chemin=WEB):
    """{lieu : {rubrique : [(valeur, source)]}} des faits web qui remplissent Services, À terre et À voir (D024)."""
    if not chemin.exists():
        return {}
    res = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["champ"] in RUBRIQUES_WEB and r.get("relu", "").strip() != "non" and r["valeur"].strip():
                res.setdefault(r["lieu"], {}).setdefault(r["champ"], []).append((r["valeur"].strip(), r.get("source", "").strip()))
    return res


def rose_secteurs(a):
    """(secteurs abrités, secteurs rouleurs) pour la rose d'abri : abri_de, et houle_de quand la houle y roule."""
    abrites = set(_liste(a.get("abri_de", "")))
    exposes = set(_liste(a.get("houle_de", ""))) - abrites if a.get("houle") != "abrite" else set()
    return abrites, exposes


def _liste(valeur):
    return [x.strip() for x in valeur.split(";") if x.strip()]


def pictos(a):
    """[(clé, icône, libellé, valeur affichée, niveau)] ; niveau : bon, moyen, mauvais, info ou inconnu."""
    o = []
    modes = _liste(a.get("amarrage", ""))
    surs = [MODES[m] for m in modes if m in MODES]
    doutes = [MODES[m[:-1]] for m in modes if m.endswith("?") and m[:-1] in MODES]
    if surs:
        o.append(("amarrage", "anchor", "Type de mouillage", " · ".join(surs), "info"))
    elif doutes:
        o.append(("amarrage", "anchor", "Type de mouillage", f"{' · '.join(doutes)}, à confirmer", "moyen"))
    else:
        o.append(("amarrage", "anchor", "Type de mouillage", "Aucun poste confirmé", "inconnu"))

    de = ", ".join(_liste(a.get("houle_de", "")))
    houle = {"abrite": ("Abrité de la houle", "bon"),
             "variable": (f"Rouleur par houle de {de}" if de else "Houle possible", "moyen"),
             "rouleur": (f"Rouleur, exposé {'au ' + de if de else 'à la houle'}", "mauvais")}.get(a.get("houle"))
    o.append(("houle", "waves", "Houle", *(houle or ("Non renseigné", "inconnu"))))

    fond = ", ".join(_liste(a.get("fond", ""))).capitalize()
    prof = f'{a["profondeur"]} m' if a.get("profondeur") else ""
    valeur = " · ".join(x for x in (fond, prof) if x)
    o.append(("fond", "ruler", "Type de fond", valeur or "Non renseigné", "info" if valeur else "inconnu"))

    bateaux = []
    if a.get("tirant_max"):
        bateaux.append(f'Tirant d’eau ≤ {a["tirant_max"]} m')
    if a.get("longueur_max"):
        bateaux.append(f'≤ {a["longueur_max"]} m de long')
    if a.get("multicoque") in ("oui", "non"):
        bateaux.append("Catamaran possible" if a["multicoque"] == "oui" else "Pas de catamaran")
    o.append(("bateaux", "sailboat", "Bateaux", " · ".join(bateaux) or "Non renseigné", "info" if bateaux else "inconnu"))

    detail = f' · {a["prix_detail"]}' if a.get("prix_detail") else ""
    prix = {"gratuit": ("Gratuit" + detail, "bon"), "payant": ("Payant" + detail, "info")}.get(a.get("prix"))
    o.append(("prix", "coins", "Prix", *(prix or ("Non renseigné", "inconnu"))))

    for cle, icone, libelle, valeurs in (
            ("securite", "shield-check", "Sécurité", {"sur": ("Aucun incident connu", "bon"), "vigilance": ("Vigilance", "moyen"),
                                                       "risque": ("Incidents signalés", "mauvais")}),
            ("ambiance", "volume-2", "Ambiance", {"calme": ("Calme", "bon"), "anime": ("Animé", "moyen"),
                                                  "bruyant": ("Bruyant", "mauvais")}),
            ("affluence", "users", "Affluence", {"faible": ("Peu de bateaux", "bon"), "moyenne": ("Fréquenté", "moyen"),
                                                 "forte": ("Souvent plein", "mauvais")})):
        valeur, niveau = valeurs.get(a.get(cle), ("Non renseigné", "inconnu"))
        note = a.get(f"{cle}_note") or a.get(f"{cle}_periode")
        o.append((cle, icone, libelle, f"{valeur} · {note}" if note and niveau != "inconnu" else valeur, niveau))
    return [a_confirmer(p, a) for p in o]


# Champs du CSV dont chaque picto est fait.
CHAMPS_PICTO = {"amarrage": ("amarrage",), "houle": ("houle", "houle_de"), "fond": ("fond", "profondeur"),
                "bateaux": ("tirant_max", "longueur_max", "multicoque"), "prix": ("prix", "prix_detail"),
                "securite": ("securite",), "ambiance": ("ambiance",), "affluence": ("affluence",)}


def a_confirmer(picto, a):
    """Un picto dont une valeur ne tient qu'au web (D024) le dit, en orange : le fondateur ne l'a pas relue."""
    cle, icone, libelle, valeur, niveau = picto
    if niveau == "inconnu" or not any(c in a.get("_web", ()) for c in CHAMPS_PICTO[cle]) or valeur.endswith("à confirmer"):
        return picto
    return (cle, icone, libelle, f"{valeur}, à confirmer", "moyen" if niveau in ("bon", "info") else niveau)


def pastilles(a):
    """[(classe n-badge, icône, texte)] : nuit, zone réglementée, débarquement en annexe."""
    o = []
    if a.get("nuit") == "non":
        o.append(("alerte", "sun", "Jour seulement"))
    elif a.get("nuit") == "oui":
        o.append(("succes", "moon", "Nuit possible"))
    if a.get("reglemente") == "oui":
        o.append(("reglement", "shield", "Zone réglementée"))
    if a.get("annexe") == "oui":
        o.append(("succes", "circle-check", "Ponton d’annexe"))
    elif a.get("annexe") == "non":
        o.append(("alerte", "triangle-alert", "Débarquement difficile"))
    return o


def intro(passage, nom="", longueur=240):
    """Les premières phrases de la cellule d'amarrage, pour remplacer « Un mouillage de … » en tête de fiche.

    Quand la ligne décrit plusieurs baies (« Crocus : … Little Bay : … »), l'intro part de celle de la fiche.
    """
    cellule = nettoyer(colonne_amarrage(passage))
    m = re.search(rf"(?:^|[.;]\s){re.escape(nom)}\s?:", cellule, re.I) if nom else None
    if m:
        cellule = cellule[m.start():].lstrip(".; ")
    texte = ""
    for p in phrases(cellule):
        if "navily" in p.lower() or (texte and len(texte) + len(p) + 1 > longueur):
            break  # pas d'avis de concurrent en tête ; la suite d'une phrase sautée n'aurait plus de sens
        texte = f"{texte} {p}".strip()
    if len(texte) > longueur:
        texte = texte[:longueur - 1].rsplit(" ", 1)[0].rstrip(" ,;:") + "…"
    return re.sub(r"\s?;$", ".", texte)
