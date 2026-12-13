"""Veille hebdomadaire du calendrier événementiel (D039, D073) : data/review/evenements.csv tenu à jour sans LLM.

Usage : python3 etl/veille_evenements.py              passage de la semaine (lancé par etl/lancer.py ou GitHub Actions)
        python3 etl/veille_evenements.py --amorcer    registre des sources tiré des URL du calendrier (lignes existantes gardées)
        options : --essai (n'écrit pas le calendrier, affiche les changements), --hors-ligne (relit le cache des pages)

Registre : data/review/sources-evenements.csv, une ligne par page suivie (office de tourisme, agenda d'île, organisateur) ;
`format` : page (HTML : Event schema.org et fichiers .ics liés y sont lus), tribe (API de The Events Calendar), ics ;
`suivi = non` pour un article de presse daté, qui ne changera plus. Chaque passage, par code seulement :
  1. télécharge chaque source suivie (curl, robots.txt respecté, une requête toutes les PAUSE_S secondes) ;
  2. lit les éditions publiées sous forme structurée et les rapproche des événements connus du même pays (nom, mois) :
     une édition à venir devient `prochaine` ; une édition annulée est signalée et sa date retirée ;
  3. empreinte du texte visible : une page changée sans données structurées attend la lecture du lot 2 (`a_lire`) ;
  4. une `prochaine` passée ou vide se recalcule par règle quand « quand » fixe la date (29 juin, dernier dimanche d'octobre,
     lundi de Pâques…), sinon une date passée est retirée ;
  5. une édition structurée inconnue devient un candidat (nouvel événement, rédigé au lot 2), une source injoignable deux
     passages de suite un signalement.
État : data/review/veille-evenements.json (empreintes, candidats, signalements, bilan du passage), lu par l'admin.
Publication automatique (décision du fondateur du 27/11/2026) : la date lue sur la source officielle remplace l'ancienne.
"""
import csv
import hashlib
import html
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from datetime import date, datetime, timedelta
from difflib import SequenceMatcher
from pathlib import Path
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import calendrier  # noqa: E402
import evenements  # noqa: E402
import veille_gemini  # noqa: E402
from composants import milles  # noqa: E402

REGISTRE = RACINE / "data/review/sources-evenements.csv"
ETAT = RACINE / "data/review/veille-evenements.json"
CACHE = RACINE / "data/raw/veille-evenements"
COLONNES = ["id", "zone", "url", "format", "suivi", "note"]
USER_AGENT = "portolea-etl/0.1 (guide nautique Portolea ; calendrier des escales)"
PAUSE_S = 2
MAX_ICS = 30  # fichiers .ics lus par page
ECHECS_SIGNAL = 2
DECALAGE_H = -calendrier.donnees.B["decalage_utc_h"]  # heure locale du bassin (D101) pour dater un instant UTC
SEUIL_NOM = 0.85
ECART_J = 7  # une édition annoncée que la source déplace de plus d'une semaine est signalée

# Presse et blogs : un article daté ne bouge plus, inutile de le relire chaque semaine
PRESSE = {"rci.fm", "la1ere.franceinfo.fr", "www.routard.com", "wicnews.com", "thevoiceslu.com", "nowgrenada.com",
          "www.officeholidays.com", "www.cityzeum.com", "figaronautisme.meteoconsult.fr", "lapatilla.com", "www.stvincenttimes.com",
          "www.searchlight.vc", "caribbeansphere.com", "www.guidetocaribbeanvacations.com", "www.allatsea.net", "caribbean-sailing.com"}
# Agendas officiels lisibles sans LLM, ajoutés au registre en plus des pages du calendrier
AGENDAS = [
    {"zone": "GD", "url": "https://www.puregrenada.com/wp-json/tribe/events/v1/events", "format": "tribe",
     "note": "agenda de l'office de tourisme (Grenada Tourism Authority)"},
]
GENERIQUES = {"festival", "fest", "annual", "the", "of", "and", "de", "la", "le", "les", "du", "des", "d", "l", "et", "edition"}
EXCLUS = (r"environ", r"\bou\b", r"parfois", r"autour", r"variable", r"selon", r"années", r"tous les",
          r"première édition", r"\bjours\b", r"semaine")
