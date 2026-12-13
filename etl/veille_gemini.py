"""Veille du calendrier, part LLM (D073, lot 2) : Gemini en palier gratuit, appelé par etl/veille_evenements.py seulement pour
  - lire une page d'agenda changée sans données structurées (éditions datées, sortie JSON contrainte) ;
  - rédiger un événement nouveau (genre, « quand », texte, conseil), jamais deux fois : cache par empreinte de l'entrée.
Le code contrôle chaque réponse : une date doit être écrite dans l'extrait, un texte ne cite ni source ni site et ne recopie
pas la page (aucune suite de SHINGLE mots en commun). Clé : GEMINI_API_KEY (secret du dépôt) ; sans clé, rien n'est appelé.
Cache : data/review/veille-ia.json (versionné : une page déjà lue ne coûte plus rien, même sur GitHub Actions).
"""
import hashlib
import html
import json
import os
import re
import subprocess
import time
import unicodedata
from datetime import date
from pathlib import Path

import bassin  # même dossier (D101)

RACINE = Path(__file__).resolve().parent.parent
CACHE = RACINE / "data/review/veille-ia.json"
MODELE = os.environ.get("GEMINI_MODELE", "gemini-3.5-flash-lite")
VERSION = 1  # à changer avec les consignes : les réponses en cache sont alors redemandées
URL = "https://generativelanguage.googleapis.com/v1beta/models/{}:generateContent"
PAUSE_S = 5  # palier gratuit : quelques requêtes par minute
MAX_APPELS = 30  # par passage
MAX_EXTRAIT = 8000
SHINGLE = 7
INTERDITS = re.compile(r"(?i)\b(selon|source|site|office|www|http|d'après|communiqué|organisateurs? annoncent?)\b")
MOIS = [
    ("january", "jan", "janvier", "janv", "enero", "ene", "januari"), ("february", "feb", "février", "févr", "fevrier", "febrero", "februari"),
    ("march", "mar", "mars", "marzo", "maart"), ("april", "apr", "avril", "avr", "abril"), ("may", "mai", "mayo", "mei"),
    ("june", "jun", "juin", "junio", "juni"), ("july", "jul", "juillet", "juil", "julio", "juli"),
    ("august", "aug", "août", "aout", "agosto", "augustus"), ("september", "sep", "sept", "septembre", "septiembre"),
    ("october", "oct", "octobre", "octubre", "oktober"), ("november", "nov", "novembre", "noviembre"),
    ("december", "dec", "décembre", "déc", "diciembre", "dic"),
]
MOIS_RE = "|".join(sorted({re.escape(m) for ms in MOIS for m in ms}, key=len, reverse=True))


# ---- Code pur ----
def texte_visible(page):
    """Texte d'une page HTML, une ligne par bloc."""
    t = re.sub(r"<(script|style|noscript|svg|head)\b.*?</\1>", " ", page, flags=re.S | re.I)
    t = re.sub(r"(?i)<(br|/p|/li|/h\d|/div|/tr|/td|/section|/article)\b[^>]*>", "\n", t)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return "\n".join(x for x in (re.sub(r"[ \t\xa0]+", " ", ligne).strip() for ligne in t.splitlines()) if x)


def extrait(texte, n=MAX_EXTRAIT):
    """Les lignes qui parlent de dates (année ou mois) et la suivante ; tout le début si la page n'en a presque pas."""
    lignes = texte.splitlines()
    garder = set()
    for i, ligne in enumerate(lignes):
        if re.search(rf"(?i)\b(20\d\d|{MOIS_RE})\b", ligne):
            garder.update((i - 1, i, i + 1))
    out = "\n".join(lignes[i] for i in sorted(garder) if 0 <= i < len(lignes))
    return (out if len(out) >= 200 else texte)[:n]


