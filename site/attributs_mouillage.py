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
import sys
from pathlib import Path

import evaluation  # noqa: E402
import lecture  # noqa: E402  (audit F-P5)
import referentiel  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "etl"))
import bassin  # noqa: E402

ICI = Path(__file__).resolve().parent
CORRECTIONS = ICI.parent / "data/review/attributs-mouillages.csv"
WEB = ICI.parent / "data/review/attributs-web.csv"  # lieu, champ, valeur, source, url, date, relu
IA = ICI.parent / "data/review/attributs-ia.csv"  # + confiance, justification : propositions de l'agent (etl/completer_ia.py, D033)

# (clé, libellé du formulaire, valeurs permises ; None = texte libre)
# Anciens champs (D016 à D028), encore écrits par les guides lus ici et par etl/completer_web.py ; convertis par referentiel.depuis_ancien.
ANCIENS_CHAMPS = ("amarrage", "nuit", "houle", "houle_de", "abri_de", "fond", "profondeur", "tirant_max", "longueur_max", "maree",
                  "prix", "prix_detail", "securite", "securite_note", "ambiance", "ambiance_note", "affluence", "affluence_periode",
                  "annexe", "reglemente", "reglemente_detail", "acces", "plage", "activites", "statut", "tenue", "arrivee_nuit",
                  "nuisances", "eau", "fonds_marins", "paysage")
CHAMPS = referentiel.champs()  # D029 : faits, critères, nuit forcée, services « Autour »
MODES = {"ancre": "Ancre", "bouee": "Bouée", "quai": "Quai", "aussiere": "Aussière à terre"}
FONDS = {"sable": r"sable", "herbier": r"herbier", "vase": r"vas(e|eux)", "corail": r"corail|coraux|coralli",
         "roche": r"\broches?\b|\brocheu|\brocher", "gravier": r"gravier", "galets": r"galets?", "dalle": r"dalles?|platier|plaque rocheuse"}
DIRECTIONS = [("NO", r"nord[- ]ouest|\bNO\b|\bNW\b"), ("NE", r"nord[- ]est|\bNE\b"), ("SO", r"sud[- ]ouest|\bSO\b|\bSW\b"),
              ("SE", r"sud[- ]est|\bSE\b"), ("N", r"nord|\bN\b"), ("S", r"sud|\bS\b"), ("O", r"ouest|\bO\b|\bW\b"),
              ("E", r"\best\b|\bE\b|atlantique")]

NEGATION = r"(pas d['’e]|pas de |pas un |aucune? |ni |sans |ne pas (utiliser|prendre|compter sur) )(\w+['’ /]){0,3}"  # « ni passerelle/ponton »
DOUTE = re.compile(r"éventuel|envisageable|conditionnel|évoqu|confirmer\b|à vérifier|non vérifi|non confirm|peut[- ]être|"
                   r"selon|projet|parfois|privée?s?", re.I)
MOTS = {
    "ancre": r"\bancre|ancrage|anchor",
    "bouee": r"bou[ée]es?|mooring",
    "quai": r"\bà quai|\bquai (sur|et|ou|payant)|quai/ponton|pontons? visiteurs?|\bou (un )?quai\b",  # un quai proposé, pas cité
    "aussiere": r"aussi[èe]re|amarr\w* à terre|cul à (terre|quai)",
}
# Un fond cité pour être évité n'est pas le fond du mouillage : « hors herbiers », « pas dans les herbiers », « sans corail ».
FOND_EVITE = re.compile(r"(\bhors(?: des| les| de la| du)?|\bpas (?:dans|sur) (?:les|des|le|la)|\bpas d['’]|\bpas de|\bni|\bsans|"
                        r"\bévit\w*(?: les| des| le| la)?) (?:" + "|".join(FONDS.values()) + r")\w*(?:/(?:" + "|".join(FONDS.values()) + r")\w*)*", re.I)
