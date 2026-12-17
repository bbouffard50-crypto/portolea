"""Surveillance des sites de référence (D107) : repérer, sans LLM, ce qui change sur les pages qui font foi pour une fiche.

Usage : python3 etl/surveillance_sources.py [--max N] [--rapport]
  Relit les adresses vivantes de data/review/sources-reference.csv (D106) qui sont dues, en respectant robots.txt et une
  pause de 2 s entre deux requêtes (veille_evenements.Lecteur). Chaque page est réduite à ses passages de texte ; on garde
  l'empreinte de chacun, jamais le texte. Au passage suivant, un passage nouveau qui parle d'un tarif, d'un horaire, d'une
  fermeture, d'une règle de mouillage, d'une date… est noté comme changement à relire, avec un court extrait.
  Rythme adaptatif : 7 jours après un changement, puis 14, 28 et 56 jours tant que la page ne bouge pas.
  État : data/raw/surveillance/etat.json (gardé sur la branche `donnees` par .github/workflows/surveillance-sources.yml).
  --rapport : les changements à relire des 7 derniers jours, sans rien télécharger.
"""
import csv
import hashlib
import html
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "etl"))

SOURCES = RACINE / "data/review/sources-reference.csv"
DOSSIER = RACINE / "data/raw/surveillance"
ETAT = DOSSIER / "etat.json"
SUIVIS = {"actif", "verifie", "valide", "a_verifier"}  # mort, bloque, ecarte : pas relus
INTERVALLES = (7, 14, 28, 56)  # jours
MAX_PAR_PASSAGE = 250  # ≈ 10 min de lecture polie
PASSAGE_MIN = 25  # caractères : en dessous, un menu ou un bouton, sauf un prix (cellule d'une grille de tarifs)
VERSION = 2  # découpage des pages : à changer avec passages(), une page relue sert alors de nouvelle référence
CONTEXTE = 4  # lignes d'avant jointes à un extrait : « Tarifs 2026 · Cat. 1 : · 10 - 21 pieds · Jour/pied · 0,72€ »
PASSAGES_MAX = 400  # empreintes gardées par page
GARDE_J = 60  # jours de changements gardés dans l'état
EXTRAITS = 3
# Un passage nouveau ne compte que s'il touche ce qu'une fiche affiche ou ce qui fait la sécurité d'une escale.
PERTINENT = re.compile(
    r"tarif|prix|price|rate|fee|redevance|\$|€|ec\$|us\$|horaire|hours|open|ouvert|ferm|clos|interdi|prohib|"
    r"mouillage|anchor|mooring|bou[ée]e|buoy|zmel|arr[êe]t[ée]|regulation|r[èe]glement|permit|clearance|customs|douane|"
    r"sargass|baignade|bathing|water quality|avis|notice|warning|alerte|travaux|works|dredg|draga|closure|"
    r"r[ée]gate|regatta|festival|tour des yoles|\b20[2-3]\d\b|janvier|f[ée]vrier|mars|avril|mai|juin|juillet|ao[uû]t|"
    r"septembre|octobre|novembre|d[ée]cembre|january|february|march|april|may|june|july|august|september|october|"
    r"november|december", re.I)
BRUIT = re.compile(r"^[\d\s:/.,\-–|•©®°%()]+$|cookie|copyright|all rights reserved|tous droits|last update|updated:|"
                   r"derni[èe]re mise à jour|mis à jour le|local time|heure locale|"
                   r"\b\d{1,2}:\d{2}(:\d{2})?\s*(am|pm)?\s*(est|edt|ast|utc|gmt)\b|\bgust(ing|s)?\b|\b\d+(\.\d+)? ?ft seas", re.I)
PRIX = re.compile(r"\d\s*(€|\$|eur\b|usd\b|xcd\b)|(€|\$|ec\$|us\$)\s*\d", re.I)
# Les pages météo changent par nature : seuls les avis et alertes y comptent.
ALERTE = re.compile(r"warning|advisory|watch|alerte|vigilance|avis|hurricane|ouragan|cyclone|tropical storm|tempête", re.I)


def binaire(page):
    return page.startswith("%PDF") or "\x00" in page[:4096] or "\ufffd" in page[:64]


