"""Canaux VHF et téléphones cités par les guides, pour les mettre en tête de fiche (D018).

Chaque contact prend pour nom ce qui le précède dans sa proposition (« Appeler la capitainerie sur VHF 09 » →
« Capitainerie ») ; sans nom, il reprend celui du contact qui le précède dans la phrase.
"""
import re

VHF = re.compile(r"VHF\s*(?:canal\s*)?(\d{1,2}(?:\s*(?:/|ou|et)\s*\d{1,2})*)")
TEL = re.compile(r"\+\d{1,3}(?:[  .-]?\(?\d{2,4}\)?){2,5}")
PHRASE = re.compile(r"[.;:]\s")
PROPOSITION = re.compile(r"[,()]|\bet\b")
# Mots qui entourent le nom sans en faire partie : « appeler la capitainerie sur ».
AVANT = re.compile(r"^(?:(?:appeler|appel|contacter|joindre|réserver|la|le|les|l’|l'|au|aux|du|de la|via)(?:\s+|$))+", re.I)
APRES = re.compile(r"(?:\s+(?:sur|au|à|par|en|via|le|la))+$", re.I)
MAX = 5


def _nom(texte):
    texte = APRES.sub("", AVANT.sub("", texte.replace("*", "").strip(" ,–-"))).strip(" ,–-")
    if not texte or len(texte) > 40 or re.search(r"\d", texte):
        return ""
    return texte[0].upper() + texte[1:]


def contacts(passage):
    """[(genre, nom, valeur, lien)] : genre « vhf » ou « tel », lien tel: pour les téléphones."""
    if not passage:
        return []
    res, vus = [], set()
    for _, texte in passage["colonnes"]:
        for phrase in PHRASE.split(texte or ""):
            trouves = sorted([(m, "vhf") for m in VHF.finditer(phrase)] + [(m, "tel") for m in TEL.finditer(phrase)],
                             key=lambda x: x[0].start())
            nom, fin = "", 0
            for m, genre in trouves:
                avant = PROPOSITION.split(phrase[fin:m.start()])[-1]
                nom = _nom(avant) or nom
                fin = m.end()
                if genre == "vhf":
                    valeur, lien = re.sub(r"\s+", " ", m.group(1)), None
                else:
                    valeur = re.sub(r"\s+", " ", m.group(0).replace(" ", " "))
                    lien = "tel:+" + re.sub(r"\D", "", valeur)
                if (genre, valeur) not in vus:
                    vus.add((genre, valeur))
                    res.append((genre, nom, valeur, lien))
    return res[:MAX]
