"""Flotte d'une entreprise tirée de son site web (D055, docs/COMPTE-ENTREPRISE.md § Flotte).

Usage : python3 etl/flotte_entreprise.py                              (traite la file flotte_analyses de Supabase)
        python3 etl/flotte_entreprise.py --site https://www.exemple.com  (essai sans base : affiche ce qui serait proposé)
Clés (.env ou environnement) : PORTOLEA_SUPABASE_URL, PORTOLEA_SUPABASE_SERVICE (lit la file, écrit les propositions).
Parcours poli : robots.txt respecté, 40 pages au plus du même site, une requête par seconde, robot identifié ; les pages qui
parlent de flotte ou de bateaux d'abord. Reconnaissance sans IA : les modèles du catalogue site/contenu/modeles-bateaux.json
(nom et alias), l'année écrite à côté, la fiche détaillée quand la page est celle d'un seul modèle. Ne garde ni photo, ni nom
de bateau, ni texte : seulement des faits. Les bateaux trouvés sont « proposés » ; le pro les valide dans son espace.
Requêtes par curl (urllib échoue en TLS sur certains serveurs avec le Python du système).
"""
import argparse
import html.parser
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlparse
from urllib.robotparser import RobotFileParser

RACINE = Path(__file__).resolve().parent.parent
CATALOGUE = RACINE / "site/contenu/modeles-bateaux.json"
ROBOT = "PortoleaBot"
AGENT = f"{ROBOT}/1.0 (+https://portolea.com/fr/contact/ ; analyse de flotte demandée par l'entreprise)"
PAGES_MAX = 40
PAUSE = 1.0                      # secondes entre deux requêtes
MOTS_FLOTTE = ("flotte", "fleet", "bateau", "boat", "yacht", "catamaran", "voilier", "sailboat", "sailing", "monocoque", "monohull",
               "location", "charter", "rental", "alquiler", "barco", "velero", "flota")
EXCLUS = re.compile(r"\.(jpe?g|png|gif|webp|svg|avif|pdf|zip|mp4|mov|css|js|ico|xml|json)(\?|$)", re.I)
ANNEE = re.compile(r"\b(19[89]\d|20[0-4]\d)\b")
# Une année de saison ou de tarif (« avril 2026 », « 7 jours 2027 ») n'est pas une année de construction.
SAISON = re.compile(r"\b(janvier|fevrier|mars|avril|mai|juin|juillet|aout|septembre|octobre|novembre|decembre|january|february|march|april|"
                    r"may|june|july|august|september|october|november|december|enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
                    r"septiembre|octubre|noviembre|diciembre|saison|season|temporada|jours?|days?|nuits?|nights?|semaines?|weeks?|"
                    r"tarifs?|prix|price|rates?|promo\w*|offre|depart|arrivee|du|au|a partir|\w*embre|\w*vrier|\w*anvier|vacances|noel|paques|toussaint|holidays?|christmas|easter|navidad)\b")