MOIS_RE = "|".join(evenements.MOIS)
ORDINAUX = {"premier": 1, "1er": 1, "deuxième": 2, "troisième": 3, "quatrième": 4, "dernier": -1}
JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
# Décalages par rapport au dimanche de Pâques (début, fin), du plus long au plus court
PAQUES = [
    (r"du dimanche gras au mercredi des cendres", (-49, -46)),
    (r"(nuit du )?lundi (et|au) mardi gras", (-48, -47)),
    (r"(le )?dimanche gras", (-49, -49)),
    (r"week-end de pâques, du jeudi saint au lundi", (-3, 1)),
    (r"(week-end de pâques, )?du vendredi saint au lundi( de pâques)?", (-2, 1)),
    (r"lundi de pâques", (1, 1)),
    (r"mardi de pâques", (2, 2)),
    (r"week-end de la pentecôte", (48, 50)),
]


# ---- Dates, code pur ----
def paques(annee):
    """Dimanche de Pâques (calendrier grégorien, algorithme de Meeus)."""
    a, b, c = annee % 19, annee // 100, annee % 100
    d, e = b // 4, b % 4
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    mois = (h + l - 7 * m + 114) // 31
    return date(annee, mois, (h + l - 7 * m + 114) % 31 + 1)


def _nieme(annee, mois, jour_semaine, rang):
    """Le `rang`-ième jour_semaine (0 = lundi) du mois ; rang -1 : le dernier."""
    if rang > 0:
        d = date(annee, mois, 1)
        d += timedelta(days=(jour_semaine - d.weekday()) % 7)
        return d + timedelta(weeks=rang - 1)
    d = (date(annee + mois // 12, mois % 12 + 1, 1)) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - jour_semaine) % 7)


def _sans_parentheses(t):
    return re.sub(r"\([^)]*\)", "", t).strip()


def regle(quand):
    """« quand » → fonction année → (début, fin), ou None quand la phrase ne fixe pas la date (vague, variable, hebdomadaire)."""
    q = quand.lower().strip()
    if any(re.search(x, _sans_parentheses(q)) for x in EXCLUS):
        return None
    for motif, (a, b) in PAQUES:
        if re.match(motif + r"\b", q):
            return lambda an: (paques(an) + timedelta(days=a), paques(an) + timedelta(days=b))
    m = re.match(rf"(premier|deuxième|troisième|quatrième|dernier) (week-end|{'|'.join(JOURS)}) (?:de |d')({MOIS_RE})(.*)", q)
    if m:
        if _sans_parentheses(m.group(4)).strip(" ,."):
            return None  # « dernier dimanche de novembre et 1er décembre » : la fin n'est pas celle de la règle
        rang, mois = ORDINAUX[m.group(1)], evenements.MOIS.index(m.group(3)) + 1
        if m.group(2) == "week-end":
            def week_end(an):
                samedi = _nieme(an, mois, 5, rang)
                if (rang > 0 and date(an, mois, 1).weekday() == 6) or (samedi + timedelta(days=1)).month != mois:
                    return None  # week-end à cheval sur deux mois (1er août un dimanche) : premier ou dernier, on ne sait pas
                return samedi, samedi + timedelta(days=1)
            week_end.mois = mois
            return week_end
        jour = JOURS.index(m.group(2))
        return lambda an: (_nieme(an, mois, jour, rang),) * 2
    m = re.match(rf"(?:du |le )?(\d{{1,2}})(?:er)?(?: (?:et|au) (\d{{1,2}})(?:er)?)? ({MOIS_RE})\b(.*)", q)
    if m:
        reste = _sans_parentheses(m.group(4)).strip(" ,.")
        if re.match(r"(et|au|–|-|à \d)", reste):
            return None  # « 26 juillet et 27 juillet », « 1er au 25 juillet »
        mois, j1, j2 = evenements.MOIS.index(m.group(3)) + 1, int(m.group(1)), int(m.group(2) or m.group(1))
        return lambda an: (date(an, mois, j1), date(an, mois, j2))
    return None


def prochaine_par_regle(quand, aujourdhui):
    """Prochaine édition (« AAAA-MM-JJ/AAAA-MM-JJ ») dont la fin n'est pas passée, ou None."""
    f = regle(quand)
    if f is None:
        return None
    for an in (aujourdhui.year, aujourdhui.year + 1):
        dates = f(an)
        if dates is None:
            if an == aujourdhui.year and getattr(f, "mois", 13) < aujourdhui.month:
                continue  # le week-end ambigu de cette année est déjà passé
            return None
        debut, fin = dates
        if fin >= aujourdhui:
            return f"{debut.isoformat()}/{fin.isoformat()}"
    return None


def fin_de(prochaine):
    if not prochaine:
        return None
    try:
        return date.fromisoformat(prochaine.split("/")[-1])
    except ValueError:
        return None


# ---- Lecture des données structurées, code pur ----
def _date_iso(v):
    try:
        return date.fromisoformat(str(v)[:10])
    except ValueError:
        return None


def _date_ics(cle, valeur):
    v = valeur.strip()
    if "VALUE=DATE" in cle and "T" not in v:
        return datetime.strptime(v[:8], "%Y%m%d").date(), True
    t = datetime.strptime(v[:15], "%Y%m%dT%H%M%S")
    if v.endswith("Z"):
        t -= timedelta(hours=DECALAGE_H)
    return t.date(), False


def lire_ics(texte):
    """VEVENT d'un calendrier iCalendar → éditions {nom, debut, fin, statut, lieu}."""
    lignes = re.sub(r"\r?\n[ \t]", "", texte).splitlines()
    out, ev = [], None
    for ligne in lignes:
        if ligne == "BEGIN:VEVENT":
            ev = {}
        elif ligne == "END:VEVENT" and ev is not None:
            if ev.get("debut") and ev.get("nom"):
                ev.setdefault("fin", ev["debut"])
                out.append(ev)
            ev = None
        elif ev is not None and ":" in ligne:
            cle, _, valeur = ligne.partition(":")
            nom = cle.split(";")[0]
            try:
                if nom == "DTSTART":
                    ev["debut"] = _date_ics(cle, valeur)[0]
                elif nom == "DTEND":
                    d, jour_entier = _date_ics(cle, valeur)
                    ev["fin"] = d - timedelta(days=1) if jour_entier else d  # fin exclusive d'une journée entière
            except ValueError:
                continue
            if nom == "SUMMARY":
                ev["nom"] = valeur.replace("\\,", ",").replace("\\;", ";").strip()
            elif nom == "LOCATION":
                ev["lieu"] = valeur.replace("\\,", ",").strip()
            elif nom == "DESCRIPTION":
                ev["description"] = valeur.replace("\\n", " ").replace("\\,", ",").strip()[:1500]
            elif nom == "STATUS":
                ev["statut"] = "annule" if valeur.strip().upper() == "CANCELLED" else None
    for ev in out:
        ev["fin"] = max(ev["fin"], ev["debut"])
    return out


def _types(x):
    t = x.get("@type")
    return t if isinstance(t, list) else [t]


def _parcourir(x):
    if isinstance(x, dict):
        yield x
        for v in x.values():
            yield from _parcourir(v)
    elif isinstance(x, list):
        for v in x:
            yield from _parcourir(v)


def lire_jsonld(page):
    """Event schema.org (et sous-types : MusicEvent, Festival…) des blocs JSON-LD d'une page."""
    out = []
    for bloc in re.findall(r"<script[^>]*application/ld\+json[^>]*>(.*?)</script>", page, re.S | re.I):
        try:
            donnees = json.loads(bloc, strict=False)
        except ValueError:
            continue
        for x in _parcourir(donnees):
            if not any(isinstance(t, str) and (t.endswith("Event") or t == "Festival") for t in _types(x)):
                continue
            debut = _date_iso(x.get("startDate"))
            if not debut or not x.get("name"):
                continue
            fin = _date_iso(x.get("endDate")) or debut
            lieu = x.get("location") if isinstance(x.get("location"), dict) else {}
            statut = str(x.get("eventStatus") or "")
            out.append({"nom": html.unescape(str(x["name"])).strip(), "debut": debut, "fin": max(fin, debut),
                        "statut": "annule" if re.search(r"Cancelled|Postponed", statut) else None, "lieu": lieu.get("name") or "",
                        "description": html.unescape(re.sub(r"<[^>]+>", " ", str(x.get("description") or "")))[:1500]})
    return out


def lire_tribe(reponse):
    """Réponse JSON de l'API REST de The Events Calendar (/wp-json/tribe/events/v1/events)."""
    out = []
    for x in reponse.get("events", []):
        debut, fin = _date_iso(x.get("start_date")), _date_iso(x.get("end_date"))
        if not debut or not x.get("title"):
            continue
        lieu = x.get("venue") if isinstance(x.get("venue"), dict) else {}
        ev = {"nom": html.unescape(x["title"]).strip(), "debut": debut, "fin": max(fin or debut, debut), "statut": None,
              "lieu": html.unescape(lieu.get("venue") or ""), "url": x.get("url") or "",
              "description": html.unescape(re.sub(r"<[^>]+>", " ", x.get("description") or ""))[:1500]}
        try:
            ev["lat"], ev["lon"] = float(lieu["geo_lat"]), float(lieu["geo_lng"])
        except (KeyError, TypeError, ValueError):
            pass
        out.append(ev)
    return out


def liens_ics(page, url):
    """Fichiers .ics liés depuis la page, sur le même site."""
    hote = urlparse(url).netloc
    vus = []
    for lien in re.findall(r"""href=["']([^"']+\.ics)(?:\?[^"']*)?["']""", page, re.I):
        absolu = urljoin(url, html.unescape(lien))
        if urlparse(absolu).netloc == hote and absolu not in vus:
            vus.append(absolu)
    return vus[:MAX_ICS]


def empreinte(page):
    """Empreinte du texte visible : scripts, styles et balises ôtés, espaces normalisés."""
    t = re.sub(r"<(script|style|noscript|svg)\b.*?</\1>", " ", page, flags=re.S | re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return hashlib.sha256(re.sub(r"\s+", " ", t).strip().encode("utf-8")).hexdigest()


# ---- Rapprochement, code pur ----
def cle_nom(nom):
    t = unicodedata.normalize("NFKD", html.unescape(nom)).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\([^)]*\)", " ", t)
    t = re.sub(r"\b\d+(st|nd|rd|th|e|er|eme)?\b", " ", t)
    mots = [m for m in re.findall(r"[a-z]+", t) if m not in GENERIQUES]
    return " ".join(mots)


def mois_de(debut, fin):
    out, d = set(), date(debut.year, debut.month, 1)
    while d <= fin and len(out) < 12:
        out.add(d.month)
        d = date(d.year + d.month // 12, d.month % 12 + 1, 1)
    return out


def rapprocher(edition, candidats):
    """L'événement connu qui correspond à l'édition : nom voisin et mois de l'édition parmi ceux de l'événement."""
    cle, mois = cle_nom(edition["nom"]), mois_de(edition["debut"], edition["fin"])
    meilleur, score = None, SEUIL_NOM
    for ev in candidats:
        if not mois & {int(m) for m in ev["mois"].split(";") if m}:
            continue
        s = SequenceMatcher(None, cle, cle_nom(ev["nom"])).ratio()
        if s >= score:
            meilleur, score = ev, s
    return meilleur


# ---- Registre ----
def lire_registre(chemin=REGISTRE):
    if not Path(chemin).exists():
        return []
    with open(chemin, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def ecrire_registre(lignes, chemin=REGISTRE):
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES, lineterminator="\n")
        w.writeheader()
        w.writerows({c: x.get(c, "") for c in COLONNES} for x in sorted(lignes, key=lambda x: (x["zone"], x["url"])))


def id_source(url):
    p = urlparse(url)
    return re.sub(r"[^a-z0-9]+", "-", (p.netloc.removeprefix("www.") + p.path).lower()).strip("-")[:80]


def amorcer(lignes_ev, registre):
    """Registre complété par les URL du calendrier et les AGENDAS ; les lignes existantes (éditées à la main) sont gardées."""
    par_url = {x["url"]: x for x in registre}
    for x in AGENDAS:
        par_url.setdefault(x["url"], dict(x, id=id_source(x["url"]), suivi="oui"))
    for ev in lignes_ev:
        url = ev["url"].strip()
        if not url or url in par_url:
            continue
        p = urlparse(url)
        presse = p.netloc in PRESSE or re.search(r"/(19|20)\d\d/|/news/|/press-release/", p.path)
        par_url[url] = {"id": id_source(url), "zone": ev["zone"].split("/")[0], "url": url, "format": "page",
                        "suivi": "non" if presse else "oui", "note": "article daté" if presse else ""}
    return list(par_url.values())


# ---- Téléchargement ----
def curl(url, chemin):
    """Code HTTP (0 si le réseau échoue) ; le corps est écrit dans `chemin`."""
    res = subprocess.run(["curl", "-sS", "-L", "-m", "60", "-A", USER_AGENT, "-o", str(chemin), "-w", "%{http_code}", url],
                         capture_output=True, text=True)
    time.sleep(PAUSE_S)
    try:
        return int(res.stdout.strip() or 0)
    except ValueError:
        return 0


class Lecteur:
    """Téléchargements d'un passage : robots.txt lu une fois par site, corps gardés dans CACHE (relus par --hors-ligne)."""

    def __init__(self, hors_ligne=False, cache=CACHE):
        self.hors_ligne, self.cache, self.robots = hors_ligne, Path(cache), {}

    def permis(self, url):
        if self.hors_ligne:
            return True
        p = urlparse(url)
        if p.netloc not in self.robots:
            chemin = self.cache / f"robots-{p.netloc}.txt"
            code = curl(f"{p.scheme}://{p.netloc}/robots.txt", chemin)
            rp = RobotFileParser()
            rp.parse(chemin.read_text(encoding="utf-8", errors="replace").splitlines() if code == 200 else [])
            self.robots[p.netloc] = rp
        return self.robots[p.netloc].can_fetch(USER_AGENT, url)

    def lire(self, url):
        """(code, texte) ; code 200 hors ligne quand le cache existe, 999 quand robots.txt refuse."""
        self.cache.mkdir(parents=True, exist_ok=True)
        chemin = self.cache / (hashlib.sha1(url.encode()).hexdigest()[:16] + ".txt")
        if self.hors_ligne:
            return (200, chemin.read_text(encoding="utf-8", errors="replace")) if chemin.exists() else (0, "")
        if not self.permis(url):
            return 999, ""
        code = curl(url, chemin)
        texte = chemin.read_text(encoding="utf-8", errors="replace") if chemin.exists() else ""
        return code, texte if code == 200 else ""


def editions_de(source, lecteur):
    """(code, éditions structurées, empreinte ou None, texte de la page) d'une source."""
    if source["format"] == "tribe":
        url = f"{source['url']}?per_page=50&start_date={date.today().isoformat()}"
        out, code = [], 0
        for _ in range(5):  # pages de l'API
            code, texte = lecteur.lire(url)
            if code != 200:
                break
            try:
                rep = json.loads(texte)
            except ValueError:
                return 0, out, None, ""
            out += lire_tribe(rep)
            url = rep.get("next_rest_url")
            if not url:
                break
        return (200 if out else code), out, None, ""
    code, texte = lecteur.lire(source["url"])
    if code != 200:
        return code, [], None, ""
    if source["format"] == "ics":
        return code, lire_ics(texte), None, texte
    out = lire_jsonld(texte)
    for lien in liens_ics(texte, source["url"]):
        c, t = lecteur.lire(lien)
        if c == 200:
            out += lire_ics(t)
    return code, out, empreinte(texte), texte


# ---- Position d'un nouvel événement, par code ----
def positionner(noms, pays, d):
    """Repère d'une ville ou d'une île par les escales connues du même pays qui la nomment (nom de l'escale ou de son île) :
    centre des escales trouvées quand elles tiennent dans evenements.RAYON milles, sinon None (on ne devine pas)."""
    lieux = [x for x in d["lieux"] if x["lat"] is not None and x["zone_key"].split("/")[0] == pays]
    for nom in noms:
        for morceau in re.split(r"[,/;()]| - | – ", nom or ""):
            cle = cle_nom(morceau)
            if len(cle) < 4:
                continue
            motif = re.compile(rf"\b{re.escape(cle)}\b")
            trouves = [x for x in lieux if motif.search(cle_nom(x["nom"]))
                       or cle == cle_nom(d["par_cle"].get(x["zone_key"], {}).get("nom", ""))]
            if not trouves:
                continue
            centre = (sum(x["lat"] for x in trouves) / len(trouves), sum(x["lon"] for x in trouves) / len(trouves))
            if all(milles(centre, (x["lat"], x["lon"])) <= evenements.RAYON for x in trouves):
                return centre
    return None


def publier(candidats, ia, d, aujourdhui):
    """Candidats rédigés par Gemini, contrôlés, positionnés, rattachés : lignes du calendrier (confiance moyenne : publiées)."""
    nouvelles = []
    for c in candidats:
        if c.get("statut") == "annule":
            c["raison"] = "édition annulée"
            continue
        pays = d["par_cle"].get(c["pays"], {}).get("nom", c["pays"])
        faits = {"nom": c["nom"], "dates": f"{c['debut']} au {c['fin']}", "lieu": c["lieu"], "pays": pays}
        red, raison = ia.rediger(faits, c.get("description") or c["nom"], evenements.GENRES)
        if red is None:
            c["raison"] = raison
            continue
        pos = (c["lat"], c["lon"]) if "lat" in c else positionner([red.get("ville"), c["lieu"]], c["pays"], d)
        if pos is None:
            c["raison"] = "position inconnue"
            continue
        debut, fin = date.fromisoformat(c["debut"]), date.fromisoformat(c["fin"])
        ligne = calendrier.normaliser({
            "nom": c["nom"], "genre": red["genre"], "zone": "", "lieux": [], "ville": red.get("ville") or c["lieu"],
            "lat": pos[0], "lon": pos[1], "mois": sorted(mois_de(debut, fin)), "quand": red["quand"], "texte": red["texte"],
            "conseil": red.get("conseil", ""), "prochaine": f"{c['debut']}/{c['fin']}", "source": c["source"], "url": c["url"],
            "confiance": "moyenne"}, d, d["lieux"])
        if ligne is None:
            c["raison"] = f"aucune escale à moins de {evenements.RAYON} M"
            continue
        c["publie"] = ligne["id"]
        nouvelles.append(ligne)
    return nouvelles


# ---- Passage ----
def lire_etat(chemin=ETAT):
    return json.loads(Path(chemin).read_text(encoding="utf-8")) if Path(chemin).exists() else {"sources": {}}


def passage(lignes_ev, registre, etat, lecteur, aujourdhui=None, ia=None, charger=None):
    """Un passage : met à jour `lignes_ev` (prochaine, date, nouveaux événements) et `etat` en place ; renvoie le bilan.
    `ia` : veille_gemini.Gemini, ou None (rien n'est demandé au LLM) ; `charger` : donnees.charger (lieux, zones)."""
    aujourdhui = aujourdhui or date.today()
    jour = aujourdhui.isoformat()
    changements, candidats, signalements = [], [], []
    etats = etat.setdefault("sources", {})
    par_url = {}
    for ev in lignes_ev:
        par_url.setdefault(ev["url"].strip(), []).append(ev)
    retenues = {}  # id → (début, fin, source) : édition à venir la plus proche lue sur une source

    for src in registre:
        if src["suivi"] != "oui":
            continue
        st = etats.setdefault(src["id"], {})
        code, editions, emp, texte = editions_de(src, lecteur)
        st.update(vu=jour, code=code)
        if code != 200:
            st["echecs"] = st.get("echecs", 0) + 1
            if st["echecs"] >= ECHECS_SIGNAL:
                signalements.append({"type": "source injoignable", "source": src["id"], "url": src["url"], "code": code,
                                     "evenements": [ev["id"] for ev in par_url.get(src["url"], [])]})
            continue
        st["echecs"] = 0
        if emp is not None:
            if st.get("empreinte") and st["empreinte"] != emp:
                st["change"] = jour
                st["a_lire"] = not editions  # lot 2 : le LLM ne lit que les pages changées sans données structurées
            st["empreinte"] = emp
        st["editions"] = len(editions)
        pays = [ev for ev in lignes_ev if ev["zone"].split("/")[0] == src["zone"]] or par_url.get(src["url"], [])
        visible = veille_gemini.texte_visible(texte) if emp is not None else ""
        if ia and st.get("a_lire") and visible:
            lues, ecartees = ia.extraire(src["zone"], sorted({ev["nom"] for ev in pays}), visible, aujourdhui)
            if lues is not None:  # sinon (quota, erreur) la page reste à lire au prochain passage
                editions = lues
                st.update(a_lire=False, lu_ia=jour, editions=len(lues),
                          lues_ia=[f"{ed['nom']} {ed['debut'].isoformat()}" for ed in lues][:20])  # pour relire ce que Gemini a lu
                signalements += [{"type": "date non vérifiée", "source": src["id"], "nom": ed["nom"],
                                  "dates": f"{ed['debut'].isoformat()}/{ed['fin'].isoformat()}"} for ed in ecartees]
        for ed in editions:
            if ed["fin"] < aujourdhui:
                continue
            ev = rapprocher(ed, pays)
            if ev is None:
                if any(cle_nom(c["nom"]) == cle_nom(ed["nom"]) and c["debut"] == ed["debut"].isoformat() for c in candidats):
                    continue
                candidats.append({"source": src["id"], "pays": src["zone"], "nom": ed["nom"], "debut": ed["debut"].isoformat(),
                                  "fin": ed["fin"].isoformat(), "lieu": ed.get("lieu", ""), "url": ed.get("url") or src["url"],
                                  "statut": ed.get("statut"),
                                  "description": ed.get("description") or veille_gemini.autour(visible, ed["nom"]),
                                  **({"lat": ed["lat"], "lon": ed["lon"]} if "lat" in ed else {})})
            elif ed.get("statut") == "annule":
                signalements.append({"type": "édition annulée", "evenement": ev["id"], "source": src["id"],
                                     "dates": f"{ed['debut'].isoformat()}/{ed['fin'].isoformat()}"})
                retenues.setdefault(ev["id"], None)
            elif ev["id"] not in retenues or (retenues[ev["id"]] and ed["debut"] < retenues[ev["id"]][0]):
                retenues[ev["id"]] = (ed["debut"], ed["fin"], src["id"], ed.get("ia", False))

    for ev in lignes_ev:
        avant = ev["prochaine"]
        if ev["id"] in retenues:
            r = retenues[ev["id"]]
            apres, origine = (f"{r[0].isoformat()}/{r[1].isoformat()}", r[2]) if r else ("", "annulée")
            if r and r[3] and apres != avant and fin_de(avant) and fin_de(avant) >= aujourdhui:
                # lue par Gemini : ne remplace pas une édition déjà annoncée (il prend parfois un seul jour d'une période)
                signalements.append({"type": "date à vérifier", "evenement": ev["id"], "source": origine, "annoncee": avant,
                                     "lue_par_gemini": apres})
                continue
        elif fin_de(avant) and fin_de(avant) >= aujourdhui:
            continue
        else:
            apres, origine = prochaine_par_regle(ev["quand"], aujourdhui) or "", "règle"
            if not apres and not avant:
                continue
            if not apres:
                origine = "périmée"
        if apres != avant:
            ev["prochaine"] = apres
            if origine not in ("règle", "périmée", "annulée"):
                ev["date"] = jour
                ancien = avant and date.fromisoformat(avant.split("/")[0])
                if ancien and ancien >= aujourdhui and abs((date.fromisoformat(apres.split("/")[0]) - ancien).days) > ECART_J:
                    signalements.append({"type": "date déplacée", "evenement": ev["id"], "source": origine, "avant": avant,
                                         "apres": apres, "quand": ev["quand"]})  # « quand » peut ne plus dire vrai
            changements.append({"evenement": ev["id"], "avant": avant, "apres": apres, "origine": origine})

    nouvelles = publier(candidats, ia, (charger or _charger)(), aujourdhui) if ia and candidats else []
    if nouvelles:
        lignes_ev[:] = calendrier.fusionner(lignes_ev, nouvelles)
        changements += [{"evenement": x["id"], "avant": "", "apres": x["prochaine"], "origine": "nouveau"} for x in nouvelles]
    for c in candidats:
        c.pop("description", None)  # l'état garde les faits, pas les textes des pages
    etat.update(candidats=candidats, signalements=signalements, changements=changements,
                passage={"date": jour, "sources": sum(s["suivi"] == "oui" for s in registre),
                         "lues": sum(1 for s in registre if s["suivi"] == "oui" and etats.get(s["id"], {}).get("code") == 200),
                         "a_lire": sum(1 for s in etats.values() if s.get("a_lire")), "changements": len(changements),
                         "candidats": len(candidats), "nouveaux": len(nouvelles), "signalements": len(signalements),
                         "appels_ia": ia.appels if ia else 0, "arret_ia": ia.arret if ia else "sans clé GEMINI_API_KEY"})
    return etat["passage"]


def _charger():
    import donnees
    return donnees.charger()


def run(argv, chemin_ev=evenements.CSV, registre_csv=REGISTRE, etat_json=ETAT, lecteur=None, ia=None, charger=None):
    with open(chemin_ev, newline="", encoding="utf-8") as f:
        lignes_ev = list(csv.DictReader(f))
    registre = lire_registre(registre_csv)
    if "--amorcer" in argv:
        registre = amorcer(lignes_ev, registre)
        ecrire_registre(registre, registre_csv)
        print(f"{len(registre)} sources, {sum(x['suivi'] == 'oui' for x in registre)} suivies")
        return None
    etat = lire_etat(etat_json)
    cle = os.environ.get("GEMINI_API_KEY", "")
    ia = ia or (veille_gemini.Gemini(cle) if cle and "--sans-ia" not in argv else None)
    bilan = passage(lignes_ev, registre, etat, lecteur or Lecteur(hors_ligne="--hors-ligne" in argv), ia=ia, charger=charger)
    if ia:
        ia.enregistrer()  # même en essai : une réponse payée en quota n'est jamais redemandée
    if "--essai" in argv:
        for c in etat["changements"]:
            print(f"  {c['evenement']} : {c['avant'] or '—'} → {c['apres'] or '—'} ({c['origine']})")
    else:
        calendrier.ecrire(lignes_ev, chemin_ev)
        Path(etat_json).write_text(json.dumps(etat, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"{bilan['lues']}/{bilan['sources']} sources lues, {bilan['changements']} changements, {bilan['nouveaux']} nouveaux "
          f"événements, {bilan['candidats']} candidats, {bilan['a_lire']} pages à lire, {bilan['signalements']} signalements, "
          f"{bilan['appels_ia']} appels Gemini" + (f" ({bilan['arret_ia']})" if bilan["arret_ia"] else ""))
    return bilan


if __name__ == "__main__":
    run(sys.argv[1:])
