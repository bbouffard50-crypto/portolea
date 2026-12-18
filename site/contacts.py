"""Canaux VHF, téléphones et horaires cités par les guides, pour les mettre en tête de fiche (D018).

Chaque contact prend pour nom ce qui le précède dans sa proposition (« Appeler la capitainerie sur VHF 09 » →
« Capitainerie ») ; sans nom, il reprend celui du contact qui le précède dans la phrase.
"""
import re

VHF = re.compile(r"VHF\s*(?:canal\s*)?(\d{1,2}(?:A\b)?(?:\s*(?:/|ou|et)\s*\d{1,2}(?:A\b)?)*)")  # « 79A » : canal américain
TEL = re.compile(r"\+\d{1,3}[  .-]?\(?\d{1,4}\)?(?:[  .-]?\(?\d{2,4}\)?){1,4}")  # « +33 4 92 98 70 21 » : chiffre seul après l'indicatif français
# Fin de phrase, sauf après un jour abrégé (« sam. 8 h–12 h »).
PHRASE = re.compile(r"(?<!\blun)(?<!\bmar)(?<!\bmer)(?<!\bjeu)(?<!\bven)(?<!\bsam)(?<!\bdim)[.;]\s")
PROPOSITION = re.compile(r"[,()]|\bet\b")
JOUR = r"(?:tous les jours|lun(?:di)?|mar(?:di)?|mer(?:credi)?|jeu(?:di)?|ven(?:dredi)?|sam(?:edi)?|dim(?:anche)?|fériés)\.?"
HEURE = r"\d{1,2}\s?h(?:\s?\d{2})?"
# « lun–sam 8 h–12 h et 14 h–17 h », « 8 h–17 h 30 tous les jours », « 14 h–17 h en haute saison ».
HORAIRE = re.compile(rf"(?:{JOUR}(?:\s?(?:[–-]|et|,)\s?{JOUR})*\s)?{HEURE}\s?[–-]\s?{HEURE}"
                     rf"(?:\s(?:et|,)\s{HEURE}\s?[–-]\s?{HEURE})*(?:\s(?:tous les jours|en (?:haute |basse )?saison))?", re.I)
# Mots qui entourent le nom sans en faire partie : « appeler la capitainerie sur ».
AVANT = re.compile(r"^(?:(?:appeler|appel|contacter|joindre|réserver|puis|ou|généralement|obligatoire|répond|sur|près de|à|la|le|les|l’|l'|au|aux|du|de la|via)(?:\s+|$))+", re.I)
APRES = re.compile(r"(?:\s+(?:sur|au|à|par|en|via|le|la))+$", re.I)
# Sans nom lisible (trop long, chiffré), le premier mot s'il désigne un guichet : « Station au ponton 3 » → « Station ».
GUICHETS = {"capitainerie", "bureau", "bureaux", "station", "douane", "immigration", "marina", "club", "chantier"}
# Une phrase qui commence par un nom propre suivi de deux-points (précision entre parenthèses admise)
ENTETE = re.compile(r"\s*([A-ZÀ-Ý][\w’'.-]*(?:\s+[\w’'.-]+){0,4}?)\s*(?:\([^)]*\))?\s*:\s")
LIAISONS = {"de", "du", "des", "la", "le", "les", "del", "of", "the", "d’", "d'"}
MAX = 5  # VHF et téléphones ; horaires : trois noms au plus


def _nom(texte):
    texte = APRES.sub("", AVANT.sub("", texte.replace("*", "").strip(" ,:–-"))).strip(" ,:–-")
    if len(texte) < 3 or texte.split()[0].lower() in ("avant", "après", "mouillage", "rive", "dans", "quai", "pas", "fermée", "dès",
                                                       "devis", "informations", "créneaux"):
        return ""  # une circonstance (« avant le chenal dragué »), pas un nom
    if len(texte) > 40 or re.search(r"\d", texte):
        mot = texte.split()[0]
        return mot.capitalize() if mot.lower() in GUICHETS else ""
    return texte[0].upper() + texte[1:]


def _propre(nom):
    """« Port La Royale », « Puerto del Rey » : un nom propre (pas « Quai dans le port ouest » ni « Carburant à l'entrée »)."""
    mots = nom.split()
    return not re.search(r"\d", nom) and all(m[0].isupper() or m.lower() in LIAISONS for m in mots) and mots[0][0].isupper()


def contacts(passage):
    """[(genre, nom, valeur, lien)] : genre « vhf », « tel » ou « horaire », lien tel: pour les téléphones.

    Les horaires d'un même nom dans une phrase n'en font qu'un : « lun–sam 8 h–13 h · dim. et fériés 8 h–13 h »."""
    if not passage:
        return []
    res, horaires, vus = [], [], set()
    for _, texte in passage["colonnes"]:
        dernier, entete = None, ""
        for phrase in PHRASE.split((texte or "").replace("**", "")):
            # « Nanny Cay (côte sud) : … » : les contacts sans nom qui suivent sont ceux de Nanny Cay
            m = ENTETE.match(phrase)
            entete = m.group(1) if m and _propre(m.group(1)) else entete
            trouves = sorted([(m, "vhf") for m in VHF.finditer(phrase)] + [(m, "tel") for m in TEL.finditer(phrase)]
                             + [(m, "horaire") for m in HORAIRE.finditer(phrase)], key=lambda x: x[0].start())
            nom, fin = "", 0
            if any(g != "horaire" for _, g in trouves):
                entete, nom_entete = "", entete  # le groupe de cet en-tête s'arrête à ses VHF et téléphones
            else:
                nom_entete = entete
            for m, genre in trouves:
                avant = PROPOSITION.split(phrase[fin:m.start()])
                # « Station au ponton 3, 8 h–17 h » : la proposition d'avant nomme le guichet
                nom = _nom(avant[-1]) or nom or (len(avant) > 1 and _nom(avant[-2])) or nom_entete
                fin = m.end()
                if genre == "horaire":
                    valeur = re.sub(r"\s+", " ", m.group(0))
                    # « ; dim. et fériés 8 h–13 h » prolonge les horaires qui précèdent
                    if dernier and (dernier[1] == nom or not nom and re.match(JOUR, valeur, re.I)):
                        dernier[2] += " · " + valeur
                    else:
                        dernier = ["horaire", nom, valeur, None]
                        horaires.append(dernier)
                    continue
                if genre == "vhf":
                    valeur, lien = re.sub(r"\s+", " ", m.group(1)), None
                else:
                    valeur = re.sub(r"\s+", " ", m.group(0).replace(" ", " "))
                    lien = "tel:+" + re.sub(r"\D", "", valeur)
                if (genre, valeur) not in vus:
                    vus.add((genre, valeur))
                    res.append((genre, nom, valeur, lien))
    vus = set()
    horaires = [h for h in horaires if h[2] not in vus and not vus.add(h[2])]
    return res[:MAX] + [tuple(h) for h in horaires[:3]]
