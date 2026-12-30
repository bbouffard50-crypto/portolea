"""Recoupement automatique des faits de décision (D148 lot 4) : chercher une deuxième source aux faits de décision des fiches qui
n'en ont pas (grade C ou 0), sans jamais écrire une valeur nouvelle sans source.

Usage : python3 etl/recouper_faits.py                                   état : faits à recouper (Antilles), par champ et grade
        python3 etl/recouper_faits.py lire [--limite N] [--pays MQ,GP] [--lieu bout] [--modele haiku] [--sec] [--cache]
            étape 1 : pour chaque lieu, relit (curl, robots.txt, cache local) les pages qu'on connaît déjà de lui — sites de
            référence du lieu, de l'île et du pays (D106), adresses déjà dans la table des sources, adresses des propositions
            d'agents —, garde les passages qui parlent des faits à recouper et demande à un petit modèle, page par page, si chaque
            fait y est confirmé, contredit ou absent. Chaque verdict devient une ligne de data/review/faits-sources.csv
            (vu_le = aujourd'hui : la ligne survit au ré-amorçage). --sec : compte les appels sans les faire ; --cache : pages du cache seulement.
        python3 etl/recouper_faits.py chercher [--limite N] [--pays ..] [--lieu bout] [--champs clearance,profondeur] [--modele sonnet] [--fils 3]
            étape 2 : pour les faits prioritaires encore sans deuxième source après l'étape 1, un modèle avec recherche web cherche
            une page qui en parle et dit ce qu'elle en dit ; une adresse interdite (Navily, Noonsite, NoForeignLand, Active Captain,
            Waterway Guide) est jetée, une page qu'on ne peut pas relire aussi.
        python3 etl/recouper_faits.py arbitrer [--limite N] [--pays ..] [--modele sonnet]
            étape 3 : un modèle fort relit chaque contradiction du jour sur un fait de décision (page, passages, valeur affichée) et
            la tranche : compatible (la ligne devient une confirmation), hors sujet (la ligne est retirée), contradiction (gardée,
            grade X, à arbitrer par le fondateur dans l'admin).
Garde-fous par code : un fait chiffré n'est confirmé (ou contredit) que si ses nombres sont dans le texte de la page ; une page qui ne
nomme pas le lieu ne compte pas, sauf une liste officielle des ports d'entrée (elle tranche la clearance).
Cache : data/raw/veracite/ (pages lues, réponses des modèles), hors Git : les textes des sources ne sont pas conservés dans le dépôt.
Journal : data/review/recoupement.csv, une ligne par appel (lieu, page ou recherche, modèle, coût, verdicts) : c'est la mesure du coût.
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
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path
from urllib.parse import urlparse

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import referentiel  # noqa: E402
import veracite as V  # noqa: E402

CACHE = RACINE / "data/raw/veracite"
PAGES, LECTURES = CACHE / "pages", CACHE / "lectures"
JOURNAL = RACINE / "data/review/recoupement.csv"
JOURNAL_COLONNES = ("date", "lieu", "etape", "cible", "modele", "cout_usd", "confirmes", "contredits", "absents", "rejetes")
USER_AGENT = "PortoleaBot/1.0 (+https://portolea.com ; vérification de faits)"
PAUSE_S = 2
PAGE_MAX = 60000  # caractères de texte gardés par page
PASSAGES_MAX = 3000  # caractères de passages soumis au modèle par page
PAGES_PAR_LIEU = (5, 2, 2)  # pages du lieu, de l'île, du pays
INUTILES = ("openstreetmap.org/copyright",)  # adresses génériques de la table (attribution OSM) : rien à y relire
PDF_TEXTE = RACINE / "etl/pdf_texte.swift"
# ordre de recherche de l'étape 2 (VERACITE §4.4 : clearance et profondeurs d'abord)
PRIORITE = ("clearance", "clearance_detail", "profondeur", "tirant_entree", "tirant_poste", "tirant_max", "longueur_max", "statut",
            "statut_detail", "bouees", "amarrage", "abri_cyclonique", "politique_cyclone", "vhf", "places", "places_visiteurs",
            "prix_montant", "prix_devise", "prix_unite", "prix_detail", "nature", "chenal", "pont", "maree", "courant", "assechement",
            "acces_maree", "acces_fenetre", "visiteurs")
# genres des pages d'île et de pays (sources-reference.csv) utiles selon le fait
GENRES_ILE = {"port", "zmel", "parc", "douane", "administration", "mer", "reglementation", "prefecture"}
GENRES_PAYS = {"douane", "administration", "reglementation", "prefecture"}
CHAMPS_PAYS = {"clearance", "clearance_detail"}  # seuls faits qu'une page de pays peut trancher
# mots qui désignent chaque fait dans une page (FR, EN, ES) : seuls les passages qui en portent sont soumis au modèle
MOTS = {
    "clearance": r"douane|customs|immigration|clearance|port of entry|ports? d[’']entr[ée]e|formalit|sailclear|eseaclear|aduana|check[- ]?in",
    "profondeur": r"profondeur|depth|draft|draught|tirant|fond|\bm\b|metres?|meters?|\bft\b|feet|calado|fondo|sond",
    "longueur_max": r"longueur|length|\bLOA\b|max|metres?|meters?|\bft\b|feet",
    "statut": r"interdit|prohibit|forbidden|r[ée]serve|parc|park|zone|r[èe]glement|regulation|anchor|mouill|restrict|permitted|autoris|no[- ]anchor",
    "amarrage": r"bou[ée]e|buoy|mooring|corps[- ]mort|ancre|anchor|amarr|quai|dock|pier|ponton",
    "nature": r"marina|port|quai|dock|pier|mooring|ponton|harbou?r|puerto",
    "maree": r"mar[ée]e|tide|tidal|courant|current|basse mer|low water|pleine mer|high water|\bHW\b|\bLW\b|ass[èe]ch|dries|range",
    "cyclone": r"cyclon|hurricane|ouragan|temp[êe]te|storm|haul|saison|season|hurricane hole",
    "vhf": r"\bVHF\b|canal|channel|\bch\.?\s*\d",
    "chenal": r"chenal|channel|balis|buoyed|pont|bridge|[ée]cluse|\block\b|ouverture|opening|horaire|hours|passe|entr[ée]e|entrance",
    "places": r"places|berths?|slips?|postes|visiteurs|visitors|transient|moorings?|capacit",
    "prix": r"prix|tarif|price|rate|fee|€|\$|EC\$|XCD|USD|EUR|par nuit|per night|per foot|pied|night|nuit[ée]e",
}
GROUPE = {"clearance": "clearance", "clearance_detail": "clearance", "profondeur": "profondeur", "tirant_entree": "profondeur",
          "tirant_poste": "profondeur", "tirant_max": "profondeur", "longueur_max": "longueur_max", "statut": "statut",
          "statut_detail": "statut", "bouees": "amarrage", "amarrage": "amarrage", "nature": "nature", "maree": "maree",
          "courant": "maree", "assechement": "maree", "acces_maree": "maree", "acces_fenetre": "maree", "abri_cyclonique": "cyclone",
          "politique_cyclone": "cyclone", "vhf": "vhf", "chenal": "chenal", "pont": "chenal", "places": "places",
          "places_visiteurs": "places", "visiteurs": "places", "prix_montant": "prix", "prix_devise": "prix", "prix_unite": "prix",
          "prix_detail": "prix"}
LISTE_ENTREE = re.compile(r"ports? of entry|ports? d[’']entr[ée]e|puertos? de entrada|points? de clearance|liste des (ports|points|bureaux)", re.I)
VERDICTS = ("confirme", "contredit", "absent")

LECTEUR = ("Tu vérifies des faits d'un guide nautique contre le texte d'une page web, fait par fait. « confirme » : la page dit la même "
           "chose, même formulée autrement ou dans une autre langue ; « contredit » : la page dit autre chose de précis ; « absent » : la "
           "page n'en parle pas, ou en parle sans qu'on puisse conclure. Ne déduis rien qui ne soit pas écrit. Une page qui ne nomme pas le "
           "lieu ne confirme rien, à une exception près : une liste officielle des ports d'entrée du pays, présentée comme complète, qui "
           "ne le nomme pas contredit « clearance : oui » et confirme « clearance : non ». Une page qui décrit plusieurs lieux : ne retiens "
           "que ce qu'elle dit de ce lieu-ci, nommément ; une phrase sur un autre lieu, sur la zone ou sur l'île en général vaut « absent ». "
           "« contredit » seulement si la page affirme quelque chose d'incompatible avec la valeur affichée : une autre formulation, un "
           "complément ou une précision de plus valent « confirme » si le sens est le même, sinon « absent » ; un nombre compris dans la "
           "plage affichée la confirme. Pour un fait contredit, « valeur » est ce que "
           "dit la page, dans le vocabulaire du champ (une des valeurs permises) ou en chiffres avec l'unité ; pour un fait confirmé, "
           "laisse « valeur » vide. « date » : la date du texte si la page la porte (AAAA-MM), sinon vide. « extrait » : au plus douze "
           "mots de la page qui fondent le verdict. Réponds uniquement par le JSON demandé.")
CHERCHEUR = ("Tu cherches sur le web une source pour des faits d'un guide nautique, fait par fait. Sources qui comptent : sites officiels "
             "(État, douane, autorité portuaire, parc marin), exploitants (marina, chantier, opérateur de bouées), publications nautiques, "
             "données ouvertes, forums ou blogs datés. Jamais navily.com, noonsite.com, noforeignland.com, activecaptain.com, "
             "waterwayguide.com ni un agrégateur d'avis : une réponse qui les cite est jetée. Pour chaque fait, au plus deux pages qui en "
             "parlent, chacune avec son verdict : « confirme » (la page dit la même chose), « contredit » (elle dit autre chose de précis : "
             "« valeur » = ce qu'elle dit, dans le vocabulaire du champ ou en chiffres avec l'unité) ; une page qui n'en parle pas ne se "
             "cite pas. N'invente ni adresse ni valeur ; une adresse doit être celle d'une page que tu as lue. « date » : date du texte "
             "(AAAA-MM) si la page la porte. Cherche d'abord des pages qui couvrent plusieurs faits d'un coup (le site de la marina, la "
             "page de la douane du pays). Réponds uniquement par le JSON demandé.")
SCHEMA_LECTURE = {"type": "object", "additionalProperties": False, "required": ["faits"], "properties": {
    "faits": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["champ", "verdict", "valeur"],
                                         "properties": {"champ": {"type": "string"}, "verdict": {"type": "string", "enum": list(VERDICTS)},
                                                        "valeur": {"type": "string"}, "date": {"type": "string"}, "extrait": {"type": "string"}}}}}}
SCHEMA_RECHERCHE = {"type": "object", "additionalProperties": False, "required": ["sources"], "properties": {
    "sources": {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["champ", "url", "verdict", "valeur"],
                                           "properties": {"champ": {"type": "string"}, "url": {"type": "string"},
                                                          "verdict": {"type": "string", "enum": ["confirme", "contredit"]},
                                                          "valeur": {"type": "string"}, "date": {"type": "string"}}}}}}


# ---- Ce qu'il y a à recouper ----

def libelles():
    """{champ : (libellé, valeurs permises)} des deux grilles."""
    res = {}
    for genre in ("mouillage", "port"):
        for cle, lib, valeurs in referentiel.champs(genre):
            res.setdefault(cle, (lib, tuple(valeurs or ())))
    return res


def a_recouper(d, pays=None, bout=None, aujourdhui=None):
    """Les lieux des Antilles (ou des pays demandés) qui ont des faits de décision en C ou 0, avec ces faits :
    [{lieu, nom, type, zone, pays, faits: [(champ, valeur, grade)]}]."""
    import fiche_auto
    aujourdhui = aujourdhui or date.today()
    pays = set(pays) if pays else V.pays_antilles()
    lieux = [l for l in fiche_auto.escales(d, set()) if d["par_cle"][l["zone_key"]]["pays"] in pays
             and (not bout or bout.lower() in l["nom"].lower())]
    vues, table = V.affiches(d, lieux), V.lire()
    res = []
    for l in lieux:
        cle = l["ext_key"]
        faits = []
        for champ, valeur in sorted(vues.get(cle, {}).items()):
            if champ not in V.DECISION:
                continue
            g = V.grade(champ, valeur, table.get((cle, champ), []), aujourdhui)[0]
            if g in ("C", "0"):
                faits.append((champ, valeur, g))
        if faits:
            z = d["par_cle"][l["zone_key"]]
            res.append({"lieu": cle, "nom": l["nom"], "type": l["type"], "zone": z["nom"], "zone_key": l["zone_key"], "pays": z["pays"],
                        "faits": faits, "voisins": [v["nom"] for v in lieux if v["zone_key"] == l["zone_key"] and v["ext_key"] != cle][:80]})
    return res


def references():
    """{(niveau, clé) : [ligne]} des adresses vivantes de sources-reference.csv."""
    res = {}
    with open(V.SOURCES_REFERENCE, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["statut"] not in ("mort", "bloque", "ecarte") and r["url"].startswith("http"):
                res.setdefault((r["niveau"], r["cle"]), []).append(r)
    return res


def candidats(x, refs, connues, maximum=PAGES_PAR_LIEU):
    """Les adresses à relire pour un lieu, les plus proches d'abord : pages du lieu (référence, puis `connues` : table des sources et
    propositions d'agents), puis de l'île (ports, ZMEL, parcs, douane, administration) si un fait de statut, d'amarrage, de cyclone ou
    de clearance est en jeu, puis de la douane du pays pour la clearance. [(url, niveau)] ; les adresses interdites sont écartées."""
    champs = {c for c, _, _ in x["faits"]}
    groupes = {GROUPE.get(c) for c in champs}
    out = [(r["url"], "lieu") for r in refs.get(("lieu", x["lieu"]), [])]
    out.extend((u, "lieu") for u in connues.get(x["lieu"], []))
    if groupes & {"statut", "amarrage", "cyclone", "clearance"}:
        out.extend((r["url"], "ile") for r in refs.get(("ile", x["zone_key"]), []) if r["genre"] in GENRES_ILE)
    if champs & CHAMPS_PAYS:
        out.extend((r["url"], "pays") for r in refs.get(("pays", x["pays"]), []) if r["genre"] in GENRES_PAYS)
    vus, res, reste = set(), [], dict(zip(("lieu", "ile", "pays"), maximum))
    for url, niveau in out:
        url = url.strip().rstrip(".,;")
        if url in vus or not url.startswith("http") or V.typer(url) is None or any(i in url for i in INUTILES) or not reste[niveau]:
            continue
        vus.add(url)
        reste[niveau] -= 1
        res.append((url, niveau))
    return res


def adresses_connues(table=None):
    """{lieu : [url]} : les adresses déjà dans la table des sources (tous champs) et celles des propositions d'agents."""
    res = {}
    for (lieu, _), lignes in (table if table is not None else V.lire()).items():
        for l in lignes:
            if l.get("url"):
                res.setdefault(lieu, []).append(l["url"])
    for a in V.lignes_agents()[0]:
        res.setdefault(a["lieu"], []).append(a["url"])
    return res


