"""Sources d'une fiche dans l'admin (D106, D107) : les adresses de data/review/sources-reference.csv du lieu, puis celles
héritées de ses zones et de son pays, avec le dernier passage de la surveillance (branche `donnees`, surveillance/etat.json).
Le fondateur ajoute une adresse (statut « valide », gardé d'un inventaire à l'autre, relue dès le passage suivant de la
surveillance), retire celles des recherches, ou marque une adresse « ecarte » (plus relue). Même logique : cloudflare/sources_lieu.js."""
import csv
import json
import re
import subprocess
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
SOURCES = RACINE / "data/review/sources-reference.csv"
RECHERCHE = RACINE / "data/review/sources-reference-recherche.csv"  # relu par etl/sources_reference.py à chaque inventaire
ETAT_LOCAL = RACINE / "data/raw/surveillance/etat.json"
COLONNES = ["niveau", "cle", "nom", "genre", "url", "origine", "statut", "code", "cite_le_lieu", "vu_le"]
COLONNES_RECHERCHE = ["niveau", "cle", "nom", "genre", "url", "justification", "trouve_le"]
GENRES = ["port", "tourisme", "evenements", "administration", "commune", "parc", "plongee", "mer", "meteo", "douane",
          "document", "zmel", "sante", "prefecture", "ile", "web"]
AJOUTEE = "Ajoutée par le fondateur dans l'admin"
URL = re.compile(r"https?://[^\s\"'<>]+\.[^\s\"'<>]+")
EXTRAIT = 300


def rang(x):
    """Ordre de etl/sources_reference.py : pays, puis îles et zones, puis lieux ; clé, genre, adresse."""
    return (x["niveau"] != "pays", x["niveau"] != "ile", x["cle"], x["genre"], x["url"])


def lire_csv(chemin):
    if not Path(chemin).exists():
        return []
    with open(chemin, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ecrire_csv(chemin, colonnes, lignes):
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=colonnes)
        w.writeheader()
        w.writerows(lignes)


def etat_surveillance():
    """L'état de la surveillance gardé sur la branche `donnees` (tel que ce poste l'a vu au dernier fetch)."""
    r = subprocess.run(["git", "-C", str(RACINE), "show", "origin/donnees:surveillance/etat.json"], capture_output=True)
    if r.returncode == 0:
        return json.loads(r.stdout)
    return json.loads(ETAT_LOCAL.read_text(encoding="utf-8")) if ETAT_LOCAL.exists() else {}


def suivi(etat, url):
    """Dernier passage de la surveillance et dernier changement repéré (60 jours d'extraits au plus)."""
    p = (etat.get("pages") or {}).get(url) or {}
    changements = [c for c in etat.get("changements") or [] if c.get("url") == url]
    dernier = max(changements, key=lambda c: c["date"]) if changements else None
    return {"vu": p.get("vu"), "code": p.get("code"), "prochain": p.get("prochain"), "change": p.get("change"),
            "changement": dernier and {"date": dernier["date"], "extrait": (dernier.get("extraits") or [""])[0][:EXTRAIT]}}


def lire(cles, lignes=None, etat=None):
    """Les adresses des clés données (la fiche, puis ses zones, puis son pays), dans cet ordre."""
    lignes = lire_csv(SOURCES) if lignes is None else lignes
    etat = etat_surveillance() if etat is None else etat
    ordre = {c: i for i, c in enumerate(cles)}
    choisies = sorted((x for x in lignes if x["cle"] in ordre), key=lambda x: (ordre[x["cle"]], x["genre"], x["url"]))
    return [{k: x[k] for k in ("niveau", "cle", "genre", "url", "origine", "statut", "vu_le")} | suivi(etat, x["url"])
            for x in choisies]


def cible(cle, zones, lieux):
    """(niveau, nom) d'une fiche ou d'une zone connue, comme etl/sources_reference.py les écrit."""
    if cle in lieux:
        return "lieu", lieux[cle]["nom"]
    if cle in zones:
        z = zones[cle]
        return ("pays" if z["niveau"] == "pays" else "ile"), z["nom"]
    raise ValueError("Lieu ou zone inconnu.")


def agir(entree, zones, lieux, aujourdhui=None):
    """ajouter | retirer | ne_plus_suivre | suivre une adresse de `cle` ; renvoie les sources des `cles` de la fiche."""
    action, cle, url = entree.get("action"), entree.get("cle") or "", (entree.get("url") or "").strip()
    niveau, nom = cible(cle, zones, lieux)
    if not URL.fullmatch(url) or len(url) > 500:
        raise ValueError("Adresse invalide : elle commence par http:// ou https://.")
    lignes = lire_csv(SOURCES)
    meme = [x for x in lignes if x["cle"] == cle and x["url"].rstrip("/") == url.rstrip("/")]
    if action == "ajouter":
        genre = entree.get("genre")
        if genre not in GENRES:
            raise ValueError("Genre inconnu.")
        if meme:
            raise ValueError("Cette adresse est déjà dans la liste.")
        neuve = {"niveau": niveau, "cle": cle, "nom": nom, "genre": genre, "url": url, "origine": "recherche", "statut": "valide",
                 "code": "", "cite_le_lieu": "", "vu_le": ""}
        i = next((i for i, x in enumerate(lignes) if rang(x) > rang(neuve)), len(lignes))
        lignes.insert(i, neuve)
        recherche = lire_csv(RECHERCHE)
        recherche.append({"niveau": niveau, "cle": cle, "nom": nom, "genre": genre, "url": url, "justification": AJOUTEE,
                          "trouve_le": (aujourdhui or date.today()).isoformat()})
        ecrire_csv(RECHERCHE, COLONNES_RECHERCHE, recherche)
    elif not meme:
        raise ValueError("Adresse absente de la liste.")
    elif action == "retirer":
        if meme[0]["origine"] != "recherche":
            raise ValueError("Adresse trouvée par l'inventaire : elle reviendrait. Choisissez « Ne plus suivre ».")
        lignes = [x for x in lignes if x not in meme]
        recherche = lire_csv(RECHERCHE)
        ecrire_csv(RECHERCHE, COLONNES_RECHERCHE,
                   [x for x in recherche if not (x["cle"] == cle and x["url"].rstrip("/") == url.rstrip("/"))])
    elif action in ("ne_plus_suivre", "suivre"):
        for x in meme:
            x["statut"] = "ecarte" if action == "ne_plus_suivre" else "valide"
    else:
        raise ValueError("Action inconnue.")
    ecrire_csv(SOURCES, COLONNES, lignes)
    return {"sources": lire(entree.get("cles") or [cle], lignes)}