# Fiche détaillée : (clé, motif, minimum, maximum). Nombre décimal à virgule ou point, unité facultative selon le cas.
NOMBRE = r"(\d{1,4}(?:[.,]\d{1,2})?)"
MULTIPLE = r"(?:([1-4]) ?[x×] ?)?"            # « 2 × 300 l » : deux réservoirs
FICHE = (
    ("longueur_m", rf"\b(?:longueur(?: hors[- ]tout)?|length(?: overall)?|loa|eslora)\W{{0,25}}?{NOMBRE}\s*m\b", 5, 40),
    ("largeur_m", rf"\b(?:largeur|beam|width|manga|bau)\W{{0,25}}?{NOMBRE}\s*m\b", 1.5, 15),
    ("tirant_m", rf"\b(?:tirant d.eau|draft|draught|calado)\W{{0,25}}?{NOMBRE}\s*m\b", 0.3, 4),
    ("cabines", r"\b(?:(\d{1,2}) ?(?:cabines?|cabins?|camarotes?)\b|(?:cabines?|cabins?|camarotes?)\W{0,15}?(\d{1,2})\b)", 1, 12),
    ("couchettes", r"\b(?:(\d{1,2}) ?(?:couchettes?|berths?|literas?|places? (?:pour )?dormir)\b|(?:couchettes?|berths?|sleeps?|literas?)\W{0,15}?(\d{1,2})\b)", 2, 24),
    ("salles_eau", r"\b(?:(\d{1,2}) ?(?:salles? d.eau|salles? de bains?|heads|bathrooms?|banos?|toilettes|wc)\b|(?:salles? d.eau|heads|bathrooms?)\W{0,15}?(\d{1,2})\b)", 1, 10),
    ("eau_l", rf"\b(?:reservoirs? d.eau|eau douce|eau|fresh ?water|water|agua)\W{{0,20}}?{MULTIPLE}{NOMBRE}\s*(?:l|litres?|liters?)\b", 50, 3000),
    ("gasoil_l", rf"\b(?:gasoil|gazole|carburant|diesel|fuel|combustible)\W{{0,20}}?{MULTIPLE}{NOMBRE}\s*(?:l|litres?|liters?)\b", 50, 5000),
)
# Modèles hors catalogue (demande du fondateur, 26/11/2026) : un chantier connu suivi d'un numéro de modèle plausible.
# (chantier tel qu'écrit, nom affiché devant le numéro, constructeur, type, numéro). Ajoutés au catalogue « à vérifier ».
FP = "saba|astrea|elba|tanna|isla|lucia|saona|alegria|aura|samana|helia|lipari|orana|bahia|belize|lavezzi|mahe|athena|venezia|ipanema|salina|galathea|victoria|eleuthera|tobago"
CHANTIERS = (
    (r"lagoon", "Lagoon", "Lagoon", "cata", r"3[7-9]|[4-7]\d|80|[4-7]\d0"),
    (r"bali", "Bali", "Bali", "cata", r"[45][.,]\d"),
    (r"leopard", "Leopard", "Leopard", "cata", r"3[89]|[45]\d"),
    (r"excess", "Excess", "Excess", "cata", r"1\d"),
    (r"nautitech", "Nautitech", "Nautitech", "cata", r"[45]\d"),
    (r"catana", "Catana", "Catana", "cata", r"[4-6]\d"),
    (r"outremer", "Outremer", "Outremer", "cata", r"[45]\d"),
    (r"seawind", "Seawind", "Seawind", "cata", r"1[0-6]\d0"),
    (rf"(?:fountaine pajot |fp )?(?:{FP})", None, "Fountaine Pajot", "cata", r"3[6-9]|[4-8]\d"),
    (r"(?:beneteau )?oceanis(?: yacht)?", "Beneteau Oceanis", "Beneteau", "mono", r"[3-6]\d(?:[.,]\d)?"),
    (r"(?:jeanneau )?sun odyssey", "Jeanneau Sun Odyssey", "Jeanneau", "mono", r"3\d{1,2}|4\d{1,2}|5\d{1,2}"),
    (r"dufour(?: grand large)?", "Dufour", "Dufour", "mono", r"[3-5]\d{2}|[3-6]\d"),
    (r"bavaria(?: cruiser| c)?", None, "Bavaria", "mono", r"[3-5]\d"),
    (r"hanse", "Hanse", "Hanse", "mono", r"[3-6]\d{2}"),
    (r"elan(?: impression)?", "Elan", "Elan", "mono", r"[3-5]\d{1,2}"),
    (r"dehler", "Dehler", "Dehler", "mono", r"[34]\d"),
)
SUFFIXES = {"s2": "S2", "f": "F", "s": "S", "open": "Open", "fly": "Fly", "pc": "PC", "powercat": "PC"}
INCONNU = [(re.compile(rf"(?<![a-z0-9])({motif})[ -]?({numero})(?:[ -]?(s2|open|fly|powercat|pc|f|s))?"
                       r"(?![a-z0-9]|[.,]\d| ?(?:jours?|nuits?|days?|nights?|personnes?|pers|pax|guests?|cabines?|cabins?|m\b|ft|pieds|eur|h\b|%))"),
            affiche, constructeur, type_) for motif, affiche, constructeur, type_, numero in CHANTIERS]
MOTEURS = re.compile(r"\b([1-4])\s*[x×]\s*(\d{2,4})\s*(?:cv|hp|ch)\b")


def normaliser(texte):
    """Minuscules sans accents, espaces simples, une ligne par bloc de la page : la forme sur laquelle on cherche."""
    t = unicodedata.normalize("NFKD", (texte or "").replace("’", "'").replace("×", "x")).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"[^\S\n]+", " ", t)
    return re.sub(r" ?\n[\s]*", "\n", t).strip()