def lignes(page):
    """Toutes les lignes visibles d'une page HTML (une par paragraphe, ligne de liste, cellule ou titre), même courtes."""
    t = re.sub(r"<(script|style|noscript|svg|head|nav|footer)\b.*?</\1>", " ", page, flags=re.S | re.I)
    t = re.sub(r"<(/?(p|li|tr|td|th|h[1-6]|div|section|article|br|dd|dt)\b)[^>]*>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return [x for x in (re.sub(r"\s+", " ", ligne).strip() for ligne in t.split("\n")) if x]


def passages(page):
    """Passages de texte d'une page HTML : ses lignes, sans menus, bruit ni doublons."""
    if binaire(page):
        return [hashlib.sha256(page.encode("utf-8", "ignore")).hexdigest()]  # un document ou une image : il change en bloc
    out, vus = [], set()  # au plus PASSAGES_MAX : les mêmes de part et d'autre de la comparaison
    for ligne in lignes(page):
        if (len(ligne) >= PASSAGE_MIN or PRIX.search(ligne)) and not BRUIT.search(ligne) and ligne not in vus:
            vus.add(ligne)
            out.append(ligne)
    return out[:PASSAGES_MAX]


def empreinte(texte):
    return hashlib.sha256(texte.encode("utf-8")).hexdigest()[:10]


def comparer(anciennes, textes, filtre=PERTINENT):
    """(passages nouveaux et pertinents, nombre de passages nouveaux) entre les empreintes d'avant et les textes d'aujourd'hui."""
    avant = set(anciennes)
    nouveaux = [t for t in textes if empreinte(t) not in avant]
    return [t for t in nouveaux if filtre.search(t)], len(nouveaux)


def avec_contexte(lignes_page, t, n=300):
    """Le passage `t` précédé des CONTEXTE lignes d'avant de la page (un prix seul ne dit pas de quoi il est le prix),
    n caractères au plus."""
    if t not in lignes_page:
        return t[:n]
    i = lignes_page.index(t)
    return " · ".join(lignes_page[max(0, i - CONTEXTE):i + 1])[-n:]


def prochain_intervalle(intervalle, change):
    if change:
        return INTERVALLES[0]
    plus = [i for i in INTERVALLES if i > intervalle]
    return plus[0] if plus else INTERVALLES[-1]


def a_surveiller(lignes):
    """{url : [(niveau, cle, nom, genre)]} des adresses suivies : une page relue une fois même si plusieurs fiches la citent."""
    out = {}
    for x in lignes:
        if x["statut"] in SUIVIS:
            out.setdefault(x["url"], []).append((x["niveau"], x["cle"], x["nom"], x["genre"]))
    return out


def passage(urls, etat, lire, aujourdhui, maximum=MAX_PAR_PASSAGE):
    """Relit les adresses dues ; met l'état à jour ; renvoie les changements pertinents de ce passage.
    `lire(url)` → (code, texte), code 999 si robots.txt refuse."""
    pages = etat.setdefault("pages", {})
    jour = aujourdhui.isoformat()
    dues = sorted((pages.get(u, {}).get("prochain", ""), u) for u in urls if pages.get(u, {}).get("prochain", "") <= jour)
    nouveaux_changements = []
    for _, url in dues[:maximum]:
        p = pages.setdefault(url, {"intervalle": INTERVALLES[0], "echecs": 0})
        code, texte = lire(url)
        p["vu"], p["code"] = jour, code
        if code != 200:
            p["echecs"] = p.get("echecs", 0) + 1
            attente = INTERVALLES[-1] if code == 999 else INTERVALLES[0]  # robots.txt refuse : on ne revient pas vite
            p["prochain"] = (aujourdhui + timedelta(days=attente)).isoformat()
            continue
        p["echecs"] = 0
        textes = passages(texte)
        premiere = "empreintes" not in p or p.get("v") != VERSION
        filtre = ALERTE if all(x[3] == "meteo" for x in urls[url]) else PERTINENT
        pertinents, n = ([], 0) if premiere else comparer(p["empreintes"], textes, filtre)
        change = n > 0
        p["empreintes"], p["v"] = [empreinte(t) for t in textes], VERSION
        p["intervalle"] = prochain_intervalle(p.get("intervalle", INTERVALLES[0]), change)
        p["prochain"] = (aujourdhui + timedelta(days=p["intervalle"])).isoformat()
        if change:
            p["change"] = jour
        if pertinents:
            c = {"date": jour, "url": url, "fiches": [list(x) for x in urls[url]],
                 "extraits": [avec_contexte([] if binaire(texte) else lignes(texte), t) for t in pertinents[:EXTRAITS]], "pertinents": len(pertinents), "nouveaux": n}
            nouveaux_changements.append(c)
    limite = (aujourdhui - timedelta(days=GARDE_J)).isoformat()
    etat["changements"] = [c for c in etat.get("changements", []) if c["date"] >= limite] + nouveaux_changements
    etat["passage"] = {"date": jour, "lues": min(len(dues), maximum), "dues": len(dues), "changements": len(nouveaux_changements)}
    return nouveaux_changements


def recents(etat, aujourdhui, jours=7):
    """Changements à relire des `jours` derniers jours, du plus récent au plus ancien."""
    limite = (aujourdhui - timedelta(days=jours)).isoformat()
    return sorted((c for c in etat.get("changements", []) if c["date"] >= limite), key=lambda c: c["date"], reverse=True)


def lire_etat(chemin=ETAT):
    return json.loads(Path(chemin).read_text(encoding="utf-8")) if Path(chemin).exists() else {}


def ecrire_etat(etat, chemin=ETAT):
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    Path(chemin).write_text(json.dumps(etat, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def main():
    aujourdhui = date.today()
    etat = lire_etat()
    if "--rapport" in sys.argv:
        for c in recents(etat, aujourdhui):
            print(f"{c['date']} · {c['fiches'][0][2]} · {c['url']}\n    " + "\n    ".join(c["extraits"]))
        return
    import veille_evenements
    maximum = int(sys.argv[sys.argv.index("--max") + 1]) if "--max" in sys.argv else MAX_PAR_PASSAGE
    with open(SOURCES, newline="", encoding="utf-8") as f:
        urls = a_surveiller(list(csv.DictReader(f)))
    lecteur = veille_evenements.Lecteur(cache=DOSSIER / "pages")
    changements = passage(urls, etat, lecteur.lire, aujourdhui, maximum)
    ecrire_etat(etat)
    p = etat["passage"]
    print(f"{p['lues']} pages relues sur {p['dues']} dues ({len(urls)} suivies) ; {len(changements)} changements à relire")


if __name__ == "__main__":
    main()
