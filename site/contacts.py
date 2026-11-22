"""Canaux VHF, téléphones et horaires cités par les guides, pour les mettre en tête de fiche (D018).

Chaque contact prend pour nom ce qui le précède dans sa proposition (« Appeler la capitainerie sur VHF 09 » →
« Capitainerie ») ; sans nom, il reprend celui du contact qui le précède dans la phrase.
"""
import re

VHF = re.compile(r"VHF\s*(?:canal\s*)?(\d{1,2}(?:\s*(?:/|ou|et)\s*\d{1,2})*)")
TEL = re.compile(r"\+\d{1,3}(?:[  .-]?\(?\d{2,4}\)?){2,5}")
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


def contacts(passage):
    """[(genre, nom, valeur, lien)] : genre « vhf », « tel » ou « horaire », lien tel: pour les téléphones.

    Les horaires d'un même nom dans une phrase n'en font qu'un : « lun–sam 8 h–13 h · dim. et fériés 8 h–13 h »."""
    if not passage:
        return []
    res, horaires, vus = [], [], set()
    for _, texte in passage["colonnes"]:
        dernier = None
        for phrase in PHRASE.split((texte or "").replace("**", "")):
            trouves = sorted([(m, "vhf") for m in VHF.finditer(phrase)] + [(m, "tel") for m in TEL.finditer(phrase)]
                             + [(m, "horaire") for m in HORAIRE.finditer(phrase)], key=lambda x: x[0].start())
            nom, fin = "", 0
            for m, genre in trouves:
                avant = PROPOSITION.split(phrase[fin:m.start()])
                # « Station au ponton 3, 8 h–17 h » : la proposition d'avant nomme le guichet
                nom = _nom(avant[-1]) or nom or (len(avant) > 1 and _nom(avant[-2])) or ""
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
