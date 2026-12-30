"""Vue « Concurrents et partenaires » de l'admin local (D145) : une ligne par acteur, ce qu'il apporte ou représente, la
dernière action faite et sa date, la prochaine et son statut.

Tout est dans data/campagne/concurrents-partenaires.csv (le dépôt est public : des entreprises seulement, jamais un nom de
personne ni une adresse e-mail). En ligne, partenaires.js du Worker lit le même fichier sur main."""
import csv
import re
from pathlib import Path

FICHIER = Path(__file__).resolve().parent.parent / "data" / "campagne" / "concurrents-partenaires.csv"
COLONNES = ["nom", "type", "site", "apport", "derniere_action", "derniere_date", "prochaine_action", "prochaine_date", "statut"]
TYPES = ("partenaire", "partenaire_potentiel", "concurrent")
STATUTS = ("a_faire", "en_attente", "en_cours", "observe", "clos")
COURRIEL = re.compile(r"[^\s@]+@[^\s@]+\.[a-z]{2,}", re.I)
DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def verifier(lignes):
    """Refuse une colonne, un type, un statut ou une date inconnus, et toute adresse e-mail."""
    for i, l in enumerate(lignes, 2):
        if list(l) != COLONNES or None in l.values():
            raise ValueError(f"concurrents-partenaires.csv ligne {i} : colonnes attendues {', '.join(COLONNES)}.")
        if not l["nom"] or l["type"] not in TYPES or l["statut"] not in STATUTS:
            raise ValueError(f"concurrents-partenaires.csv ligne {i} : nom, type ({', '.join(TYPES)}) ou statut ({', '.join(STATUTS)}).")
        for c in ("derniere_date", "prochaine_date"):
            if l[c] and not DATE.fullmatch(l[c]):
                raise ValueError(f"concurrents-partenaires.csv ligne {i} : {c} au format AAAA-MM-JJ.")
        if l["site"] and not l["site"].startswith("https://"):
            raise ValueError(f"concurrents-partenaires.csv ligne {i} : le site commence par https://.")
        if any(COURRIEL.search(v or "") for v in l.values()):
            raise ValueError(f"concurrents-partenaires.csv ligne {i} : pas d'adresse e-mail dans le dépôt.")
    return lignes


def trier(lignes):
    """Prochaine action datée d'abord (la plus proche en tête), puis partenaires avant concurrents, puis le nom."""
    return sorted(lignes, key=lambda l: (not l["prochaine_date"], l["prochaine_date"], TYPES.index(l["type"]), l["nom"].lower()))


def lire_texte(texte):
    return {"acteurs": trier(verifier(list(csv.DictReader(texte.splitlines()))))}


def lister(fichier=FICHIER):
    """GET /api/partenaires"""
    return lire_texte(Path(fichier).read_text(encoding="utf-8"))