def autour(texte, nom, n=1500):
    """Le passage de la page autour du nom de l'événement (ou rien)."""
    i = texte.lower().find(nom.lower()[:30])
    return texte[max(0, i - n // 3): i + 2 * n // 3] if i >= 0 else ""


def date_dans_texte(d, texte):
    """La date est-elle écrite dans le texte (ISO, jj/mm, ou jour et mois en lettres, dans une langue de la région) ?"""
    t = texte.lower()
    if d.isoformat() in t or re.search(rf"\b0?{d.day}[/.]0?{d.month}[/.](20)?\d\d\b", t):
        return True
    mois = "|".join(re.escape(m) for m in MOIS[d.month - 1])
    jour = rf"\b0?{d.day}(st|nd|rd|th|er)?\b"
    return bool(re.search(rf"{jour}[^\n]{{0,25}}?\b({mois})\b", t) or re.search(rf"\b({mois})\b\.?[^\n]{{0,25}}?{jour}", t))


def _mots(t):
    t = unicodedata.normalize("NFKD", t).encode("ascii", "ignore").decode().lower()
    return re.findall(r"[a-z0-9]+", t)


def recopie(texte, source):
    """Vrai si le texte reprend SHINGLE mots de suite de la source (contrôle anti-plagiat, CLAUDE.md §6)."""
    a, b = _mots(texte), _mots(source)
    vus = {tuple(b[i:i + SHINGLE]) for i in range(len(b) - SHINGLE + 1)}
    return any(tuple(a[i:i + SHINGLE]) in vus for i in range(len(a) - SHINGLE + 1))


def controle_redaction(r, source, genres):
    """Raison du refus d'une rédaction, ou None."""
    if not r.get("pertinent"):
        return "hors sujet"
    if r.get("genre") not in genres:
        return "genre inconnu"
    for champ, n in (("texte", 320), ("conseil", 220), ("quand", 90)):
        v = (r.get(champ) or "").strip()
        if len(v) > n or (champ != "conseil" and not v):
            return f"{champ} vide ou trop long"
        if champ != "quand" and INTERDITS.search(v):
            return f"{champ} cite une source"
        if champ != "quand" and recopie(v, source):
            return f"{champ} recopie la page"
    return None


# ---- Consignes et schémas ----
SCHEMA_EDITIONS = {"type": "object", "properties": {"editions": {"type": "array", "items": {
    "type": "object", "properties": {
        "nom": {"type": "string"}, "debut": {"type": "string", "description": "AAAA-MM-JJ"},
        "fin": {"type": "string", "description": "AAAA-MM-JJ"}, "statut": {"type": "string", "enum": ["prevue", "annulee", "reportee"]},
        "ville": {"type": "string"}},
    "required": ["nom", "debut", "fin", "statut"]}}}, "required": ["editions"]}


def consigne_extraction(pays, connus, texte, aujourdhui):
    return (f"Extrait d'une page d'agenda officielle ({pays}), lue le {aujourdhui.isoformat()}. Liste les éditions d'événements publics "
            "(régates, courses de bateaux, carnavals, festivals, fêtes de village, fêtes nationales, rendez-vous hebdomadaires) dont "
            "les dates sont écrites dans l'extrait. N'invente rien : pas de date déduite, pas d'année supposée ; ignore une édition "
            "dont le jour, le mois ou l'année manque. Garde le nom tel qu'écrit. Événements déjà connus de ce pays, pour reprendre "
            f"le même nom quand c'est le même : {json.dumps(connus, ensure_ascii=False)}\n\n--- Extrait ---\n{texte}")


def schema_redaction(genres):
    return {"type": "object", "properties": {
        "pertinent": {"type": "boolean", "description": "vrai si l'événement attire du monde dans un bourg ou une baie et intéresse "
                      "un équipage en escale ; faux pour un tournoi sportif terrestre, une conférence, un salon professionnel"},
        "genre": {"type": "string", "enum": sorted(genres)},
        "quand": {"type": "string", "description": "période habituelle en français, sans année (« fin janvier, quatre jours »)"},
        "texte": {"type": "string", "description": "1 ou 2 phrases en français, 300 caractères au plus"},
        "conseil": {"type": "string", "description": "effet pour un équipage au mouillage ou au port, 200 caractères au plus, vide si rien de sûr"},
        "ville": {"type": "string"}}, "required": ["pertinent", "genre", "quand", "texte", "conseil", "ville"]}


def consigne_redaction(c, texte):
    return (f"Tu rédiges pour Portolea, guide nautique {bassin.courant()['complement']['fr']['de']}, la présentation d'un événement nouveau. Écris avec tes mots "
            "à partir des faits ci-dessous : ce qui s'y passe et l'ambiance, sans recopier ni paraphraser la page, sans citer de "
            "source, de site, d'organisateur ni de date précise, sans superlatif publicitaire. N'affirme que ce que les faits disent.\n"
            f"Faits : {json.dumps(c, ensure_ascii=False)}\n\n--- Page ---\n{texte}")


# ---- Appels ----
def appeler(cle, modele, consigne, schema):
    """Réponse JSON de Gemini ; lève RuntimeError (code HTTP) en cas d'échec."""
    corps = {"contents": [{"role": "user", "parts": [{"text": consigne}]}],
             "generationConfig": {"responseMimeType": "application/json", "responseSchema": schema, "temperature": 0,
                                  "maxOutputTokens": 2048}}
    res = subprocess.run(["curl", "-sS", "-m", "90", "-H", "Content-Type: application/json", "-H", f"x-goog-api-key: {cle}",
                          "-w", "\n%{http_code}", "--data-binary", "@-", URL.format(modele)],
                         input=json.dumps(corps), capture_output=True, text=True)
    corps_rep, _, code = res.stdout.rpartition("\n")
    if code.strip() != "200":
        raise RuntimeError(code.strip() or "réseau")
    rep = json.loads(corps_rep)
    return json.loads(rep["candidates"][0]["content"]["parts"][0]["text"])


class Gemini:
    """Appels avec cache, pause et plafond ; `appel` remplaçable dans les tests."""

    def __init__(self, cle, modele=MODELE, cache=CACHE, appel=appeler, pause=PAUSE_S):
        self.cle, self.modele, self.chemin, self.appel, self.pause = cle, modele, Path(cache), appel, pause
        self.cache = json.loads(self.chemin.read_text(encoding="utf-8")) if self.chemin.exists() else {}
        self.appels, self.arret = 0, None

    def _demander(self, genre, consigne, schema):
        cle = hashlib.sha256(f"{VERSION}|{self.modele}|{genre}|{consigne}".encode()).hexdigest()[:24]
        if cle in self.cache:
            return self.cache[cle]["reponse"]
        if self.arret or self.appels >= MAX_APPELS:
            self.arret = self.arret or "plafond d'appels"
            return None
        for essai in (1, 2):
            try:
                self.appels += 1
                rep = self.appel(self.cle, self.modele, consigne, schema)
                time.sleep(self.pause)
                break
            except (RuntimeError, ValueError, KeyError, IndexError) as e:
                if str(e) in ("429", "500", "503") and essai == 1:  # quota ou serveur surchargé : un nouvel essai après une pause
                    time.sleep(self.pause * 8)
                    continue
                self.arret = f"Gemini : {e}"
                return None
        self.cache[cle] = {"genre": genre, "le": date.today().isoformat(), "reponse": rep}
        return rep

    def extraire(self, pays, connus, texte, aujourdhui):
        """Éditions lues par Gemini, chacune gardée seulement si son début est écrit dans l'extrait."""
        ext = extrait(texte)
        rep = self._demander("editions", consigne_extraction(pays, connus, ext, aujourdhui), SCHEMA_EDITIONS)
        if rep is None:
            return None, []
        gardees, ecartees = [], []
        for x in rep.get("editions", []):
            try:
                debut, fin = date.fromisoformat(x["debut"]), date.fromisoformat(x.get("fin") or x["debut"])
            except (KeyError, ValueError):
                continue
            ed = {"nom": x.get("nom", "").strip(), "debut": debut, "fin": max(fin, debut), "lieu": x.get("ville", ""), "ia": True,
                  "statut": "annule" if x.get("statut") in ("annulee", "reportee") else None, "description": autour(texte, x.get("nom", ""))}
            (gardees if ed["nom"] and date_dans_texte(debut, ext) else ecartees).append(ed)
        return gardees, ecartees

    def rediger(self, candidat, texte, genres):
        """{genre, quand, texte, conseil, ville} contrôlés, ou (None, raison)."""
        rep = self._demander("redaction", consigne_redaction(candidat, texte), schema_redaction(genres))
        if rep is None:
            return None, self.arret or "pas de réponse"
        raison = controle_redaction(rep, texte, genres)
        return (None, raison) if raison else (rep, None)

    def enregistrer(self):
        self.chemin.parent.mkdir(parents=True, exist_ok=True)
        self.chemin.write_text(json.dumps(self.cache, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