# ---- Pages : lecture polie, cache, passages ----

def _chemin(dossier, cle, suffixe=".json"):
    return dossier / (hashlib.sha1(cle.encode("utf-8")).hexdigest()[:16] + suffixe)


def texte_de(brut):
    """Le texte d'une page HTML, sans scripts ni balises, blancs repliés."""
    t = re.sub(r"<(script|style|noscript|svg|head)\b.*?</\1>", " ", brut, flags=re.S | re.I)
    t = re.sub(r"<(br|p|div|li|tr|h\d|section|article)\b[^>]*>", "\n", t, flags=re.I)
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"[ \t\r\f\v]+", " ", t)
    return "\n".join(x.strip() for x in t.split("\n") if x.strip())[:PAGE_MAX]


class Lecteur:
    """Pages lues par curl (urllib échoue en TLS ici), robots.txt respecté, une pause entre deux requêtes, texte gardé en cache."""

    def __init__(self, cache=PAGES, hors_ligne=False):
        self.cache, self.hors_ligne, self.robots = Path(cache), hors_ligne, {}

    def _curl(self, url):
        """(code, octets du corps)."""
        import tempfile
        with tempfile.NamedTemporaryFile(dir=self.cache, suffix=".corps", delete=False) as tmp:
            chemin = Path(tmp.name)
        try:
            r = subprocess.run(["curl", "-sS", "-L", "-m", "40", "-A", USER_AGENT, "-o", str(chemin), "-w", "%{http_code}", url],
                               capture_output=True, text=True)
            time.sleep(PAUSE_S)
            try:
                code = int(r.stdout.strip() or 0)
            except ValueError:
                code = 0
            return code, chemin.read_bytes() if chemin.exists() else b""
        finally:
            chemin.unlink(missing_ok=True)

    def _texte(self, corps):
        """Texte d'un corps HTML ou PDF (PDFKit par `swift`, le seul lecteur de PDF de la machine) ; "" pour un autre binaire."""
        if corps.startswith(b"%PDF"):
            import tempfile
            with tempfile.NamedTemporaryFile(dir=self.cache, suffix=".pdf", delete=False) as tmp:
                tmp.write(corps)
            try:
                r = subprocess.run(["swift", str(PDF_TEXTE), tmp.name], capture_output=True, text=True, timeout=180)
                return texte_de(html.escape(r.stdout)) if r.returncode == 0 else ""
            except (OSError, subprocess.TimeoutExpired):
                return ""
            finally:
                Path(tmp.name).unlink(missing_ok=True)
        if b"\0" in corps[:4000]:
            return ""
        return texte_de(corps.decode("utf-8", "replace"))

    def permis(self, url):
        from urllib.robotparser import RobotFileParser
        p = urlparse(url)
        if p.netloc not in self.robots:
            code, corps = self._curl(f"{p.scheme}://{p.netloc}/robots.txt")
            rp = RobotFileParser()
            rp.parse(corps.decode("utf-8", "replace").splitlines() if code == 200 else [])
            self.robots[p.netloc] = rp
        return self.robots[p.netloc].can_fetch(USER_AGENT, url)

    def lire(self, url):
        """(code, texte) ; code 0 sans réseau ni cache, 999 quand robots.txt refuse. Le cache garde le texte, pas le HTML."""
        self.cache.mkdir(parents=True, exist_ok=True)
        f = _chemin(self.cache, url, ".txt")
        if f.exists():
            return 200, f.read_text(encoding="utf-8")
        if self.hors_ligne:
            return 0, ""
        if not self.permis(url):
            return 999, ""
        code, corps = self._curl(url)
        if code != 200:
            return code, ""
        texte = self._texte(corps)
        f.write_text(texte, encoding="utf-8")
        return 200, texte