PAS_QUAI = re.compile(r"ponton (d['’]|pour (l['’])?)annexe|quai (de|des) pêch|quai (des|de la) (navettes?|ferr)|appontement de pêche", re.I)
FERME = re.compile(r"fermée?s?|interdite?s?|hors service", re.I)
NUIT_NON = re.compile(r"pas de nuit|pas (un|une|d['’]e?) ?(\w+ ){0,2}de nuit|de jour (seulement|uniquement)|(arrêt|ancre|halte|escale|"
                      r"bou[ée]es?|stop) de jour|jour uniquement|ni (de )?nuit|aucune nuit", re.I)
NUIT_OUI = re.compile(r"bou[ée]es? de nuit|nuit (possible|autorisée)|pour la nuit|de nuit (possible|autorisé)", re.I)
RESSAC_PAR_HOULE = r"par (?:la |une )?houles?\b"  # « ressac par houle d’ouest » : par moments, quand cette houle est là
ROULEUR = re.compile(r"rouleu|exposée?s? (à la houle|au ressac|à la mer)|côte exposée|baie ouverte|mauvaise option si la houle|"
                     r"houle (rentre|entre)|ressac(?! " + RESSAC_PAR_HOULE + r")|pas un abri", re.I)
VARIABLE = re.compile(r"houles?\b|\broule(r)?\b|clapot|mer calme|beau temps|temps calme|bonnes conditions|fenêtre|ressac " + RESSAC_PAR_HOULE, re.I)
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
# D028 : mots déclencheurs des sept critères du Portolea score (texte d'amarrage pour statut, tenue, arrivée ; tout le passage sinon)
STATUT_INTERDIT = re.compile(r"mouillage (?:y est |est |strictement |totalement )?interdit|interdiction de mouiller|interdit de mouiller|"
                             r"ancrage interdit|défense de mouiller|mouillage et pêche interdits", re.I)
STATUT_PARTIEL = re.compile(r"\bhors\b|\bsauf\b|en dehors|partiel|une partie|certaines zones|dans (le|la|les) (périmètre|zone|partie|réserve)|"
                            r"autoris|à moins de|à plus de|au[- ]delà|dans un rayon|côté|devant (le|la|les)", re.I)
STATUT_BOUEES = re.compile(r"bou[ée]es? obligatoires?|ancre interdite|mouillage sur ancre interdit|\bZMEL\b|\bZMO\b|"
                           r"(uniquement|seulement|exclusivement) sur bou[ée]e", re.I)
PROJET = re.compile(r"projet|à venir|prévue?s?|futur|devrait|en 20\d\d", re.I)
TENUE_BONNE = re.compile(r"(très |excellente |bonne )tenue|tient bien|tenue (sûre|excellente|parfaite)|bon crochage", re.I)
TENUE_MEDIOCRE = re.compile(r"mauvaise tenue|tenue (médiocre|aléatoire|douteuse|incertaine|difficile|délicate|mauvaise)|dérap|ne tient pas|"
                            r"ancre (chasse|crochète mal)", re.I)
TENUE_MOYENNE = re.compile(r"tenue (moyenne|correcte|variable|inégale)", re.I)
ARRIVEE_NON = re.compile(r"(arriv[ée]e?|approche|entrée|entrer|arriver|accès) (?:\w+ ){0,3}de nuit (?:est |reste )?(déconseill|impossible|à éviter|interdit|dangereu|"
                         r"à proscrire)|(ne pas|jamais|éviter d['’]|pas d['’]) ?(arriver|entrer|approcher|arrivée|approche|entrée) (?:\w+ ){0,2}de nuit|"
                         r"(approche|entrée|arrivée|arriver|entrer) (?:\w+ ){0,2}(uniquement|seulement|impérativement|obligatoirement) de jour|"
                         r"à (faire|négocier|prendre) de jour", re.I)
ARRIVEE_OUI = re.compile(r"(arrivée|approche|entrée|accès) de nuit (possible|facile|aisée|sans (problème|difficulté))|balisée? (de nuit|lumineu)|"
                         r"feux d['’](entrée|alignement)|(possible|accessible|praticable) de nuit", re.I)
