"""Multilingue (D043, docs/I18N.md) : le site est assemblé en français, puis chaque page est traduite bloc par bloc.

Un bloc est le contenu d'un élément de bloc HTML (paragraphe, titre, cellule, bouton…), balises en ligne remplacées par des
marqueurs ⟦n⟧. Sa traduction est rangée dans data/traductions/<lg>.csv sous l'empreinte de son texte source : un texte qui ne
change pas n'est jamais retraduit ; un texte modifié redevient « à traduire » (etl/traduire.py). Une page dont un bloc manque
n'est pas publiée dans cette langue (D003) : ses liens entrants mènent à la version française.

Chemins : /{lg}/{pays}/{zone}/{lieu}/ ; pays, zones (Wikidata, data/raw/wikidata/noms-zones.json), bassin et segments de type
sont traduits par table, le slug du lieu ne change pas. Cinq pages fixes cherchées sur les moteurs ont leur adresse traduite
(PAGES_TRADUITES, D108) ; les autres (contact, compte…) gardent leur segment français.
"""
import csv
import hashlib
import html
import json
import os
import re
import sqlite3
import sys
from collections import defaultdict
from datetime import date
from functools import lru_cache
from pathlib import Path
import zlib

ICI = Path(__file__).resolve().parent
RACINE = ICI.parent
sys.path.insert(0, str(RACINE / "etl"))
import bassin  # noqa: E402

DOSSIER = RACINE / "data/traductions"
CACHE = RACINE / ".cache/traductions.sqlite"  # pages traduites d'une construction à l'autre (D105, hors Git)
ADRESSES = RACINE / "site/contenu/adresses-publiees.json"  # D124 : toute adresse de lieu ou de zone déjà publiée
COLONNES = ["cle", "source", "texte", "date", "relu"]
DEFAUTS = RACINE / "data/review/traductions-defauts.csv"  # traductions refusées par etl/traduire.py (à revoir à la main)

_LANGUES = bassin.langues()  # data/ref/langues.json (D101) : la même liste que etl/noms_zones.py
LANGUES = tuple(_LANGUES["site"])
PIVOT = _LANGUES["pivot"]
AUTRES = tuple(lg for lg in LANGUES if lg != PIVOT)
# D120 lot 9 : une langue partielle n'a que quelques rubriques (préfixes /fr/<rubrique>/) ; le reste du site, son index de
# recherche et ses adresses de zones restent en français, et elle ne paraît au sélecteur que sur ses pages.
PARTIELLES = {lg: tuple(r) for lg, r in _LANGUES.get("partielles", {}).items()}
COMPLETES = tuple(lg for lg in LANGUES if lg not in PARTIELLES)


def couvre(chemin, lg):
    """La page française `chemin` a-t-elle une version dans la langue `lg` (toujours vrai pour une langue complète) ?"""
    return lg not in PARTIELLES or chemin == "/404.html" or any(chemin.startswith(f"/{PIVOT}/{r}/") for r in PARTIELLES[lg])


X_DEFAULT = _LANGUES["x_default"]
SITEMAP_MAX = 40_000  # URL par fichier de sitemap (limite des moteurs : 50 000)
NOMS = _LANGUES["noms"]
LOCALES = _LANGUES["locales"]
# Segments d'URL traduits (D003, D058) : chaque bassin (son slug par langue, D101) et ses pages mouillages / ports.
# Les autres segments fixes restent en français.
SEGMENTS = {
    **{b["slug"][PIVOT]: {lg: b["slug"][lg] for lg in AUTRES if lg not in PARTIELLES} for b in bassin.tous()},
    "mouillages": {"en": "anchorages", "de": "ankerplaetze", "es": "fondeaderos", "pl": "kotwicowiska"},
    "ports": {"en": "ports", "de": "haefen", "es": "puertos", "pl": "porty"},
}
# Pages fixes cherchées sur les moteurs (D108) : leur adresse est traduite, l'ancienne (segment français) redirige en 301.
# Les autres (compte, contact, pages légales…) gardent leur segment français.
PAGES_TRADUITES = {
    "preparer-sa-croisiere": {"en": "plan-your-cruise", "de": "toern-vorbereiten", "es": "preparar-su-crucero",
                              "pl": "przygotowanie-rejsu"},
    "questions-frequentes": {"en": "faq", "de": "haeufige-fragen", "es": "preguntas-frecuentes", "pl": "czeste-pytania"},
    "itineraires/nouveau": {"en": "itineraries/new", "de": "toernrouten/neu", "es": "itinerarios/nuevo", "pl": "trasy/nowa"},
    "carte": {"en": "map", "de": "karte", "es": "mapa", "pl": "mapa"},
    "qui-sommes-nous": {"en": "about-us", "de": "ueber-uns", "es": "quienes-somos", "pl": "o-nas"},
    "calendrier": {"en": "events-calendar", "de": "veranstaltungskalender", "es": "calendario-de-eventos", "pl": "kalendarz-wydarzen"},
}
# D120 lot 8 : les rubriques de la bourse, traduites avec tout ce qui est dessous (annonces, régates, missions) ; l'ancien
# segment français de chaque langue redirige en 301. Les sous-segments (annonce, publier, trajets…) et les slugs restent.
PREFIXES_TRADUITS = {
    "equipiers": {"en": "crew", "de": "mitsegeln", "es": "tripulacion", "pl": "zaloga", "it": "equipaggi"},
    "regates": {"en": "regattas", "de": "regatten", "es": "regatas", "pl": "regaty", "it": "regate"},
    "emplois-en-mer": {"en": "yacht-crew-jobs", "de": "jobs-auf-see", "es": "trabajo-en-barco", "pl": "praca-na-jachcie", "it": "lavoro-in-barca"},
    # guides de la bourse (page_bourse_seo) : slugs des requêtes réelles (docs/bourse-equipiers/mots-cles-2026-12-16.md)
    "bateau-stop": {"en": "boat-hitchhiking", "de": "hand-gegen-koje", "es": "barco-stop", "pl": "autostop-jachtowy", "it": "imbarco-in-barca"},
    "convoyage-bateau": {"en": "yacht-delivery", "de": "ueberfuehrungstoern", "es": "traslado-de-barcos", "pl": "przeprowadzanie-jachtow",
                         "it": "trasferimento-barche"},
}