MOTS_VIDES = {"baie", "anse", "port", "marina", "pointe", "petit", "petite", "grand", "grande", "ilet", "îlet", "saint", "sainte", "cove",
              "harbour", "harbor", "beach", "mouillage", "plage", "island", "cayo", "cay", "bay", "punta", "puerto", "playa", "rade", "bourg"}
FENETRE = 1500  # caractères après la mention d'un lieu, sur une page qui en décrit plusieurs


def _mots(nom):
    return [m for m in re.findall(r"[^\W\d_]{4,}", nom.lower()) if m not in MOTS_VIDES]


def _plat(s):
    """Minuscules sans accents, apostrophes droites : même longueur que `s`, pour retrouver des positions."""
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if not unicodedata.combining(c)).replace("’", "'")


def variantes(nom):
    """Les formes sous lesquelles une page nomme le lieu : chaque partie du nom avant « / », « : », « , », « ( » ou « incluant »."""
    return [_plat(p.strip()) for p in re.split(r"\s*[/:,(]\s*|\s+incluant\s+", nom) if len(p.strip()) >= 4]


def nomme(texte, nom):
    """La page nomme-t-elle le lieu ? Un des mots du nom (≥ 4 lettres, hors mots vides) suffit."""
    mots = _mots(nom)
    t = texte.lower()
    return any(m in t for m in mots) if mots else nom.lower() in t