NUISANCES_POLLUTION = re.compile(r"pollu|hydrocarbures?|eaux usées|déchets|ordures|décharge|nappe", re.I)
NUISANCES_ODEURS = re.compile(r"odeurs?|station d['’]épuration|sargasses|nauséabond", re.I)
EAU_CLAIRE = re.compile(r"eaux? (claires?|limpides?|cristallines?|turquoises?|transparentes?)|visibilité (de |d['’]environ |dépassant )?\d", re.I)
EAU_TROUBLE = re.compile(r"eaux? (troubles?|sales?|turbides?|vertes?|peu claires?|chargées?|boueuses?)|visibilité (faible|réduite|médiocre|nulle|limitée)|"
                         r"peu de visibilité", re.I)
FONDS_REMARQUABLES = re.compile(r"(snorkeling|fonds|plongée|PMT|récifs?|coraux|corail) (?:\w+ ){0,2}(magnifiques?|superbes?|exceptionnels?|remarquables?|"
                                r"sensationnels?|splendides?|extraordinaires?|réputés?)|(magnifiques?|superbes?|splendides?|beaux|très beaux|plus beaux) "
                                r"(fonds|récifs?|coraux|jardins? de corail)|réserve cousteau|jardin de corail|récif (préservé|vivant)|tombant", re.I)
FONDS_PAUVRES = re.compile(r"peu de poissons|fonds (pauvres?|morts?|sans intérêt|dégradés?|abîmés?)|rien à voir sous l['’]eau|corail (mort|blanchi)|"
                           r"pas grand[- ]chose à voir", re.I)
PAYSAGE_EXCEPTIONNEL = re.compile(r"magnifique|splendide|exceptionnel|spectaculaire|grandiose|carte postale|paradis|sublime|à couper le souffle|"
                                  r"un des plus beaux|parmi les plus beaux|superbe (baie|anse|site|cadre|paysage|plage)", re.I)
PAYSAGE_BEAU = re.compile(r"\bjolie?s?\b|\bbeaux?\b|\bbelles?\b|charmant|pittoresque|cadre agréable|\bsauvage|verdoyant|cocotiers", re.I)
MAREE_NON = re.compile(r"pas de marée|sans marée|marées? (négligeable|faible|insignifiante)|marnage (faible|négligeable)|peu de marée", re.I)
MAREE_OUI = re.compile(r"\bmar[ée]es?\b(?!\s*(?:et|ou)\s+courants?)|marnage|basse mer|pleine mer|à marée (basse|haute)|assèche", re.I)
# D118 : le courant à part de la marée (« courant de marée » est un courant : l'eau se déplace).
COURANT_NON = re.compile(r"(pas de|sans|peu de) courant|courants? (négligeable|faible)s?", re.I)
COURANT_OUI = re.compile(r"\bcourants?\b|\bporte (?:vers|au|à)\b|renverse", re.I)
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


def lecture_guides(passage):
    """{ancien champ : valeur} d'après le passage des guides (D016 à D028) ; un champ inconnu est absent."""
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

    fonds = [f for f, motif in FONDS.items() if re.search(motif, FOND_EVITE.sub("", texte), re.I)]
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
    res.update(criteres_score(texte, tout, res))
    return res