def prefixe(fr, lg):
    """« /{lg}/{segment}/ » d'une rubrique de la bourse dans la langue (le français tel quel)."""
    return f"/{lg}/{fr if lg == PIVOT else PREFIXES_TRADUITS[fr].get(lg, fr)}/"


NOMS_ZONES = RACINE / "data/raw/wikidata/noms-zones.json"
NAVIGATION = json.loads((RACINE / "data/ref/noms-zones-navigation.json").read_text(encoding="utf-8"))["zones"]  # D128
ADRESSES_A_JOUR = {}  # registre D124 après la dernière construction
RAPPORT = {}  # dernier rapport de multilingue(), lu par etl/traduire.py et les tests

# ---- Découpage d'une page en blocs ----
MARQUEUR = re.compile(r"⟦(\d+)⟧")
OPAQUE = re.compile(r"<(script|style|svg|pre|code|textarea)\b[^>]*>.*?</\1>|<!--.*?-->", re.S | re.I)
BLOC = re.compile(
    r"(</?(?:p|li|h[1-6]|dd|dt|td|th|tr|figcaption|summary|div|section|article|header|footer|nav|main|ul|ol|dl|table|thead|"
    r"tbody|tfoot|blockquote|details|form|label|button|option|optgroup|legend|fieldset|figure|aside|small|title|caption|"
    r"address|body|html|head|noscript|template|picture|video|audio|canvas|iframe|select|output|menu|hgroup|dialog|meta|link|"
    r"input|img|hr|source)\b[^>]*>)", re.I)
BALISE = re.compile(r"<[^>]+>")
LETTRE = re.compile(r"[A-Za-zÀ-ÿ]")
ATTRIBUTS = re.compile(r'\s(alt|title|aria-label|placeholder|aria-description)="([^"]*)"')
META = re.compile(r'(<meta (?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)" '
                  r'content=")([^"]*)(")')
CHEMIN_FR = re.compile(r"/fr/[^\s\"'<>#?)\]]*")
CLES_LD = {"name", "description", "text", "headline", "alternateName", "caption"}


def empreinte(texte):
    return hashlib.sha1(" ".join(texte.split()).encode("utf-8")).hexdigest()[:16]


def fichier(lg):
    return DOSSIER / f"{lg}.csv"


@lru_cache(maxsize=None)
def lire(lg):
    """{empreinte : traduction} d'une langue (texte source → texte traduit, marqueurs compris, non échappé)."""
    if lg == PIVOT or not fichier(lg).exists():
        return {}
    with fichier(lg).open(encoding="utf-8", newline="") as f:
        return {r["cle"]: r["texte"] for r in csv.DictReader(f) if r.get("texte")}


NOMBRE = re.compile(r"(?<![\d⟦,.])\d+(?![\d⟧]|[,.]\d)")  # un entier isolé, hors marqueurs et décimales

# D102 : textes des scripts. Un script écrit T('texte français') (window.portolea.T, site.js) ; le texte source est la clé, traduit
# comme un bloc de page ; la page pose son catalogue dans <script type="application/json" id="textes">.
TEXTE_JS = re.compile(r"\bT\(\s*(?:'((?:[^'\\\n]|\\.)*)'|\"((?:[^\"\\\n]|\\.)*)\")")
BLOC_TEXTES = '<script type="application/json" id="textes">{}</script>'


def textes_js(script):
    """Les textes français d'un script, dans l'ordre, sans doublon (échappements JavaScript résolus)."""
    vus = []
    for m in TEXTE_JS.finditer(script):
        brut = m.group(1) if m.group(1) is not None else m.group(2)
        texte = re.sub(r"\\(.)", lambda e: {"n": "\n", "t": "\t"}.get(e.group(1), e.group(1)), brut)
        if texte and texte not in vus:
            vus.append(texte)
    return vus


def textes_donnees(fichiers):
    """Textes français des données de l'itinéraire (D099) : notes des bureaux de clearance, déclarations, frais et règles
    des pays. Traduits comme ceux du script (le script les passe à T), sans toucher assets/itineraire.json, commun aux langues."""
    brut = fichiers.get("assets/itineraire.json") if hasattr(fichiers, "get") else None
    if not brut:
        return []
    moteur = json.loads(brut)
    textes = [c.get("n") for c in moteur.get("clearance", {}).values()]
    textes += [r.get(k) for r in moteur.get("formalites", {}).values() for k in ("d", "frais", "note")]
    textes += [z[7] for z in moteur.get("courants", [])]  # D123 : nom de la zone de courant
    return list(dict.fromkeys(t for t in textes if t and LETTRE.search(t)))


def libelles_escales():
    """Les libellés fixes du genre d'une escale (repères D112/D115, sous-types, genres) : la bulle des cartes de zone les traduit."""
    import donnees  # noqa: PLC0415
    import reperes  # noqa: PLC0415
    return list(dict.fromkeys([*reperes.LIBELLE.values(), *reperes.LIBELLE_PORT.values(), *donnees.LIBELLE_SOUS_TYPE.values(),
                               *donnees.LIBELLE_TYPE.values()]))