def liste_de_lieux(texte, voisins, seuil=3):
    """La page décrit-elle plusieurs lieux de la zone (au moins `seuil` voisins nommés) ? Alors chaque phrase ne vaut que près du
    nom du lieu."""
    t = texte.lower()
    return sum(1 for v in voisins if any(m in t for m in _mots(v))) >= seuil


def passages(texte, champs, maximum=PASSAGES_MAX, nom=None, fenetre=False):
    """Les phrases de la page qui parlent des faits à recouper (mots de leurs groupes), dans l'ordre de la page, jusqu'à `maximum`
    caractères ; "" quand la page n'en dit rien. `fenetre` (page qui décrit plusieurs lieux) : seules les phrases qui nomment le lieu
    ou suivent sa mention de moins de FENETRE caractères."""
    motifs = [re.compile(MOTS[g], re.I) for g in {GROUPE.get(c) for c in champs} if g]
    plat = _plat(texte) if fenetre else ""
    formes = variantes(nom or "") if fenetre else []
    mentions = [m.start() for f in formes for m in re.finditer(re.escape(f), plat)]
    out, total, position = [], 0, 0
    for phrase in re.split(r"(?<=[.!?;])\s+|\n", texte):
        debut = texte.find(phrase, position) if phrase else position
        position = debut + len(phrase) if debut >= 0 else position
        phrase = phrase.strip()
        if len(phrase) < 12 or len(phrase) > 600 or not any(m.search(phrase) for m in motifs):
            continue
        if fenetre and not (any(f in _plat(phrase) for f in formes) or any(0 <= debut - p <= FENETRE for p in mentions)):
            continue
        out.append(phrase)
        total += len(phrase) + 1
        if total >= maximum:
            break
    return "\n".join(out)


# ---- Le modèle : lecture d'une page, recherche web ----

def cli():
    import completer_ia
    return completer_ia.trouver_cli()


def commande(cli_, modele, schema, systeme, web):
    c = [cli_, "-p", "--output-format", "json", "--json-schema", json.dumps(schema), "--model", modele, "--max-turns", "30" if web else "2",
         "--no-session-persistence", "--setting-sources", "", "--append-system-prompt", systeme, "--strict-mcp-config"]
    return c + (["--tools", "WebSearch,WebFetch", "--allowedTools", "WebSearch", "WebFetch"] if web else ["--tools", ""])


def appeler(cli_, texte, modele, schema, systeme, web=False):
    import completer_ia
    env = {k: v for k, v in os.environ.items() if k not in ("CLAUDECODE", "CLAUDE_CODE_ENTRYPOINT")}
    r = subprocess.run(commande(cli_, modele, schema, systeme, web), input=texte, capture_output=True, text=True, env=env,
                       cwd=str(RACINE), timeout=1500 if web else 300)
    if r.returncode != 0 and not r.stdout.strip():
        raise RuntimeError((r.stderr or "").strip()[-400:] or f"code {r.returncode}")
    return completer_ia.lire_reponse(r.stdout)


def dossier_lecture(x, url, niveau, extrait, libs):
    lignes = [f"Lieu : {x['nom']} ({'port ou marina' if x['type'] == 'port_marina' else 'mouillage'}), {x['zone']}, pays {x['pays']}.",
              f"Page : {url} (page {'du lieu' if niveau == 'lieu' else 'de l’île ou de la zone' if niveau == 'ile' else 'du pays'}).",
              "Faits à vérifier (champ ; libellé ; valeur affichée ; valeurs permises) :"]
    for champ, valeur, _ in x["faits"]:
        lib, permises = libs.get(champ, (champ, ()))
        lignes.append(f"- {champ} ; {lib} ; {valeur} ; {' / '.join(permises) if permises else 'texte ou nombre'}")
    return "\n".join(lignes) + "\n\nPassages de la page :\n" + extrait