def criteres_score(texte, tout, res):
    """D028 : statut, tenue, arrivée de nuit (texte d'amarrage) ; nuisances, eau, fonds marins, paysage (tout le passage)."""
    o = {}
    interdit = [p for p in phrases(texte) if STATUT_INTERDIT.search(p)]
    if interdit and not any(STATUT_PARTIEL.search(p) for p in interdit):
        o["statut"] = "interdit"
    elif any(STATUT_BOUEES.search(p) and not PROJET.search(p) for p in phrases(texte)):  # un projet de ZMEL n'oblige à rien
        o["statut"] = "bouees"
    elif interdit or res.get("reglemente") == "oui":
        o["statut"] = "restreint"
    if TENUE_MEDIOCRE.search(texte):
        o["tenue"] = "mediocre"
    elif TENUE_BONNE.search(texte):
        o["tenue"] = "bonne"
    elif TENUE_MOYENNE.search(texte):
        o["tenue"] = "moyenne"
    if MAREE_NON.search(texte):
        o["maree"] = "non"
    elif MAREE_OUI.search(re.sub(r"courants? de mar[ée]e", "", texte, flags=re.I)):
        o["maree"] = "oui"
    if COURANT_NON.search(texte):
        o["courant"] = "non"
    elif COURANT_OUI.search(texte):
        o["courant"] = "oui"
    if ARRIVEE_NON.search(texte):
        o["arrivee_nuit"] = "deconseillee"
    elif ARRIVEE_OUI.search(texte):
        o["arrivee_nuit"] = "possible"
    if NUISANCES_POLLUTION.search(tout):
        o["nuisances"] = "pollution"
    elif NUISANCES_ODEURS.search(tout):
        o["nuisances"] = "odeurs"
    if EAU_TROUBLE.search(tout):
        o["eau"] = "trouble"
    elif EAU_CLAIRE.search(tout):
        o["eau"] = "claire"
    if FONDS_PAUVRES.search(tout):
        o["fonds_marins"] = "pauvre"
    elif FONDS_REMARQUABLES.search(tout):
        o["fonds_marins"] = "remarquable"
    elif any(a in _liste(res.get("activites", "")) for a in ("snorkeling", "plongee")):
        o["fonds_marins"] = "correct"
    sans_fonds = FONDS_REMARQUABLES.sub("", tout)
    if PAYSAGE_EXCEPTIONNEL.search(sans_fonds):
        o["paysage"] = "exceptionnel"
    elif PAYSAGE_BEAU.search(sans_fonds):
        o["paysage"] = "beau"
    return o


def automatique(passage):
    """{champ du référentiel : valeur} d'après le passage des guides (D029) : anciens critères convertis, puis faits nouveaux
    (vent irrégulier, abri cyclonique, roulis des sillages, capacité, services « Autour »)."""
    if not passage:
        return {}
    res = referentiel.depuis_ancien(lecture_guides(passage))
    amarrage = nettoyer(colonne_amarrage(passage))
    tout = " ".join(nettoyer(t) for _, t in passage["colonnes"] if t)
    nouveaux = referentiel.faits_du_texte(amarrage, tout)
    if nouveaux.pop("_sillages", None) and "roulis" not in res:
        res["roulis"] = "certaines"
    for k, v in nouveaux.items():
        res.setdefault(k, v)
    if nature_auto(res.get("amarrage")):
        res["nature"] = nature_auto(res.get("amarrage"))
    return res


def nature_auto(amarrage):
    """Type d'installation d'un mouillage d'après son type de mouillage (« ancre;bouee? ») : bouée et ancre, bouée, ancre
    (ou aussière), quai seul ; "" sans mode connu. Les modes « à confirmer » comptent, comme pour le repère de carte."""
    modes = {m.strip("? ") for m in str(amarrage or "").split(";")} - {"", "-"}
    if "bouee" in modes:
        return "ancre_bouee" if "ancre" in modes else "bouee"
    return "ancre" if modes & {"ancre", "aussiere"} else "quai" if "quai" in modes else ""


def corrections(chemin=CORRECTIONS):
    """{lieu : {champ : valeur}} des colonnes du fondateur remplies."""
    if not chemin.exists():
        return {}
    with chemin.open(encoding="utf-8") as f:
        return {r["lieu"]: {k: v.strip() for k, v in r.items() if v and v.strip() and not k.endswith("_auto") and k not in ("lieu", "nom", "zone")}
                for r in csv.DictReader(f)}


NOUVEAUX = {c for c, _, _ in CHAMPS}


def web(chemin=WEB):
    """{lieu : {champ : valeur}} des faits relevés sur le web (etl/completer_web.py) ; une ligne « relu = non » est écartée."""
    if not chemin.exists():
        return {}
    res = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("relu", "").strip() != "non" and r["valeur"].strip() and (r["champ"] in ANCIENS_CHAMPS or r["champ"] in NOUVEAUX):
                res.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"].strip()
    return res


def champs_relus(lieu):
    """Champs du référentiel dont le fait du web ou de l'agent a été relu (relu = oui) pour ce lieu."""
    return champs_relus_par_lieu().get(lieu, set())