def motif_modele(nom):
    """« Bali 4.6 » → bali[ -]?4[.,]6, sans chiffre derrière (« Lagoon 42 » ne prend pas « Lagoon 420 »)."""
    parties = [re.escape(p).replace(r"\.", "[.,]") for p in normaliser(nom).split(" ")]
    return re.compile(r"(?<![a-z0-9])" + r"[ -]?".join(parties) + r"(?![a-z0-9]|[.,]\d)")


def charger_catalogue(chemin=CATALOGUE):
    modeles = json.loads(Path(chemin).read_text(encoding="utf-8"))
    for m in modeles:
        m["motifs"] = [motif_modele(n) for n in [m["nom"], *m.get("alias", [])]]
    return modeles


class Page(html.parser.HTMLParser):
    """Texte visible, titre, premier h1 et liens d'une page ; scripts et styles ignorés."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.morceaux, self.liens, self.titre, self.h1 = [], [], "", ""
        self._ignore, self._balise, self._lien = 0, None, None

    def handle_starttag(self, balise, attrs):
        if balise in ("script", "style", "noscript", "svg", "template"):
            self._ignore += 1
        self._balise = balise
        if balise == "a":
            self._lien = [dict(attrs).get("href") or "", ""]
        if balise in ("br", "p", "li", "td", "th", "tr", "div", "h1", "h2", "h3", "h4", "dt", "dd", "section"):
            self.morceaux.append("\n")

    def handle_endtag(self, balise):
        if balise in ("script", "style", "noscript", "svg", "template") and self._ignore:
            self._ignore -= 1
        if balise == "a" and self._lien:
            self.liens.append(tuple(self._lien))
            self._lien = None

    def handle_data(self, donnees):
        if self._ignore:
            return
        if self._balise == "title" and not self.titre:
            self.titre = donnees.strip()
        elif self._balise == "h1" and not self.h1 and donnees.strip():
            self.h1 = donnees.strip()
        self.morceaux.append(donnees)
        if self._lien is not None:
            self._lien[1] += donnees

    def texte(self):
        return re.sub(r"[ \t\r\f\v]+", " ", "".join(self.morceaux))


def lire_page(contenu):
    p = Page()
    p.feed(contenu)
    return p


def telecharger(url):
    """(code, type, adresse finale, contenu) par curl ; code 0 si le serveur ne répond pas."""
    r = subprocess.run(["curl", "-s", "-L", "--max-redirs", "4", "-m", "20", "--max-filesize", "3000000", "-A", AGENT,
                        "-w", "\n%{http_code} %{url_effective} %{content_type}", url], capture_output=True)
    corps, _, fin = r.stdout.rpartition(b"\n")
    morceaux = fin.decode("utf-8", "replace").split(" ", 2) + ["", "", ""]
    code = int(morceaux[0]) if morceaux[0].isdigit() else 0
    return code, morceaux[2], morceaux[1] or url, corps.decode("utf-8", "replace")


def hote(url):
    return (urlparse(url).hostname or "").lower().removeprefix("www.")


def robots(site, lire=telecharger):
    """Règles robots.txt du site ; sans fichier lisible, tout est permis (usage courant)."""
    rp = RobotFileParser()
    code, _, _, corps = lire(urljoin(site, "/robots.txt"))
    rp.parse(corps.splitlines() if code == 200 else [])
    return rp


def priorite(href, ancre):
    """Plus c'est petit, plus tôt on lit : pages de flotte et de bateaux d'abord."""
    t = normaliser(href + " " + ancre)
    return -sum(m in t for m in MOTS_FLOTTE)


def trouver(texte, catalogue):
    """[(modèle, début, fin)] des modèles cités ; le nom le plus long l'emporte quand deux se chevauchent (« Lagoon 450 F »)."""
    vus = []
    for m in catalogue:
        for motif in m["motifs"]:
            for x in motif.finditer(texte):
                vus.append((x.start(), x.end(), m))
    vus.sort(key=lambda v: (v[0], -(v[1] - v[0])))
    gardes, fin = [], -1
    for debut, f, m in vus:
        if debut >= fin:
            gardes.append((m, debut, f))
            fin = f
    return gardes