def dossier_recherche(x, faits, libs):
    lignes = [f"Lieu : {x['nom']} ({'port ou marina' if x['type'] == 'port_marina' else 'mouillage'}), {x['zone']}, pays {x['pays']}.",
              "Faits à sourcer (champ ; libellé ; valeur affichée ; valeurs permises) :"]
    for champ, valeur, _ in faits:
        lib, permises = libs.get(champ, (champ, ()))
        lignes.append(f"- {champ} ; {lib} ; {valeur} ; {' / '.join(permises) if permises else 'texte ou nombre'}")
    return "\n".join(lignes)


def _date(s):
    m = re.match(r"\s*(\d{4})-(\d{2})", s or "")
    return f"{m.group(1)}-{m.group(2)}" if m and 1990 <= int(m.group(1)) <= 2100 and 1 <= int(m.group(2)) <= 12 else ""


def nombres_presents(valeur, texte):
    """Les nombres d'une valeur chiffrée figurent-ils dans le texte (au moins un ; « 3–8 » : 3 ou 8) ?"""
    n = V._nombres(str(valeur).lower())
    if not n:
        return False
    dans = set(V._nombres(texte.lower()))
    return any(v in dans for v in n)


def dans_la_plage(champ, affichee, source):
    """Une valeur chiffrée de source comprise dans la plage affichée (« 6 m » dans « 3–6 ») ne la contredit pas, à 10 % près ; pour un
    champ en mètres, seuls les nombres suivis d'une unité métrique comptent quand il y en a (« 24.4 m (80 ft) » se lit 24,4)."""
    if champ not in V.NUMERIQUES:
        return False
    a, s = V._nombres(str(affichee).lower()), _nombres_source(champ, source)
    if not a or not s:
        return False
    bas, haut = min(a) * 0.9, max(a) * 1.1
    return all(bas <= v <= haut for v in s)


METRES = {"profondeur", "tirant_max", "tirant_entree", "tirant_poste", "longueur_max"}
_METRIQUE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:m|mètres?|metres?|metros?|meters?)\b(?!\s*ft)", re.I)


def _nombres_source(champ, source):
    v = str(source).lower().replace("≈", " ")
    if champ in METRES:
        m = [float(x.replace(",", ".")) for x in _METRIQUE.findall(v)]
        if m:
            return tuple(m)
    return V._nombres(v)


def absurde(champ, source):
    """Une valeur de source impossible pour le champ (« 240 m » de profondeur) : une erreur de lecture, pas une contradiction."""
    s = _nombres_source(champ, source)
    return champ in METRES and champ != "longueur_max" and bool(s) and max(s) > 60


_PARTIES = {"ancre_bouee": {"ancre", "bouee", "ancre_bouee"}}


def compatible(champ, affichee, source):
    """Une valeur de source qui ne contredit pas la valeur affichée bien qu'elle en diffère : un nombre dans la plage, « reservation »
    pour un accueil « oui », une des natures ou amarrages affichés (« ancre;bouee? », « ancre_bouee »)."""
    if dans_la_plage(champ, affichee, source):
        return True
    a, s = str(affichee).strip().lower(), str(source).strip().lower()
    if champ == "visiteurs":
        return {a, s} <= {"oui", "reservation"}
    if champ in ("nature", "amarrage"):
        parties = set()
        for x in a.split(";"):
            x = x.strip().rstrip("?")
            parties |= _PARTIES.get(x, {x})
        return s in parties or (s in _PARTIES and bool(_PARTIES[s] & parties))
    return False


def lignes_de(x, url, reponse, extrait, aujourdhui, texte=None, exception_entree=False):
    """Les lignes de sources que vaut une réponse du modèle sur une page : (lignes, verdicts comptés). Garde-fous : un fait chiffré
    confirmé ou contredit doit avoir ses nombres dans les passages soumis, et un nombre dans la plage affichée confirme ; la page
    doit nommer le lieu (`texte` : la page entière, sinon les passages), sauf une liste des ports d'entrée (`exception_entree`), qui
    ne tranche que la clearance."""
    affichees = {c: v for c, v, _ in x["faits"]}
    t, nommee = V.typer(url), nomme(texte if texte is not None else extrait, x["nom"])
    lignes, compte = [], {"confirmes": 0, "contredits": 0, "absents": 0, "rejetes": 0}
    for f in reponse.get("faits", []):
        champ, verdict = f.get("champ", ""), f.get("verdict", "")
        if champ not in affichees or verdict not in VERDICTS or t is None:
            continue
        if verdict == "absent":
            compte["absents"] += 1
            continue
        if verdict == "contredit" and compatible(champ, affichees[champ], f.get("valeur") or ""):
            verdict = "confirme"
        valeur = affichees[champ] if verdict == "confirme" else (f.get("valeur") or "").strip()
        if verdict == "contredit" and absurde(champ, valeur):
            compte["rejetes"] += 1
            continue
        # sans le nom du lieu, seule une liste de points de clearance compte : pour « clearance » telle quelle, pour le port d'entrée
        # le plus proche à condition qu'elle nomme ce port
        par_liste = exception_entree and champ in CHAMPS_PAYS and (champ == "clearance" or nomme(texte if texte is not None else extrait, affichees[champ]))
        if not valeur or (champ in V.NUMERIQUES and not nombres_presents(valeur, extrait)) or (not nommee and not par_liste):
            compte["rejetes"] += 1
            continue
        compte["confirmes" if verdict == "confirme" else "contredits"] += 1
        lignes.append({"lieu": x["lieu"], "champ": champ, "valeur": valeur, "type": t, "url": url, "date": _date(f.get("date")),
                       "vu_le": aujourdhui.isoformat(), "concorde": "oui" if verdict == "confirme" else "non"})
    return lignes, compte