def champs_relus_par_lieu():
    """{lieu : champs_relus(lieu)}, les deux CSV lus une fois pour tous les lieux."""
    res = {}
    for chemin in (WEB, IA):
        if not chemin.exists():
            continue
        par_lieu = {}
        with chemin.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                if r.get("relu", "").strip() == "oui":
                    par_lieu.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"]
        for lieu, lignes in par_lieu.items():
            res.setdefault(lieu, set()).update(set(referentiel.depuis_ancien(lignes)) | {c for c in lignes if c in NOUVEAUX})
    return res


def ia(chemin=IA):
    """{lieu : {champ du référentiel : valeur}} des propositions de l'agent (etl/completer_ia.py, D033) ; « relu = non » est
    écartée, une proposition de confiance « faible » attend « relu = oui »."""
    if not chemin.exists():
        return {}
    res = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            relu = r.get("relu", "").strip()
            if relu == "non" or (r.get("confiance", "").strip() == "faible" and relu != "oui"):
                continue
            if r["valeur"].strip() and r["champ"] in NOUVEAUX:
                res.setdefault(r["lieu"], {})[r["champ"]] = r["valeur"].strip()
    return res


def ia_lignes(chemin=IA):
    """{lieu : {champ : ligne du CSV}} de toutes les propositions de l'agent, « faible » et écartées comprises (relecture)."""
    if not chemin.exists():
        return {}
    res = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["valeur"].strip():
                res.setdefault(r["lieu"], {})[r["champ"]] = r
    return res


def attributs(lieu, passage, fondateur=None, redige=None, faits_web=None, rubriques_web=None, faits_ia=None, relus=None):
    """{champ du référentiel : valeur} (D029) : guides, complétés (jamais contredits) par le web, puis par l'agent (`faits_ia`,
    D033, après le web), puis fiche rédigée (`redige`, anciens champs), puis fondateur ; « - » efface. « _web » nomme les champs
    qui ne tiennent qu'au web ou à l'agent (affichés « à confirmer »), « _fondateur » ceux que le fondateur a saisis."""
    res = automatique(passage)
    res["_web"], res["_fondateur"] = set(), set()
    res["_lieu"] = lieu  # pour les avis des membres (evaluation.avis_du_lieu, D042)
    du_web = referentiel.depuis_ancien((lecture.une_fois(web) if faits_web is None else faits_web).get(lieu, {}))
    textes = [v for r in ("services", "terre") for v, _ in (lecture.une_fois(web_rubriques) if rubriques_web is None else rubriques_web).get(lieu, {}).get(r, [])]
    for k, v in referentiel.services_du_web(textes).items():
        du_web.setdefault(k, v)
    for k, v in (lecture.une_fois(ia) if faits_ia is None else faits_ia).get(lieu, {}).items():
        du_web.setdefault(k, v)
    if relus is not None:  # `relus` : champs_relus_par_lieu(), lu une fois pour tous les lieux
        relus = relus.get(lieu, set())
    else:
        relus = lecture.une_fois(champs_relus_par_lieu, WEB, IA).get(lieu, set()) if faits_web is None and faits_ia is None else set()  # D036 : relu = plus « à confirmer »
    for k, v in du_web.items():
        if k not in res and v != "-":  # le web complète les guides, il ne les contredit pas
            res[k] = v
            if k not in relus:
                res["_web"].add(k)
    res["_avis"] = set()  # faits constatés par les membres : remplissent un champ vide, « à confirmer » tant qu'un seul avis le dit
    for k, (v, confirme) in evaluation.faits_avis(evaluation.avis_du_lieu(lieu)).items():
        if k not in res:
            res[k] = v
            res["_avis"].add(k)
            if not confirme:
                res["_web"].add(k)
    fondateur = (lecture.une_fois(corrections) if fondateur is None else fondateur).get(lieu, {})
    for source, marque in ((referentiel.depuis_ancien(redige or {}), False), (fondateur, True)):
        for k, v in source.items():
            res["_web"].discard(k)
            if v == "-":
                res.pop(k, None)
            else:
                res[k] = v
                if marque:
                    res["_fondateur"].add(k)
    res["_avis"] -= res["_fondateur"]
    if "nature" not in res["_fondateur"] and nature_auto(res.get("amarrage")):  # suit le type de mouillage, sauf choix du fondateur
        res["nature"] = nature_auto(res.get("amarrage"))
        res["_web"].discard("nature")
    # D130 (relecture du 18/12) : « Aucune restriction connue » ne peut pas précéder une interdiction dans le détail
    if (res.get("statut") == "autorise" and "statut" not in res["_fondateur"]
            and re.search(r"\binterdit|\bprohib|\bforbidden", res.get("statut_detail", ""), re.I)):
        res["statut"] = "restreint"
    for k in referentiel.TEXTES:  # aucune source citée sur les pages (25/11)
        if res.get(k):
            res[k] = referentiel.sans_source(res[k])
            if not res[k]:
                del res[k]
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
    exposes = set(_liste(a.get("houle_de", ""))) - abrites if a.get("roulis") != "calme" else set()
    return abrites, exposes