def fiche_detaillee(texte):
    """Les chiffres d'une page de bateau, dans leurs bornes plausibles ; rien d'autre."""
    fiche = {}
    for cle, motif, mini, maxi in FICHE:
        x = re.search(motif, texte)
        if not x:
            continue
        groupes = [g for g in x.groups() if g]
        valeur = float(groupes[-1].replace(",", ".")) * (int(groupes[0]) if len(groupes) == 2 else 1)
        if mini <= valeur <= maxi:
            fiche[cle] = int(valeur) if cle in ("cabines", "couchettes", "salles_eau", "eau_l", "gasoil_l") else round(valeur, 2)
    x = MOTEURS.search(texte)
    if x:
        fiche["moteurs"] = f"{x.group(1)} × {x.group(2)} ch"
    return fiche


def annees_construction(texte, debut, fin):
    """Les années de texte[debut:fin] qui peuvent être celles du bateau : passées ou en cours, sans mot de saison juste avant."""
    return [x.group(1) for x in ANNEE.finditer(texte, debut, fin)
            if int(x.group(1)) <= time.gmtime().tm_year and not SAISON.search(texte[max(0, x.start() - 25):x.start()])]


def slug(texte):
    return re.sub(r"[^a-z0-9]+", "-", normaliser(texte)).strip("-")[:60]


def modeles_inconnus(texte, catalogue):
    """Modèles cités hors catalogue : [(entrée de catalogue à vérifier, début)]. Le texte d'un modèle connu n'est pas relu."""
    connus = [(d, f) for _, d, f in trouver(texte, catalogue)]
    noms = {normaliser(n) for m in catalogue for n in [m["nom"], *m.get("alias", [])]}
    o, vus = [], set()
    for motif, affiche, constructeur, type_ in INCONNU:
        for x in motif.finditer(texte):
            if any(d < x.end() and x.start() < f for d, f in connus):
                continue
            chantier = (affiche or x.group(1).title()).replace("Fp ", "Fountaine Pajot ")
            if constructeur == "Fountaine Pajot" and not chantier.startswith("Fountaine Pajot"):
                chantier = "Fountaine Pajot " + chantier
            suffixe = SUFFIXES.get(x.group(3) or "", "")
            nom = f"{chantier} {x.group(2).replace(',', '.')}" + (f" {suffixe}" if suffixe else "")
            type_m = "moteur_semi" if suffixe == "PC" else type_
            if normaliser(nom) in noms or nom in vus:
                continue
            vus.add(nom)
            ecrit = " ".join(w.capitalize() for w in x.group(0).split())  # la forme du site (« Oceanis 40 ») devient un alias
            alias = [] if normaliser(ecrit) == normaliser(nom) else [ecrit]
            o.append(({"cle": slug(nom), "nom": nom, "constructeur": constructeur, "type": type_m, "alias": alias, "longueur_m": None,
                       "largeur_m": None, "tirant_m": None, "tirant_court_m": None, "annees": None, "a_verifier": True,
                       "motifs": [motif_modele(n) for n in [nom, *alias]]}, x.start()))
    return o


def ajouter_au_catalogue(catalogue, url, texte, entete):
    """Ajoute à la liste les modèles inconnus de la page (D055, « à vérifier ») ; chiffres de la page s'il s'agit de sa fiche."""
    nouveaux = []
    for m in catalogue:  # page propre d'un modèle ajouté plus tôt dans l'analyse : ses chiffres
        if m.get("_nouveau") and m.get("longueur_m") is None and any(x.search(entete) for x in m["motifs"]):
            fiche = fiche_detaillee(texte)
            m.update({k: fiche[k] for k in ("longueur_m", "largeur_m", "tirant_m") if k in fiche})
    for m, _ in modeles_inconnus(texte, catalogue):
        if any(c["cle"] == m["cle"] for c in catalogue):
            continue
        if any(x.search(entete) for x in m["motifs"]):
            fiche = fiche_detaillee(texte)
            m.update({k: fiche[k] for k in ("longueur_m", "largeur_m", "tirant_m") if k in fiche})
        m["source"] = url[:300]
        m["doute"] = (f"Ajouté automatiquement le {time.strftime('%d/%m/%Y')} depuis {hote(url)} : modèle reconnu par son chantier ; "
                      "chiffres du site du loueur ou absents, à vérifier chez le chantier.")
        catalogue.append(m)
        nouveaux.append(m)
    return nouveaux