def journaliser(ligne):
    neuf = not JOURNAL.exists()
    with open(JOURNAL, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, JOURNAL_COLONNES, lineterminator="\n")
        if neuf:
            w.writeheader()
        w.writerow({c: ligne.get(c, "") for c in JOURNAL_COLONNES})


def fusionner(nouvelles, chemin=V.FAITS):
    """Écrit les nouvelles lignes dans la table des sources : une ligne vérifiée remplace toute ligne du même (lieu, champ, url)."""
    cles = {(l["lieu"], l["champ"], l["url"]) for l in nouvelles}
    anciennes = [l for lignes in V.lire(chemin).values() for l in lignes if (l["lieu"], l["champ"], l["url"]) not in cles]
    V.ecrire(anciennes + nouvelles, chemin)
    return len(anciennes) + len(nouvelles)


# ---- Étape 1 : lire les pages connues ----

def lire_lieu(x, refs, connues, lecteur, libs, modele, cli_, aujourdhui, sec=False):
    """Toutes les lignes de sources qu'on tire des pages connues d'un lieu. Renvoie (lignes, nombre d'appels)."""
    lignes, appels = [], 0
    champs = [c for c, _, _ in x["faits"]]
    for url, niveau in candidats(x, refs, connues):
        code, texte = lecteur.lire(url)
        if code != 200 or not texte:
            continue
        liste_entree = niveau == "pays" and bool(LISTE_ENTREE.search(texte))
        if not nomme(texte, x["nom"]) and not liste_entree:
            continue
        # une liste de points de clearance se lit entière (ses lignes sont des noms, pas des phrases) ; une page, par passages, près du
        # nom du lieu quand elle décrit plusieurs lieux de la zone
        extrait = texte[: 2 * PASSAGES_MAX] if liste_entree else passages(texte, champs, nom=x["nom"], fenetre=liste_de_lieux(texte, x.get("voisins", ())))
        if not extrait:
            continue
        appels += 1
        if sec:
            continue
        doss = dossier_lecture({**x, "faits": [f for f in x["faits"] if niveau != "pays" or f[0] in CHAMPS_PAYS]}, url, niveau, extrait, libs)
        f = _chemin(LECTURES, modele + "\n" + LECTEUR + "\n" + doss)
        neuf = not f.exists()
        if not neuf:
            reponse = json.loads(f.read_text(encoding="utf-8"))
        else:
            try:
                reponse = appeler(cli_, doss, modele, SCHEMA_LECTURE, LECTEUR)
            except Exception as e:  # une page qui fait échouer le modèle ne doit pas arrêter le passage
                print(f"  échec {x['nom']} {url} : {e}", file=sys.stderr)
                continue
            reponse.update({"_lieu": x["lieu"], "_url": url})
            LECTURES.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(reponse, ensure_ascii=False), encoding="utf-8")
        nouvelles, compte = lignes_de(x, url, reponse, extrait, aujourdhui, texte, exception_entree=liste_entree)
        lignes.extend(nouvelles)
        if neuf:  # une réponse relue du cache ne coûte rien et ne se compte pas deux fois
            journaliser({"date": aujourdhui.isoformat(), "lieu": x["lieu"], "etape": "page", "cible": url, "modele": modele,
                         "cout_usd": reponse.get("_cout_usd") or "", **compte})
    return lignes, appels


def lire(d, pays=None, bout=None, limite=None, modele="haiku", sec=False, fils=3, cache_seul=False):
    aujourdhui = date.today()
    cibles = a_recouper(d, pays, bout)[: limite or None]
    refs, connues, libs = references(), adresses_connues(), libelles()
    lecteur, cli_ = Lecteur(hors_ligne=cache_seul), None if sec else cli()
    # les pages d'abord, l'une après l'autre (politesse), puis les modèles en parallèle sur le cache
    for x in cibles:
        for url, _ in candidats(x, refs, connues):
            lecteur.lire(url)
    lecteur.hors_ligne = True
    total, appels = [], 0
    with ThreadPoolExecutor(max_workers=fils) as ex:
        for lignes, n in ex.map(lambda x: lire_lieu(x, refs, connues, lecteur, libs, modele, cli_, aujourdhui, sec), cibles):
            total.extend(lignes)
            appels += n
    if sec:
        print(f"{len(cibles)} lieux, {sum(len(x['faits']) for x in cibles)} faits, {appels} appels au modèle à faire")
        return total
    n = fusionner(total) if total else 0
    print(f"{len(cibles)} lieux, {appels} pages lues par le modèle, {len(total)} lignes de sources écrites ({n} lignes dans la table)")
    return total


# ---- Étape 2 : chercher sur le web ----

def cibles_recherche(cibles, champs=PRIORITE[:12], par_lieu=6):
    """Les lieux à chercher et leurs faits prioritaires : les ports d'abord (les pages d'exploitant existent), puis les lieux qui ont
    le plus de faits prioritaires à sourcer."""
    out = []
    for x in cibles:
        faits = sorted((f for f in x["faits"] if f[0] in champs), key=lambda f: PRIORITE.index(f[0]) if f[0] in PRIORITE else 99)[:par_lieu]
        if faits:
            out.append({**x, "faits": faits})
    return sorted(out, key=lambda x: (x["type"] != "port_marina", -len(x["faits"]), x["nom"]))


def chercher_lieu(x, libs, lecteur, cli_, modele, aujourdhui):
    f = _chemin(LECTURES, modele + "\n" + CHERCHEUR + "\n" + dossier_recherche(x, x["faits"], libs))
    neuf = not f.exists()
    if not neuf:
        reponse = json.loads(f.read_text(encoding="utf-8"))
    else:
        try:
            reponse = appeler(cli_, dossier_recherche(x, x["faits"], libs), modele, SCHEMA_RECHERCHE, CHERCHEUR, web=True)
        except Exception as e:
            print(f"  échec {x['nom']} : {e}", file=sys.stderr)
            return []
        reponse["_lieu"] = x["lieu"]
        LECTURES.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(reponse, ensure_ascii=False), encoding="utf-8")
    lignes, compte = sources_trouvees(x, reponse, lecteur, aujourdhui)
    if neuf:
        journaliser({"date": aujourdhui.isoformat(), "lieu": x["lieu"], "etape": "recherche", "cible": ",".join(c for c, _, _ in x["faits"]),
                     "modele": modele, "cout_usd": reponse.get("_cout_usd") or "", **compte})
    print(f"  {x['nom']} : {compte} ({reponse.get('_cout_usd') or '?'} $)", flush=True)
    return lignes