def _liste(valeur):
    return [x.strip() for x in valeur.split(";") if x.strip()]


def pictos(a):
    """Les faits du mouillage en bref (D029) : [(clé, icône, libellé, valeur affichée, niveau)] ; niveau info ou inconnu.
    Les critères notés (houle, sûreté, calme, affluence…) sont dans le Portolea score, en étoiles."""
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

    fond = ", ".join(referentiel.LIBELLE_FAIT.get(("fond", f), f) for f in _liste(a.get("fond", ""))).capitalize()
    prof = f'{a["profondeur"]} m' if a.get("profondeur") else ""
    valeur = " · ".join(x for x in (fond, prof) if x)
    o.append(("fond", "ruler", "Type de fond", valeur or "Non renseigné", "info" if valeur else "inconnu"))

    bateaux = []
    if a.get("tirant_max"):
        bateaux.append(f'Tirant d’eau ≤ {a["tirant_max"]} m')
    if a.get("longueur_max"):
        bateaux.append(f'≤ {a["longueur_max"]} m de long')
    if a.get("maree") == "oui":  # marée ou courant négligeable : rien à afficher (fondateur, 25/11)
        bateaux.append("Marée à prendre en compte")
    if a.get("courant") == "oui":
        bateaux.append(f'Courant : {a["courant_detail"]}' if a.get("courant_detail") else "Courant à prendre en compte")
    bateaux += textes_acces(a)
    o.append(("bateaux", "sailboat", "Bateaux", " · ".join(bateaux) or "Non renseigné", "info" if bateaux else "inconnu"))

    capacite = referentiel.LIBELLE_FAIT.get(("capacite", a.get("capacite", "")), "")
    o.append(("capacite", "users", "Capacité", capacite or "Non renseigné", "info" if capacite else "inconnu"))

    montant, devise = str(a.get("prix_montant", "")), referentiel.LIBELLE_FAIT.get(("prix_devise", a.get("prix_devise", "")), "")
    if a.get("prix_detail"):
        prix = a["prix_detail"]
    elif montant in ("0", "0.0", "0,0"):
        prix = "Gratuit"
    elif montant:
        prix = f"{montant} {devise or '€'} par nuit"
    else:
        prix = ""
    o.append(("prix", "coins", "Prix", prix or "Non renseigné", "info" if prix else "inconnu"))
    import veracite  # D148 : un fait de décision aux sources divergentes
    return [veracite.divergent(a_confirmer(p, a), a, CHAMPS_PICTO) for p in o]


def textes_acces(a):
    """D118 : assèchement et accès selon la marée, en clair (« Seuil : accès de PM − 2 h à PM + 2 h »)."""
    o = []
    if a.get("assechement") in ("oui", "partiel"):
        o.append("Assèche à basse mer" if a["assechement"] == "oui" else "Assèche en partie à basse mer")
    if a.get("acces_maree") in ("seuil", "ecluse"):
        h = fenetre_acces(a)
        fenetre = f" : accès de PM − {_heures(h)} à PM + {_heures(h)}" if h else ""
        o.append(("Seuil" if a["acces_maree"] == "seuil" else "Écluse") + fenetre if fenetre else
                 ("Seuil ou barre à l’entrée" if a["acces_maree"] == "seuil" else "Écluse ou porte liée à la marée"))
    if a.get("acces_detail"):
        o.append(a["acces_detail"].strip().rstrip("."))
    return o