def enregistrer_catalogue(catalogue, chemin=CATALOGUE):
    """Ajoute à la fin du fichier les modèles trouvés pendant l'analyse ; les autres entrées ne sont jamais réécrites."""
    nouveaux = [{k: v for k, v in m.items() if k not in ("motifs", "_nouveau")} for m in catalogue if m.get("_nouveau")]
    if not nouveaux:
        return 0
    actuel = json.loads(Path(chemin).read_text(encoding="utf-8"))
    connus = {m["cle"] for m in actuel}
    ajout = [m for m in nouveaux if m["cle"] not in connus]
    if ajout:
        Path(chemin).write_text(json.dumps(actuel + ajout, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return len(ajout)


def analyser_page(url, contenu, catalogue):
    """Propositions d'une page : modèle, année proche, et la fiche si la page ne parle que d'un modèle (titre ou h1)."""
    p = lire_page(contenu)
    texte = normaliser(p.texte())
    entete = normaliser(p.titre + " " + p.h1)
    for m in ajouter_au_catalogue(catalogue, url, texte, entete):
        m["_nouveau"] = True
    cites = trouver(texte, catalogue)
    seul = {m["cle"] for m, _, _ in trouver(entete, catalogue)}
    fiche = fiche_detaillee(texte) if len(seul) == 1 else {}
    o = []
    for x, (m, debut, fin) in enumerate(cites):
        # l'année écrite juste après le modèle, sur sa ligne, avant le modèle suivant
        borne = min([fin + 60, cites[x + 1][1] if x + 1 < len(cites) else len(texte)] + [k for k in [texte.find("\n", fin)] if k >= 0])
        annees = annees_construction(texte, fin, borne) or (annees_construction(entete, 0, len(entete)) if m["cle"] in seul else [])
        annee = int(annees[0]) if annees else None
        o.append({"modele_cle": m["cle"], "modele": m["nom"], "annee": annee, "type": m["type"],
                  "fiche": fiche if m["cle"] in seul else {}, "source_url": url[:300]})
    return o, p.liens


def fusionner(propositions, catalogue):
    """Un bateau par (modèle, année) ; la fiche la plus complète gagne ; sans année, seulement si aucune année n'est connue."""
    par = {}
    for b in propositions:
        cle = (b["modele_cle"], b["annee"])
        if cle not in par or len(b["fiche"]) > len(par[cle]["fiche"]):
            par[cle] = b
    avec_annee = {k[0] for k in par if k[1]}
    gardes = [b for k, b in par.items() if k[1] or k[0] not in avec_annee]
    ref = {m["cle"]: m for m in catalogue}
    for b in gardes:  # longueur et tirant : ceux de la page s'il y en a, sinon ceux du chantier
        m = ref[b["modele_cle"]]
        b["longueur_m"] = b["fiche"].pop("longueur_m", None) or m.get("longueur_m")
        b["tirant_m"] = b["fiche"].pop("tirant_m", None) or m.get("tirant_m")
        if m.get("largeur_m") and "largeur_m" not in b["fiche"]:
            b["fiche"]["largeur_m"] = m["largeur_m"]
    return sorted(gardes, key=lambda b: (b["modele"], b["annee"] or 0))


def parcourir(site, catalogue, lire=telecharger, pause=PAUSE, pages_max=PAGES_MAX):
    """(propositions, pages lues) : site du même hôte, robots.txt respecté, pages de flotte d'abord."""
    if not re.match(r"^https?://", site or ""):
        raise ValueError("adresse du site invalide")
    regles, origine = robots(site, lire), hote(site)
    a_lire, vues, propositions, lues = [(0, 0, site)], {urldefrag(site)[0]}, [], 0
    while a_lire and lues < pages_max:
        a_lire.sort()
        _, profondeur, url = a_lire.pop(0)
        if not regles.can_fetch(ROBOT, url):
            continue
        time.sleep(pause)
        code, type_, finale, contenu = lire(url)
        lues += 1
        if code != 200 or "html" not in (type_ or "html") or hote(finale) != origine:
            continue
        trouves, liens = analyser_page(finale, contenu, catalogue)
        propositions += trouves
        if profondeur >= 3:
            continue
        for href, ancre in liens:
            cible = urldefrag(urljoin(finale, href.strip()))[0]
            if (cible in vues or not cible.startswith(("http://", "https://")) or hote(cible) != origine or EXCLUS.search(cible)):
                continue
            vues.add(cible)
            a_lire.append((priorite(cible, ancre), profondeur + 1, cible))
    return fusionner(propositions, catalogue), lues


# ---- Supabase (clé de service) ----
def reglage(nom):
    """Variable d'environnement, sinon sa ligne NOM=… dans .env (hors Git)."""
    if os.environ.get(nom):
        return os.environ[nom]
    env = RACINE / ".env"
    for ligne in env.read_text(encoding="utf-8").splitlines() if env.exists() else []:
        if ligne.startswith(f"{nom}="):
            return ligne.split("=", 1)[1].strip().strip('"')
    return ""


def configuration():
    return {"url": reglage("PORTOLEA_SUPABASE_URL").rstrip("/"), "service": reglage("PORTOLEA_SUPABASE_SERVICE")}


def appeler(config, chemin, methode="GET", corps=None):
    cmd = ["curl", "-s", "-m", "30", "-X", methode, "-H", f"apikey: {config['service']}", "-H", "Content-Type: application/json",
           "-H", "Prefer: return=representation"]
    if config["service"].startswith("eyJ"):  # ancienne clé service_role (JWT)
        cmd += ["-H", f"Authorization: Bearer {config['service']}"]
    if corps is not None:
        cmd += ["--data-binary", json.dumps(corps)]
    r = subprocess.run(cmd + [config["url"] + chemin], capture_output=True, text=True)
    donnees = json.loads(r.stdout) if r.stdout.strip() else None
    if isinstance(donnees, dict) and donnees.get("code"):
        raise RuntimeError(donnees.get("message") or donnees["code"])
    return donnees


def nouveaux(propositions, existants):
    """Les propositions absentes de la flotte (même modèle et même année, sans tenir compte de la casse)."""
    connus = {(e["modele"].lower(), e.get("annee") or 0) for e in existants}
    return [b for b in propositions if (b["modele"].lower(), b["annee"] or 0) not in connus]


def traiter_file(config, catalogue, lire=telecharger, pause=PAUSE, chemin=CATALOGUE):
    file = appeler(config, "/rest/v1/flotte_analyses?statut=eq.a_faire&select=id,entreprise_id,entreprises(site_web,analyse_site)&order=demande_le")
    for a in file or []:
        filtre = f"/rest/v1/flotte_analyses?id=eq.{a['id']}"
        appeler(config, filtre, "PATCH", {"statut": "en_cours"})
        e = a.get("entreprises") or {}
        fin = {"statut": "fini", "fini_le": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        try:
            if not e.get("analyse_site") or not e.get("site_web"):
                fin.update(pages=0, trouves=0, message="Analyse du site désactivée ou site web absent.")
            else:
                propositions, lues = parcourir(e["site_web"], catalogue, lire, pause)
                existants = appeler(config, f"/rest/v1/flotte?entreprise_id=eq.{a['entreprise_id']}&select=modele,annee")
                ajout = [dict(b, entreprise_id=a["entreprise_id"], source="site", statut="propose") for b in nouveaux(propositions, existants)]
                if ajout:
                    appeler(config, "/rest/v1/flotte", "POST", ajout)
                fin.update(pages=lues, trouves=len(propositions),
                           message=f"{len(ajout)} nouveau(x) bateau(x) proposé(s)." if propositions else "Aucun modèle connu trouvé sur le site.")
        except Exception as x:  # un site injoignable ne bloque pas la file
            fin.update(statut="erreur", message=str(x)[:300])
        appeler(config, filtre, "PATCH", fin)
        print(f"analyse {a['id']} : {fin['statut']}, {fin.get('message', '')}")
    n = enregistrer_catalogue(catalogue, chemin)
    if n:
        print(f"{n} modèle(s) ajouté(s) au catalogue, à vérifier : {CATALOGUE.relative_to(RACINE)}")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--site", help="essai sur un site, sans base")
    args = ap.parse_args()
    catalogue = charger_catalogue()
    if args.site:
        propositions, lues = parcourir(args.site, catalogue)  # essai : le catalogue n'est pas réécrit
        nouveaux = [m["nom"] for m in catalogue if m.get("_nouveau")]
        print(json.dumps({"pages": lues, "bateaux": propositions, "modeles_hors_catalogue": nouveaux}, ensure_ascii=False, indent=2))
        return
    config = configuration()
    if not config["url"] or not config["service"]:
        sys.exit("Ajoutez PORTOLEA_SUPABASE_URL et PORTOLEA_SUPABASE_SERVICE (clé de service) à .env ou à l'environnement.")
    traiter_file(config, catalogue)


if __name__ == "__main__":
    main()