def chercher(d, pays=None, bout=None, limite=None, champs=PRIORITE[:12], modele="sonnet", par_lieu=6, fils=3):
    aujourdhui = date.today()
    cibles = cibles_recherche(a_recouper(d, pays, bout), champs, par_lieu)[: limite or None]
    libs, lecteur, cli_ = libelles(), Lecteur(), cli()
    total = []
    with ThreadPoolExecutor(max_workers=fils) as ex:
        for lignes in ex.map(lambda x: chercher_lieu(x, libs, lecteur, cli_, modele, aujourdhui), cibles):
            total.extend(lignes)
    n = fusionner(total) if total else 0
    print(f"{len(cibles)} lieux cherchés, {len(total)} lignes de sources écrites ({n} lignes dans la table)")
    return total


def sources_trouvees(x, reponse, lecteur, aujourdhui):
    """Les lignes que vaut une réponse de recherche : chaque adresse est relue (une page qu'on ne peut pas relire ne compte pas), typée
    par son domaine (interdite : jetée), et passe les mêmes garde-fous que l'étape 1."""
    par_url = {}
    for s in reponse.get("sources", []):
        if (s.get("url") or "").startswith("http"):
            par_url.setdefault(s["url"].strip(), []).append(s)
    lignes, compte = [], {"confirmes": 0, "contredits": 0, "absents": 0, "rejetes": 0}
    for url, faits in par_url.items():
        if V.typer(url) is None:
            compte["rejetes"] += len(faits)
            continue
        code, texte = lecteur.lire(url)
        if code != 200 or not texte:
            compte["rejetes"] += len(faits)
            continue
        extrait = passages(texte, [f.get("champ", "") for f in faits]) or texte[:PASSAGES_MAX]
        nouvelles, c = lignes_de(x, url, {"faits": faits}, extrait, aujourdhui, texte, exception_entree=bool(LISTE_ENTREE.search(texte)))
        lignes.extend(nouvelles)
        for k in compte:
            compte[k] += c[k]
    return lignes, compte


# ---- État ----

# ---- Étape 3 : trancher les contradictions par un modèle fort ----

ARBITRE = ("Tu arbitres une contradiction relevée par un lecteur automatique entre un fait d'un guide nautique et une page web. Tu as le "
           "lieu, le fait (libellé, valeur affichée, valeurs permises), ce que le lecteur a lu sur la page, et les passages de la page. "
           "Réponds « contradiction » si la page affirme bien, pour ce lieu précis, quelque chose d'incompatible avec la valeur affichée ; "
           "« compatible » si les deux disent au fond la même chose (autre formulation, autre unité, arrondi, précision ou complément, "
           "valeur comprise dans la plage affichée, catégorie englobante) ; « hors_sujet » si le passage parle d'un autre lieu, de l'île "
           "ou du pays en général, d'une autre installation (une marina voisine quand le fait porte sur le mouillage), ou s'il ne permet "
           "pas de conclure. Ne déduis rien qui ne soit pas écrit. Pour une contradiction, « valeur » est ce que dit la page, dans le "
           "vocabulaire du champ (une des valeurs permises) ou en chiffres avec l'unité du guide (mètres) ; sinon vide. « motif » : une "
           "phrase. Réponds uniquement par le JSON demandé.")
SCHEMA_ARBITRAGE = {"type": "object", "additionalProperties": False, "required": ["verdict", "valeur", "motif"], "properties": {
    "verdict": {"type": "string", "enum": ["contradiction", "compatible", "hors_sujet"]}, "valeur": {"type": "string"}, "motif": {"type": "string"}}}
ARBITRAGES = CACHE / "arbitrages"


def contradictions(d, aujourdhui, pays=None):
    """Les lignes vérifiées du jour qui contredisent un fait de décision affiché, avec le lieu et la valeur affichée :
    [(ligne, lieu, affichee)]."""
    import fiche_auto
    pays = set(pays) if pays else V.pays_antilles()
    lieux = {l["ext_key"]: l for l in fiche_auto.escales(d, set()) if d["par_cle"][l["zone_key"]]["pays"] in pays}
    vues = V.affiches(d, list(lieux.values()))
    res = []
    for lignes in V.lire().values():
        for l in lignes:
            if l.get("vu_le") == aujourdhui.isoformat() and l.get("concorde") == "non" and l["champ"] in V.DECISION and l["lieu"] in lieux:
                affichee = vues.get(l["lieu"], {}).get(l["champ"])
                if affichee is not None:
                    x = lieux[l["lieu"]]
                    z = d["par_cle"][x["zone_key"]]
                    res.append((l, {"lieu": l["lieu"], "nom": x["nom"], "type": x["type"], "zone": z["nom"], "pays": z["pays"]}, affichee))
    return res


def extraits_lus():
    """{(lieu, url, champ) : extrait} des lectures en cache."""
    res = {}
    for f in LECTURES.glob("*.json") if LECTURES.exists() else ():
        j = json.loads(f.read_text(encoding="utf-8"))
        for x in j.get("faits", []):
            if x.get("verdict") == "contredit":
                res[(j.get("_lieu"), j.get("_url"), x.get("champ"))] = x.get("extrait", "")
    return res