def fenetre_acces(a):
    """Heures d'accès de part et d'autre de la pleine mer (float), ou None."""
    try:
        h = float(str(a.get("acces_fenetre", "")).replace(",", ".").strip())
    except ValueError:
        return None
    return h if 0 < h < 6.2 else None


def _heures(h):
    """1.5 → « 1 h 30 », 2 → « 2 h »."""
    m = round(h * 60)
    return f"{m // 60} h {m % 60:02d}" if m % 60 else f"{m // 60} h"


ACCES = ("assechement", "acces_maree", "acces_fenetre", "acces_detail")

# Champs du CSV dont chaque picto est fait.
CHAMPS_PICTO = {"amarrage": ("amarrage",), "fond": ("fond", "profondeur"), "bateaux": ("tirant_max", "longueur_max", "maree", "courant") + ACCES,
                "capacite": ("capacite",), "prix": ("prix_montant", "prix_devise", "prix_detail")}


def a_confirmer(picto, a):
    """Un picto dont une valeur ne tient qu'au web (D024) le dit, en orange : le fondateur ne l'a pas relue."""
    cle, icone, libelle, valeur, niveau = picto
    champs = [c for c in CHAMPS_PICTO[cle] if (c not in ("maree", "courant") or a.get(c) == "oui")
              and not (c in ("assechement", "acces_maree") and a.get(c) == "non")]  # négligeable : pas affiché
    if niveau == "inconnu" or not any(c in a.get("_web", ()) for c in champs) or valeur.endswith("à confirmer"):
        return picto
    return (cle, icone, libelle, f"{valeur}, à confirmer", "moyen" if niveau in ("bon", "info") else niveau)


def pastilles(a):
    """[(classe n-badge, icône, texte)] avant la note (D029) : statut, nuit (synthèse), abri cyclonique, clearance."""
    o = []
    statut = a.get("statut")
    if statut == "interdit":
        o.append(("danger", "triangle-alert", "Mouillage interdit"))
    elif statut == "bouees":
        o.append(("reglement", "shield", "Bouées obligatoires"))
    elif statut == "restreint":
        o.append(("reglement", "shield", "Zone réglementée"))
    nuit = evaluation.nuit(a)
    if nuit == "agreable":
        o.append(("succes", "moon", "Nuit agréable"))
    elif nuit == "calme":
        o.append(("alerte", "moon", "Nuit par temps calme"))
    elif nuit == "jour":
        o.append(("alerte", "sun", "Mouillage de jour"))
    if a.get("abri_cyclonique") == "oui":
        o.append(("succes", "wind", bassin.courant()["textes"]["abri_tempete"]))
    elif a.get("abri_cyclonique") == "reglemente":
        o.append(("reglement", "wind", bassin.courant()["textes"]["abri_tempete_reglemente"]))
    if a.get("clearance") == "oui":
        o.append(("reglement", "stamp", "Clearance sur place"))
    return o


def intro(passage, nom="", longueur=240):
    """Les premières phrases de la cellule d'amarrage, pour remplacer « Un mouillage de … » en tête de fiche.

    Quand la ligne décrit plusieurs baies (« Crocus : … Little Bay : … »), l'intro part de celle de la fiche.
    """
    cellule = nettoyer(colonne_amarrage(passage))
    court = re.sub(r" (?:Bay|Harbou?r|Cove|Bight|Lagoon|Anse|Baie)$", "", nom)  # « Morne Rouge Bay » : le guide dit « Morne Rouge »
    m = None
    for c in dict.fromkeys((nom, court)) if nom else ():  # « Crocus : … », sinon une phrase qui s'ouvre sur le nom (texte réécrit, 23/12)
        m = re.search(rf"(?:^|[.;]\s){re.escape(c)}\s?:", cellule, re.I) or re.search(rf"(?:^|[.;!?]\s){re.escape(c)}\b", cellule)
        if m:
            break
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