def bloc_textes(catalogue):
    """Le bloc JSON du catalogue d'une page (« </ » protégé : il est dans un <script>)."""
    return BLOC_TEXTES.replace("{}", json.dumps(catalogue, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"), 1)


def gabarit(texte):
    return NOMBRE.sub("#", " ".join(texte.split()))


@lru_cache(maxsize=None)
def gabarits(lg):
    """{gabarit du source : (nombres du source, traduction)} : « Martinique 67 lieux » sert pour « Martinique 68 lieux ».
    Seules les traductions où chaque nombre du source est distinct et figure une fois tel quel sont retenues."""
    res = {}
    if lg == PIVOT or not fichier(lg).exists():
        return res
    with fichier(lg).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            ns, dans = NOMBRE.findall(r["source"]), NOMBRE.findall(r.get("texte") or "")
            if ns and len(set(ns)) == len(ns) and all(dans.count(n) == 1 for n in ns):
                res.setdefault(gabarit(r["source"]), (ns, r["texte"]))
    return res


def ecrire(lg, traductions):
    """Ajoute {source : traduction} au CSV de la langue (les clés déjà présentes sont remplacées, « relu » conservé)."""
    DOSSIER.mkdir(parents=True, exist_ok=True)
    lignes = {}
    if fichier(lg).exists():
        with fichier(lg).open(encoding="utf-8", newline="") as f:
            lignes = {r["cle"]: r for r in csv.DictReader(f)}
    for source, texte in traductions.items():
        cle = empreinte(source)
        lignes[cle] = {"cle": cle, "source": source, "texte": texte, "date": date.today().isoformat(),
                       "relu": lignes.get(cle, {}).get("relu", "")}
    with fichier(lg).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLONNES)
        w.writeheader()
        w.writerows(sorted(lignes.values(), key=lambda r: r["cle"]))
    lire.cache_clear()
    gabarits.cache_clear()


def en_attente(rapport):
    """{lg : {source : info}} : les blocs manquants qu'aucun passage n'a encore refusés (la traduction automatique les prend)."""
    refus = set()
    if DEFAUTS.exists():
        with DEFAUTS.open(encoding="utf-8", newline="") as f:
            refus = {(r["langue"], r["source"]) for r in csv.DictReader(f)}
    return {lg: {s: v for s, v in r["manquants"].items() if (lg, s) not in refus} for lg, r in rapport.items()}


def marquer(bloc):
    """« <a href>Carriacou</a>, île » -> (« ⟦0⟧Carriacou⟦1⟧, île », [balises]) ; entités HTML décodées."""
    balises = BALISE.findall(bloc)
    n = iter(range(len(balises)))
    return html.unescape(BALISE.sub(lambda m: f"⟦{next(n)}⟧", bloc)), balises


def demarquer(texte, balises, attribut=False):
    texte = html.escape(texte, quote=attribut)
    return MARQUEUR.sub(lambda m: balises[int(m.group(1))] if int(m.group(1)) < len(balises) else "", texte)


def traduisible(texte):
    """Un texte à traduire : il a des lettres, n'est ni un nom de langue ni un code (« English », « EN ») et ne porte pas
    de texte déjà dans une autre langue (balise en ligne lang="…")."""
    nu = MARQUEUR.sub("", texte).strip()
    return bool(LETTRE.search(nu)) and nu not in NOMS.values() and not re.fullmatch(r"[A-Z]{2}", nu) and ' lang="' not in texte


class Traducteur:
    """Traduit des pages dans une langue en relevant les blocs manquants : manquants = {source : {n, exemple}}."""

    def __init__(self, lg):
        self.lg, self.table, self.manquants = lg, lire(lg), {}
        self.page, self.vus, self.rates = None, 0, 0
        self.memo, self.journal = {}, None  # fragments déjà traduits (audit F-P5) ; blocs consultés par le fragment en cours
        self.trace = None  # blocs consultés par la page en cours : [(source, traduction ou None)] (cache, D105)

    def bloc(self, source):
        """La traduction d'un texte marqué, ou None (alors relevé comme manquant)."""
        if not traduisible(source):
            return source
        t = self.chercher(source)
        self.noter(source, t)
        return t

    def chercher(self, source):
        """La traduction d'un texte traduisible, ou None, sans rien relever."""
        t = self.table.get(empreinte(source))
        if t is None and NOMBRE.search(source):
            ns, modele = gabarits(self.lg).get(gabarit(source), (None, None))
            if modele is not None:
                nouveaux = dict(zip(ns, NOMBRE.findall(source)))
                t = NOMBRE.sub(lambda m: nouveaux.get(m.group(), m.group()), modele)
        return t

    def noter(self, source, t):
        """Un bloc consulté : compté, relevé s'il manque, inscrit au journal du fragment et à la trace de la page."""
        self.vus += 1
        if t is None:
            self.manque(source)
        for liste in (self.journal, self.trace):
            if liste is not None:
                liste.append((source, t))

    def manque(self, source):
        self.rates += 1
        m = self.manquants.setdefault(source, {"n": 0, "exemple": self.page})
        m["n"] += 1

    def fragment(self, fragment, attribut=False):
        """Un contenu de bloc (balises en ligne comprises) traduit, ou None. Les espaces des bords sont conservés. Un fragment
        déjà vu (libellés, menus, pied de page : la plupart reviennent sur chaque page) n'est pas retraduit ; ses blocs comptent
        comme s'il l'était (vus, ratés, manquants), la page est jugée de même."""
        cle = (fragment, attribut)
        if cle in self.memo:
            t, blocs = self.memo[cle]
            for source, traduction in blocs:
                self.noter(source, traduction)
            return t
        self.journal = []
        t = self._fragment(fragment, attribut)
        self.memo[cle], self.journal = (t, self.journal), None
        return t

    def _fragment(self, fragment, attribut):
        gauche = fragment[:len(fragment) - len(fragment.lstrip())]
        droite = fragment[len(fragment.rstrip()):]
        coeur = fragment.strip()
        if not coeur:
            return fragment
        if ' lang="' in coeur:
            return fragment  # texte déjà dans une autre langue (titre de vidéo, nom de langue)
        source, balises = marquer(coeur)
        # Un nom propre en <bdi> (« Services · <bdi>Tyrrel Bay</bdi> ») ne se traduit pas : « Services · ⟦0⟧§⟦1⟧ » sert pour
        # toutes les fiches (D084)
        noms = {}
        for k in range(len(balises) - 1):
            if balises[k] == "<bdi>" and balises[k + 1] == "</bdi>":
                m = re.search(rf"⟦{k}⟧(.*?)⟦{k + 1}⟧", source)
                if m:
                    noms[k] = m.group(1)
                    source = source[:m.start(1)] + "§" + source[m.end(1):]
        t = self.bloc(source)
        if t is not None and noms:
            t = re.sub(r"⟦(\d+)⟧§", lambda m: f"⟦{m.group(1)}⟧{noms.get(int(m.group(1)), '§')}", t)
        return None if t is None else gauche + demarquer(t, balises, attribut) + droite

    def html(self, page):
        """La page traduite, ou None s'il manque trop de blocs (tous les manquants de la page sont relevés). Quelques blocs
        manquants (au plus 3 et 2 % de la page) restent en français, marqués lang="fr" : une page déjà publiée ne disparaît
        pas pour un compteur ou un libellé neuf, qui sera traduit au passage suivant."""
        opaques, self.vus, self.rates = [], 0, 0

        def garder(m):
            opaques.append(m.group(0))
            return f"<!--§{len(opaques) - 1}-->"
        texte = OPAQUE.sub(garder, page)
        morceaux, sauter = BLOC.split(texte), False
        for i in range(0, len(morceaux), 2):
            if i:
                balise = morceaux[i - 1]
                sauter = bool(re.search(r'\slang="(?!fr\b)', balise)) and not balise.startswith("</")
            if sauter or not LETTRE.search(BALISE.sub("", morceaux[i])):
                continue
            t = self.initiale(morceaux[i], morceaux[i - 1] if i else "")
            if t is None:
                t = self.fragment(morceaux[i])
            if t is None:
                if i and not re.match(r"<(?:title|option|textarea)\b", morceaux[i - 1]):
                    coeur = morceaux[i].strip()
                    morceaux[i] = morceaux[i].replace(coeur, f'<span lang="fr">{coeur}</span>', 1)
            else:
                morceaux[i] = t
        texte = "".join(morceaux)
        texte = ATTRIBUTS.sub(self._attribut, texte)
        texte = META.sub(self._meta, texte)
        texte = re.sub(r"<!--§(\d+)-->", lambda m: self._opaque(opaques[int(m.group(1))]), texte)
        if self.rates > min(3, self.vus // 50):
            return None
        texte = texte.replace('<html lang="fr">', f'<html lang="{self.lg}">', 1)
        return texte.replace('<meta property="og:locale" content="fr_FR">',
                             f'<meta property="og:locale" content="{LOCALES[self.lg]}">', 1)

    def initiale(self, fragment, balise):
        """« <th title="janvier">J</th> » : l'initiale suit le nom traduit porté par la balise (ou reste telle quelle) ;
        None si le fragment n'est pas une initiale seule."""
        if not re.fullmatch(r"\s*[A-Z]\s*", fragment):
            return None
        m = re.search(r'\stitle="([^"]+)"', balise)
        if not m:
            return fragment
        t = self.bloc(html.unescape(m.group(1)))
        if t is None:
            return fragment
        return fragment.replace(fragment.strip(), t.strip()[:1].upper())

    def _attribut(self, m):
        if not LETTRE.search(m.group(2)):
            return m.group(0)
        t = self.fragment(html.unescape(m.group(2)), attribut=True)
        if t is None:
            return m.group(0)
        return f' {m.group(1)}="{t}"'

    def _meta(self, m):
        t = self.fragment(html.unescape(m.group(2)), attribut=True)
        if t is None:
            return m.group(0)
        return f"{m.group(1)}{t}{m.group(3)}"

    def _opaque(self, bloc):
        """Les données structurées sont traduites champ par champ ; le reste (scripts, SVG) passe tel quel."""
        if not bloc.startswith('<script type="application/ld+json">'):
            return bloc
        debut, fin = bloc.index(">") + 1, bloc.rindex("<")
        try:
            donnees = json.loads(bloc[debut:fin])
        except ValueError:
            return bloc
        return bloc[:debut] + json.dumps(self._ld(donnees), ensure_ascii=False) + bloc[fin:]

    def _ld(self, x, cle=None):
        if isinstance(x, dict):
            return {k: (self.lg if k == "inLanguage" else self._ld(v, k)) for k, v in x.items()}
        if isinstance(x, list):
            return [self._ld(v, cle) for v in x]
        if isinstance(x, str) and cle in CLES_LD and traduisible(x):
            t = self.bloc(x)
            return x if t is None else t
        return x

    def valeurs_json(self, obj, cles):
        """Traduit les valeurs textuelles des clés données d'un JSON (index de recherche, agenda) ; repli sur le français,
        le manque est relevé."""
        if isinstance(obj, dict):
            return {k: ((self.bloc(v) or v) if k in cles and isinstance(v, str) else self.valeurs_json(v, cles))
                    for k, v in obj.items()}
        if isinstance(obj, list):
            return [self.valeurs_json(v, cles) for v in obj]
        return obj


class Cache:
    """Pages traduites gardées d'une construction à l'autre (D105) : {(langue, empreinte de la page française) : (page traduite
    ou None, trace)}. La trace liste les blocs que la traduction a consultés avec leur traduction d'alors ; la page n'est
    reprise que si chacun se traduit encore de même, ses compteurs (vus, ratés, manquants) sont alors rejoués : la sortie et
    le rapport sont ceux d'une traduction refaite. L'empreinte couvre aussi le code de ce module. Une entrée inutilisée
    depuis RETENTION jours est effacée. PORTOLEA_CACHE_TRADUCTION=0 le coupe ; une base verrouillée par une autre
    construction aussi (on traduit alors tout, comme avant)."""
    RETENTION = 14

    def __init__(self, chemin=CACHE):
        self.base, self.repris, self.refaits = None, 0, 0
        self.code = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        if os.environ.get("PORTOLEA_CACHE_TRADUCTION") == "0":
            return
        try:
            chemin.parent.mkdir(parents=True, exist_ok=True)
            self.base = sqlite3.connect(chemin, timeout=30)
            self.base.execute("PRAGMA journal_mode=WAL")  # une autre construction lit pendant qu'on écrit
            self.base.execute("CREATE TABLE IF NOT EXISTS pages (lg TEXT, cle TEXT, texte BLOB, trace BLOB, vu INTEGER, "
                              "PRIMARY KEY (lg, cle))")
        except sqlite3.Error:
            self.base = None

    def traduire(self, tr, page):
        """`tr.html(page)`, repris du cache quand c'est possible."""
        if self.base is None:
            return tr.html(page)
        cle = hashlib.sha256((self.code + page).encode("utf-8")).hexdigest()
        try:
            ligne = self.base.execute("SELECT texte, trace FROM pages WHERE lg = ? AND cle = ?", (tr.lg, cle)).fetchone()
        except sqlite3.Error:
            ligne = None
        if ligne is not None:
            trace = json.loads(zlib.decompress(ligne[1]))
            if all(tr.chercher(source) == t for source, t in trace):
                tr.vus = tr.rates = 0
                for source, t in trace:
                    tr.noter(source, t)
                self._ecrire("UPDATE pages SET vu = ? WHERE lg = ? AND cle = ?", (date.today().toordinal(), tr.lg, cle))
                self.repris += 1
                return None if ligne[0] is None else zlib.decompress(ligne[0]).decode("utf-8")
        tr.trace = []
        texte = tr.html(page)
        trace, tr.trace = tr.trace, None
        self.refaits += 1
        self._ecrire("INSERT OR REPLACE INTO pages VALUES (?, ?, ?, ?, ?)",
                     (tr.lg, cle, None if texte is None else zlib.compress(texte.encode("utf-8")),
                      zlib.compress(json.dumps(trace, ensure_ascii=False).encode("utf-8")), date.today().toordinal()))
        return texte

    def _ecrire(self, sql, valeurs):
        try:
            self.base.execute(sql, valeurs)
        except sqlite3.Error:  # verrou d'une autre construction : on continue sans cache
            self.base = None

    def valider(self):
        """Enregistre les pages d’une langue : le verrou d’écriture ne dure pas toute la construction."""
        if self.base is None:
            return
        try:
            self.base.commit()
        except sqlite3.Error:
            self.base = None

    def fermer(self):
        if self.base is None:
            return
        try:
            self.base.execute("DELETE FROM pages WHERE vu < ?", (date.today().toordinal() - self.RETENTION,))
            self.base.commit()
            self.base.close()
        except sqlite3.Error:
            pass
        self.base = None


# ---- Chemins par langue ----

@lru_cache(maxsize=None)
def noms_zones():
    return json.loads(NOMS_ZONES.read_text(encoding="utf-8")) if NOMS_ZONES.exists() else {}


def libelle(cle_zone, lg):
    """Le nom d'une zone dans la langue : nom de navigation (D128), sinon Wikidata, ou None."""
    return NAVIGATION.get(cle_zone, {}).get(lg) or noms_zones().get(cle_zone, {}).get("libelles", {}).get(lg)


def chemins_zones(d, lg):
    """{clé de zone : chemin dans la langue}, même structure que les chemins français (page partagée, homonymes) ;
    seuls les noms changent. Deux zones qui se confondraient dans la langue gardent leur segment français."""
    import donnees  # même dossier
    if lg == PIVOT:
        return dict(d["chemins"])
    res, pris = {}, set()
    # Segment du pays : deux pays au même nom dans la langue (es : Saint-Martin et Sint Maarten → « san-martin ») gardent le français
    pays = {z["pays"]: d["chemins"][z["pays"]].strip("/").split("/")[1] for z in d["zones"]}
    traduit = {p: donnees.slug(libelle(p, lg)) if libelle(p, lg) else s for p, s in pays.items()}
    vus = defaultdict(int)
    for s in traduit.values():
        vus[s] += 1
    segment_pays = {p: s if vus[s] == 1 else pays[p] for p, s in traduit.items()}
    for z in d["zones"]:
        cle = z["ext_key"]
        fr = d["chemins"][cle]
        segments = fr.strip("/").split("/")[1:]  # sans la langue
        traduits = [segment_pays[z["pays"]]]
        if len(segments) > 1:
            s_fr, propre = segments[1], donnees.slug(donnees.nom_url(z))
            nom = libelle(cle, lg)
            nom = donnees.slug(nom) if nom else propre
            if s_fr == propre:
                s = nom
            elif s_fr.startswith(propre + "-"):
                suffixe = s_fr[len(propre) + 1:]
                parent = d["par_cle"].get(z.get("parent"))
                if parent and suffixe == donnees.slug(donnees.nom_url(parent)):
                    nom_parent = libelle(parent["ext_key"], lg)
                    suffixe = donnees.slug(nom_parent) if nom_parent else suffixe
                s = f"{nom}-{suffixe}"
            else:
                s = s_fr
            traduits.append(s)
        chemin = f"/{lg}/" + "/".join(traduits) + "/"
        propre_page = len(segments) == 1 or fr != d["chemins"][z["pays"]]
        if propre_page and chemin in pris and len(segments) > 1:
            chemin = f"/{lg}/{traduits[0]}/{segments[1]}/"
        if propre_page:
            pris.add(chemin)
        res[cle] = chemin
    return res


def correspondances(d, lg):
    """{chemin français : chemin dans la langue} des zones, hubs, lieux et du bassin."""
    import donnees
    if lg == PIVOT or lg in PARTIELLES:  # une langue partielle n'a pas de pages de zones ni de lieux
        return {}
    zones = chemins_zones(d, lg)
    corr = {d["chemins"][k]: v for k, v in zones.items()}
    for b in bassin.tous():  # D109 : les pages de chaque bassin, dont sa carte quand ce n'est pas le bassin courant
        segment_b = b["slug"][PIVOT]
        racine = f"/{PIVOT}/{segment_b}/"
        corr[racine] = f"/{lg}/{SEGMENTS[segment_b][lg]}/"
        for type_ in donnees.TYPES:
            segment = donnees.TYPES[type_][0]
            corr[f"{racine}{segment}/"] = f"{corr[racine]}{SEGMENTS[segment][lg]}/"
        if b["cle"] != donnees.B["cle"]:
            corr[f"{racine}carte/"] = f"{corr[racine]}{PAGES_TRADUITES['carte'][lg]}/"
        corr[f"{racine}preparer-sa-croisiere/"] = f"{corr[racine]}{PAGES_TRADUITES['preparer-sa-croisiere'][lg]}/"  # D125
    for cle, chemin in donnees.chemins_lieux(d["lieux"], zones, d["par_cle"]).items():
        corr[d["chemins_lieux"][cle]] = chemin
    pris = set(corr.values())
    for fr, traduits in PAGES_TRADUITES.items():
        cible = f"/{lg}/{traduits[lg]}/"
        if cible in pris:
            raise ValueError(f"{cible} : adresse déjà prise par une zone ou un lieu")
        corr[f"/{PIVOT}/{fr}/"] = cible
    return corr


def traduire_chemin(chemin, lg, corr):
    """Un chemin français -> le même dans la langue : par la table, sinon le préfixe seul change (pages fixes)."""
    if lg == PIVOT or not chemin.startswith("/fr/"):
        return chemin
    if chemin in corr:
        return corr[chemin]
    for fr in PREFIXES_TRADUITS:
        if chemin.startswith(f"/fr/{fr}/"):
            return prefixe(fr, lg) + chemin[len(f"/fr/{fr}/"):]
    return f"/{lg}/" + chemin[len("/fr/"):]


def traduire_chemins(texte, lg, corr):
    """Tous les chemins /fr/… d'un texte (liens relatifs ou absolus, données structurées comprises)."""
    return CHEMIN_FR.sub(lambda m: traduire_chemin(m.group(0), lg, corr), texte)


# ---- Site complet ----

def hreflang(versions, chemin_fr, site):
    """Les <link rel="alternate"> d'une page : ses versions publiées + x-default (anglais, sinon français ; la racine pour l'accueil)."""
    liens = [f'<link rel="alternate" hreflang="{lg}" href="{site}{c}">' for lg, c in versions.items()]
    defaut = "/" if chemin_fr == f"/{PIVOT}/" else versions.get(X_DEFAULT, versions[PIVOT])
    liens.append(f'<link rel="alternate" hreflang="x-default" href="{site}{defaut}">')
    return "\n".join(liens)


def bascule(texte, lg, versions, publiees=None):
    """Les liens de langue du sélecteur de l'en-tête et du pied (hreflang="xx") mènent à la même page dans cette langue, sinon
    à son accueil ; une langue dont l'accueil n'est pas publié n'a pas de lien. La langue courante devient la mention
    courante (et le code affiché par le sélecteur), le français redevient un lien."""
    def lien(m):
        xx = m.group(1)
        if xx in versions:
            cible = versions[xx]
        elif publiees is None or f"/{xx}/" in publiees:
            cible = f"/{xx}/"
        else:
            return ""
        return re.sub(r'href="[^"]*"', f'href="{cible}"', m.group(0), 1)
    texte = re.sub(r'(?:<li>)?<a [^>]*hreflang="(\w\w)"[^>]*>.*?</a>(?:</li>)?', lien, texte, flags=re.S)
    if lg != PIVOT:
        courant = re.compile(rf'<li><a href="[^"]*" lang="{lg}" hreflang="{lg}">([^<]*)</a></li>')
        texte = courant.sub(r'<li><span aria-current="true">\1</span></li>', texte)
        texte = texte.replace(f'<li><span aria-current="true">{NOMS[PIVOT]}</span></li>',
                              f'<li><a href="{versions.get(PIVOT, "/fr/")}" lang="fr" hreflang="fr">{NOMS[PIVOT]}</a></li>')
        texte = texte.replace('<span class="s-langues__code">FR</span>', f'<span class="s-langues__code">{lg.upper()}</span>', 1)
    return texte


def racine(site, publiees):
    """La page x-default à la racine : choix de langue, en anglais, vers les accueils publiés."""
    langues = [lg for lg in LANGUES if f"/{lg}/" in publiees]
    return "\n".join([  # la page racine est en anglais ; le site est mondial (D114), pas un seul bassin
        "<!doctype html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>Portolea — cruising guide: anchorages, ports and marinas</title>",
        '<meta name="description" content="Free worldwide cruising guide: anchorages, ports and marinas, with the seabed, '
        'the shelter, the rules and the services ashore. Choose your language.">',
        f'<link rel="canonical" href="{site}/">',
        *(f'<link rel="alternate" hreflang="{lg}" href="{site}/{lg}/">' for lg in langues),
        f'<link rel="alternate" hreflang="x-default" href="{site}/">',
        '<link rel="manifest" href="/assets/marque/manifest.webmanifest">',  # D135 : l'adresse racine est déclarable aux annuaires PWA
        '<link rel="stylesheet" href="/assets/site.css">', "</head>", "<body>",
        '<div class="n-scope s-page"><main id="contenu"><div class="s-contenu"><section class="s-section">',
        '<h1 class="t-h1">Portolea</h1>',
        '<p class="t-lead">A free cruising guide written by sailors, worldwide: anchorages, ports and marinas, with the '
        "seabed, the shelter, the rules and the services ashore.</p>",
        '<h2 class="t-h2">Choose your language</h2>', '<ul class="s-pied__liens">',
        *(f'  <li><a href="/{lg}/" lang="{lg}" hreflang="{lg}">{NOMS[lg]}</a></li>' for lg in langues),
        "</ul>", "</section></div></main></div>",
        # D135 : le service worker, sans site.js (13 Ko pour un choix de langue) ; script en ligne haché par build.securite()
        "<script>if ('serviceWorker' in navigator) addEventListener('load', function () { "
        "navigator.serviceWorker.register('/sw.js').catch(function () {}); });</script>",
        "</body>", "</html>", ""])


def chemin_de(fichier_html):
    """« fr/grenade/index.html » -> « /fr/grenade/ » ; « 404.html » -> « /404.html »."""
    return "/" + (fichier_html[:-len("index.html")] if fichier_html.endswith("/index.html") else fichier_html)


def titre_court(page):
    """Un titre traduit de plus de 60 caractères perd « | Portolea » (D084) : Google coupe au-delà et ajoute le nom du site."""
    def couper(m):
        titre = m.group(2)
        return m.group(1) + (titre[:-len(" | Portolea")] if len(html.unescape(titre)) > 60 and titre.endswith(" | Portolea") else titre) + m.group(3)
    page = re.sub(r'(<title>)([^<]*)(</title>)', couper, page, count=1)

    def resumer(m):  # une description traduite, plus longue que le français (≤ 155), coupée au mot à 160 caractères
        texte = html.unescape(m.group(2))
        if len(texte) <= 160:
            return m.group(0)
        return m.group(1) + html.escape(texte[:159].rsplit(" ", 1)[0].rstrip(" ,;:") + "…") + m.group(3)
    return re.sub(r'(<meta (?:name="description"|property="og:description") content=")([^"]*)(")', resumer, page)


def anciennes_adresses(versions, d, publiees, connues):
    """D124 : 301 de chaque adresse déjà publiée d'un lieu ou d'une zone vers son adresse actuelle dans la même langue
    (une zone réorganisée, un nom traduit autrement). connues = le registre {chemin : "l:clé" ou "z:clé"} des adresses
    publiées. Une adresse encore publiée ne redirige jamais. Renvoie (lignes de _redirects, registre à jour)."""
    ident = {c: f"z:{k}" for k, c in sorted(d["chemins"].items(), reverse=True)}  # page partagée : la première clé
    ident.update({c: f"l:{k}" for k, c in d["chemins_lieux"].items()})
    actuelles = {(ident[fr], lg): c for fr, v in versions.items() if fr in ident for lg, c in v.items()}
    fusion = {f"z:{k}": f"z:{v['fusion']}" for k, v in NAVIGATION.items() if "fusion" in v}  # D128 : zone fusionnée
    lignes = [f"{c} {actuelles[(fusion.get(i, i), c.split('/')[1])]} 301" for c, i in sorted(connues.items())
              if c not in publiees and actuelles.get((fusion.get(i, i), c.split("/")[1]), c) != c]
    return lignes, dict(sorted({**connues, **{c: i for (i, _), c in actuelles.items()}}.items()))


def enregistrer_adresses(registre=ADRESSES):
    """Écrit le registre mis à jour par la dernière construction (appelé par build.assembler, pas par les tests)."""
    if ADRESSES_A_JOUR and (not registre.exists() or json.loads(registre.read_text()) != ADRESSES_A_JOUR):
        registre.write_text(json.dumps(ADRESSES_A_JOUR, ensure_ascii=False, indent=0) + "\n")


def multilingue(fichiers, d, site, scripts):
    """Complète les fichiers du site (assemblés en français) par leurs versions dans les autres langues.

    Renvoie (fichiers, rapport) ; rapport = {lg : {"publiees": n, "omises": [chemins], "manquants": {source : {n, exemple}}}}.
    Pages omises : un bloc sans traduction. hreflang réciproque sur toutes les versions publiées ; sitemap par langue et index
    de sitemaps ; index de recherche, agenda et catalogue des textes des scripts par langue (les chemins /fr/ y deviennent ceux
    de la langue ; un seul jeu de scripts, D102) ;
    page racine x-default ; 404 par langue ; redirections des pages omises vers le français.
    """
    pages_fr = [c for c in fichiers if (c.startswith("fr/") or c == "404.html") and c.endswith(".html")]  # lues une à une (audit P-E1)
    brouillons = type(fichiers)() if not isinstance(fichiers, dict) else {}  # versions traduites avant la passe 2, sur disque comme `fichiers`
    versions = defaultdict(dict)  # chemin fr -> {lg : chemin lg}
    for c in pages_fr:
        versions[chemin_de(c)][PIVOT] = chemin_de(c)
    traduites, rapport, corrs, cache = {}, {}, {}, Cache()
    for lg in AUTRES:
        corr = corrs[lg] = correspondances(d, lg)
        tr, omises, partielles = Traducteur(lg), [], []
        utiles = None if lg not in PARTIELLES else {n for c in pages_fr if couvre(chemin_de(c), lg) for n in re.findall(r'src="/assets/([a-z0-9_-]+\.js)', fichiers[c])}
        tr.page, sources = "assets/textes.json", {nom: textes_js(script) for nom, script in scripts.items() if utiles is None or nom in utiles}
        if "zone.js" in sources:  # D115 : le genre des escales dans la bulle de la carte (x.s), libellés fixes traduits une fois
            sources["zone.js"] += [t for t in libelles_escales() if t not in sources["zone.js"]]
        if "itineraire-page.js" in sources:
            sources["itineraire-page.js"] += [t for t in textes_donnees(fichiers) if t not in sources["itineraire-page.js"]]
        textes = {x: t for x in dict.fromkeys(y for v in sources.values() for y in v) for t in [tr.bloc(x)] if t is not None}
        fichiers[f"assets/textes.{lg}.json"] = json.dumps(textes, ensure_ascii=False, separators=(",", ":"))
        for c in pages_fr:
            if not couvre(chemin_de(c), lg):  # langue partielle : la page reste en français, ses liens y mènent
                omises.append(chemin_de(c))
                continue
            tr.page = c
            t = cache.traduire(tr, fichiers[c])
            if t is None:
                omises.append(chemin_de(c))
                continue
            if tr.rates:
                partielles.append(chemin_de(c))
            cible = f"/{lg}/404.html" if c == "404.html" else traduire_chemin(chemin_de(c), lg, corr)
            t = traduire_chemins(t, lg, corr)
            # D102 : le catalogue des textes des scripts de la page (un seul jeu de scripts, la langue vient de la page)
            noms = re.findall(r'src="/assets/([a-z0-9_-]+\.js)', t)
            t = t.replace(BLOC_TEXTES, bloc_textes({x: textes[x] for n in noms for x in sources.get(n, ()) if x in textes}), 1)
            if lg not in PARTIELLES:  # une langue partielle garde l'index français (noms de lieux, adresses de fiches)
                t = t.replace('data-index="/assets/recherche.json', f'data-index="/assets/recherche.{lg}.json')
                t = t.replace('data-evenements="/assets/evenements.json', f'data-evenements="/assets/evenements.{lg}.json')
                t = re.sub(r'data-zones="/assets/(zones(?:-[a-z0-9-]+)?)\.json', rf'data-zones="/assets/\1.{lg}.json', t)  # carte d'un bassin (D060 lot B, D109)
            versions[chemin_de(c)][lg] = cible
            traduites[(lg, c)] = cible
            brouillons[f"{lg}/{c}"] = t
        cache.valider()
        rapport[lg] = {"publiees": len(pages_fr) - len(omises), "omises": omises, "partielles": partielles,
                       "manquants": tr.manquants}
        if lg in PARTIELLES:  # ni index de recherche, ni agenda, ni cartes, ni llms.txt dans la langue
            continue
        cartes = sorted(n[len("assets/"):-len(".json")] for n in fichiers if re.fullmatch(r"assets/zones(-[a-z0-9-]+)?\.json", n))  # une par bassin (D109)
        for nom, cles in (("recherche", {"s"}), ("evenements", {"n", "q", "v"}), *((n, set()) for n in cartes)):  # zones : noms de zones et chemins seulement
            if f"assets/{nom}.json" in fichiers:
                tr.page = f"assets/{nom}.json"
                obj = tr.valeurs_json(json.loads(fichiers[f"assets/{nom}.json"]), cles)
                if nom == "recherche" or nom.startswith("zones"):
                    noms = {}  # chemin français -> nom dans la langue ; le pays prime sur l'île qui partage sa page
                    for k, chemin in d["chemins"].items():
                        if libelle(k, lg) and chemin not in noms:
                            noms[chemin] = libelle(k, lg)
                    for item in obj:
                        if item.get("t", "zone") == "zone" and noms.get(item["u"]):
                            item["n"] = noms[item["u"]]
                fichiers[f"assets/{nom}.{lg}.json"] = traduire_chemins(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), lg, corr)
        if "llms.txt" in fichiers:
            tr.page = "llms.txt"
            lignes = [tr.fragment(ligne) for ligne in fichiers["llms.txt"].split("\n")]
            if all(ligne is not None for ligne in lignes):
                fichiers[f"{lg}/llms.txt"] = traduire_chemins(html.unescape("\n".join(lignes)), lg, corr)  # texte brut, pas HTML
    # Passe 2 : hreflang, liens de langue, liens vers une page omise -> français, écriture
    cache.fermer()
    print(f"Traductions : {cache.repris} pages reprises du cache, {cache.refaits} traduites", file=sys.stderr)
    publiees = {c for v in versions.values() for c in v.values()}
    for c in pages_fr:
        texte, v = fichiers[c], versions[chemin_de(c)]
        if c != "404.html":
            texte = texte.replace('<link rel="canonical"', hreflang(v, chemin_de(c), site) + '\n<link rel="canonical"', 1)
        fichiers[c] = bascule(texte, PIVOT, v, publiees)
    fichiers["fr/404.html"] = fichiers["404.html"]
    for (lg, c), cible in traduites.items():
        t, v = brouillons.pop(f"{lg}/{c}"), versions[chemin_de(c)]
        if c != "404.html":
            t = t.replace('<link rel="canonical"', hreflang(v, chemin_de(c), site) + '\n<link rel="canonical"', 1)
        t = bascule(t, lg, v, publiees)
        t = titre_court(t)
        omises = {traduire_chemin(o, lg, corrs[lg]): o for o in rapport[lg]["omises"]}
        if omises:
            t = re.sub(r'href="([^"]*)"', lambda m: f'href="{omises.get(m.group(1), m.group(1))}"', t)
        fichiers[cible.lstrip("/") + ("index.html" if cible.endswith("/") else "")] = t
    # Sitemaps : un par langue, un index
    entrees = re.findall(r"<loc>([^<]+)</loc><lastmod>([^<]*)</lastmod>", fichiers.get("sitemap.xml", ""))
    plans = []
    for lg in LANGUES:
        urls = [(site + versions[u[len(site):]][lg], m) for u, m in entrees if lg in versions.get(u[len(site):], {})]
        for n in range(0, len(urls), SITEMAP_MAX):  # un sitemap ne dépasse pas 50 000 URL : sitemap-en.xml, sitemap-en-2.xml…
            nom = f"sitemap-{lg}.xml" if n == 0 else f"sitemap-{lg}-{n // SITEMAP_MAX + 1}.xml"
            plans.append(nom)
            fichiers[nom] = "\n".join(
                ['<?xml version="1.0" encoding="UTF-8"?>', '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
                + [f"  <url><loc>{html.escape(u)}</loc><lastmod>{m}</lastmod></url>" for u, m in urls[n:n + SITEMAP_MAX]] + ["</urlset>", ""])
    if plans:
        fichiers["sitemap.xml"] = "\n".join(
            ['<?xml version="1.0" encoding="UTF-8"?>', '<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
            + [f"  <sitemap><loc>{site}/{nom}</loc></sitemap>" for nom in plans] + ["</sitemapindex>", ""])
    if "robots.txt" in fichiers:
        lignes = fichiers["robots.txt"].split("\n")
        for lg in AUTRES:
            if rapport[lg]["publiees"] and "Disallow: /fr/proposer-un-lieu/" in lignes:
                i = lignes.index("Disallow: /fr/proposer-un-lieu/") + 1
                lignes[i:i] = [f"Disallow: /{lg}/proposer-un-lieu/"]
        fichiers["robots.txt"] = "\n".join(lignes)
    fichiers["index.html"] = racine(site, publiees)
    for c in [c for c in fichiers if c.startswith(f"{PIVOT}/") and c.endswith(".html")]:  # après traduction : les clés restent
        fichiers[c] = titre_court(fichiers[c])
    redirections = [ligne for ligne in fichiers.get("_redirects", "").split("\n") if ligne and not ligne.startswith("/ ")]
    for lg in AUTRES:
        if not rapport[lg]["publiees"]:
            redirections.append(f"/{lg}/* /fr/:splat 302")
            continue
        for fr in PAGES_TRADUITES:  # D108 : l'ancienne adresse (segment français) vers la traduite, avec ou sans « / » final
            if f"/{PIVOT}/{fr}/" not in versions:
                continue
            cible, code = versions[f"/{PIVOT}/{fr}/"].get(lg), 301
            if not cible:  # page omise dans la langue : vers le français, comme les autres pages omises
                cible, code = f"/{PIVOT}/{fr}/", 302
            redirections += [f"/{lg}/{fr}/ {cible} {code}", f"/{lg}/{fr} {cible} {code}"]
        for fr in PREFIXES_TRADUITS:  # D120 lot 8 : /en/equipiers/… → /en/crew/…
            if f"/{PIVOT}/{fr}/" in versions and prefixe(fr, lg) != f"/{lg}/{fr}/":
                redirections.append(f"/{lg}/{fr}/* {prefixe(fr, lg)}:splat 301")
    global ADRESSES_A_JOUR
    connues = json.loads(ADRESSES.read_text()) if ADRESSES.exists() else {}
    anciennes, ADRESSES_A_JOUR = anciennes_adresses(versions, d, publiees, connues)
    redirections += anciennes  # D124 : les 301 des adresses déjà publiées passent avant les 302 des pages omises
    completes = COMPLETES[1:] or AUTRES
    statiques = sum(1 for r in redirections if "*" not in r.split()[0])  # Cloudflare : 2 000 fixes, 100 avec « * » à part
    reste = max(0, 2000 - statiques) // len(completes)  # les pages omises prennent la place laissée sous la limite
    for lg in AUTRES:
        if rapport[lg]["publiees"] and lg not in PARTIELLES:
            redirections += [f"{traduire_chemin(o, lg, corrs[lg])} {o} 302" for o in rapport[lg]["omises"][:min(reste, 1900 // len(completes))]]
    statiques = sum(1 for r in redirections if "*" not in r.split()[0])
    if statiques > 2000:  # limite de Cloudflare Pages pour les redirections fixes
        print(f"_redirects : {statiques} lignes fixes, au-delà de 2 000 Cloudflare ignore la suite", file=sys.stderr)
    fichiers["_redirects"] = "\n".join(redirections) + "\n"
    if "llms.txt" in fichiers:
        fichiers["fr/llms.txt"] = fichiers["llms.txt"]
        if f"{X_DEFAULT}/llms.txt" in fichiers:
            fichiers["llms.txt"] = fichiers[f"{X_DEFAULT}/llms.txt"]
    return fichiers, rapport