def dossier_arbitrage(x, ligne, affichee, extrait, texte, libs):
    lib, permises = libs.get(ligne["champ"], (ligne["champ"], ()))
    pas = passages(texte, [ligne["champ"]], maximum=2500, nom=x["nom"], fenetre=True) or passages(texte, [ligne["champ"]], maximum=2500)
    return "\n".join([f"Lieu : {x['nom']} ({'port ou marina' if x['type'] == 'port_marina' else 'mouillage'}), {x['zone']}, pays {x['pays']}.",
                      f"Page : {ligne['url']}", f"Fait : {ligne['champ']} ; {lib} ; valeurs permises : {' / '.join(permises) if permises else 'texte ou nombre'}",
                      f"Valeur affichée par le guide : {affichee}", f"Ce que le lecteur a lu : {ligne['valeur']}" + (f" (extrait : « {extrait} »)" if extrait else ""),
                      "", "Passages de la page :", pas or texte[:2500]])


def appliquer_arbitrage(ligne, reponse, affichee):
    """La ligne après arbitrage : confirmée si compatible, retirée (None) si hors sujet, gardée (valeur nettoyée) si contradiction."""
    v = reponse.get("verdict")
    if v == "hors_sujet":
        return None
    if v == "compatible":
        return {**ligne, "valeur": affichee, "concorde": "oui"}
    valeur = (reponse.get("valeur") or "").strip()
    return {**ligne, "valeur": valeur or ligne["valeur"]}


def arbitrer(d, pays=None, limite=None, modele="sonnet", fils=3, aujourdhui=None):
    aujourdhui = aujourdhui or date.today()
    cibles = contradictions(d, aujourdhui, pays)[: limite or None]
    libs, extraits, lecteur, cli_ = libelles(), extraits_lus(), Lecteur(hors_ligne=True), cli()
    ARBITRAGES.mkdir(parents=True, exist_ok=True)

    def un(c):
        ligne, x, affichee = c
        code, texte = lecteur.lire(ligne["url"])
        if code != 200 or not texte:
            return ligne, None
        doss = dossier_arbitrage(x, ligne, affichee, extraits.get((ligne["lieu"], ligne["url"], ligne["champ"]), ""), texte, libs)
        f = _chemin(ARBITRAGES, modele + "\n" + ARBITRE + "\n" + doss)
        if f.exists():
            reponse = json.loads(f.read_text(encoding="utf-8"))
        else:
            try:
                reponse = appeler(cli_, doss, modele, SCHEMA_ARBITRAGE, ARBITRE)
            except Exception as e:
                print(f"  échec {x['nom']} {ligne['champ']} : {e}", file=sys.stderr)
                return ligne, None
            reponse.update({"_lieu": ligne["lieu"], "_url": ligne["url"], "_champ": ligne["champ"]})
            f.write_text(json.dumps(reponse, ensure_ascii=False), encoding="utf-8")
            journaliser({"date": aujourdhui.isoformat(), "lieu": ligne["lieu"], "etape": "arbitrage", "cible": ligne["champ"], "modele": modele,
                         "cout_usd": reponse.get("_cout_usd", ""), "contredits": 1 if reponse.get("verdict") == "contradiction" else 0,
                         "confirmes": 1 if reponse.get("verdict") == "compatible" else 0, "rejetes": 1 if reponse.get("verdict") == "hors_sujet" else 0})
        return ligne, reponse

    compte, retirees, nouvelles = {"contradiction": 0, "compatible": 0, "hors_sujet": 0}, set(), []
    with ThreadPoolExecutor(max_workers=fils) as ex:
        for (ligne, x, affichee), (_, reponse) in zip(cibles, ex.map(un, cibles)):
            if not reponse:
                continue
            compte[reponse["verdict"]] = compte.get(reponse["verdict"], 0) + 1
            apres = appliquer_arbitrage(ligne, reponse, affichee)
            (nouvelles.append(apres) if apres else retirees.add((ligne["lieu"], ligne["champ"], ligne["url"])))
            print(f"  {reponse['verdict']:13} {x['nom'][:30]:30} {ligne['champ']:16} {affichee!s:.30} ≠ {ligne['valeur']:.30} — {reponse.get('motif', '')[:90]}")
    if nouvelles or retirees:
        restantes = [l for ls in V.lire().values() for l in ls if (l["lieu"], l["champ"], l["url"]) not in retirees]
        cles = {(l["lieu"], l["champ"], l["url"]) for l in nouvelles}
        V.ecrire([l for l in restantes if (l["lieu"], l["champ"], l["url"]) not in cles] + nouvelles)
    print(f"{len(cibles)} contradictions arbitrées : {compte}")
    return compte



def etat(d, pays=None):
    from collections import Counter
    cibles = a_recouper(d, pays)
    par = Counter((c, g) for x in cibles for c, _, g in x["faits"])
    print(f"{len(cibles)} lieux, {sum(par.values())} faits de décision en C ou 0")
    for (c, g), n in sorted(par.items(), key=lambda t: (-t[1], t[0])):
        print(f"  {c:18} {g} {n:5}")
    if JOURNAL.exists():
        with open(JOURNAL, newline="", encoding="utf-8") as f:
            j = list(csv.DictReader(f))
        cout = sum(float(r["cout_usd"] or 0) for r in j)
        print(f"journal : {len(j)} appels, {cout:.2f} $, " + ", ".join(f"{k} {sum(int(r[k] or 0) for r in j)}" for k in ("confirmes", "contredits", "absents", "rejetes")))


def _option(nom, defaut=None):
    return sys.argv[sys.argv.index(nom) + 1] if nom in sys.argv else defaut


def main():
    import donnees
    d = donnees.charger()
    pays = _option("--pays")
    pays = pays.split(",") if pays else None
    limite = int(_option("--limite", 0)) or None
    if "lire" in sys.argv:
        lire(d, pays, _option("--lieu"), limite, _option("--modele", "haiku"), sec="--sec" in sys.argv, cache_seul="--cache" in sys.argv)
    elif "chercher" in sys.argv:
        champs = _option("--champs")
        chercher(d, pays, _option("--lieu"), limite, tuple(champs.split(",")) if champs else PRIORITE[:12], _option("--modele", "sonnet"),
                 fils=int(_option("--fils", 3)))
    elif "arbitrer" in sys.argv:
        arbitrer(d, pays, limite, _option("--modele", "sonnet"))
    else:
        etat(d, pays)


if __name__ == "__main__":
    main()
