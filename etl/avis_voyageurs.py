"""Avis officiels aux voyageurs, par pays et par région : France, États-Unis, Royaume-Uni, Canada.

Chaque avis est ramené à une échelle commune de 1 à 4 (NIVEAUX), avec sa date, son URL et sa licence. Une région citée
par un avis (« Nord de l'État de Sucre », « Border areas »…) est rattachée aux zones Portolea par la table manuelle
data/avis-voyageurs/correspondance.csv (motif cherché dans le nom et le début du texte de la région) ; une région sans
correspondance est marquée « a_relire ». Rien n'est rédigé par un modèle : extraction par règles (CLAUDE.md §3.5).

Sources (robots.txt et conditions lus le 26/11/2026) :
  - France Diplomatie, pages « Sécurité » des conseils aux voyageurs : robots.txt n'interdit pas /fr/information-par-pays/ ;
    Licence Ouverte 2.0 (mentionner la source et la date de dernière mise à jour).
  - US Department of State, API officielle cadataapi.state.gov (pas de robots.txt) ; travel.state.gov refuse les robots,
    il n'est jamais appelé. Œuvre du gouvernement fédéral : domaine public.
  - UK FCDO, API de contenu GOV.UK (robots.txt n'interdit que la recherche et l'impression) ; Open Government Licence v3.0.
  - Affaires mondiales Canada, données ouvertes data.international.gc.ca (jeu « Country Travel Advice and Advisories ») ;
    Licence du gouvernement ouvert – Canada.

Usage :
  python3 etl/avis_voyageurs.py               # collecte (curl, une requête toutes les PAUSE_S secondes)
  python3 etl/avis_voyageurs.py --hors-ligne  # cache seulement : rejouer après une retouche de la correspondance

Sortie : data/avis-voyageurs/avis.json, réécrit seulement si un avis ou une correspondance a changé (idempotent).
Réponses brutes : data/raw/avis-voyageurs/ (hors Git).
"""
import argparse
import csv
import html
import json
import re
import subprocess
import sys
import time
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "data/raw/avis-voyageurs"
SORTIE = ROOT / "data/avis-voyageurs/avis.json"
CORRESPONDANCE = ROOT / "data/avis-voyageurs/correspondance.csv"
USER_AGENT = "portolea-etl/0.1 (guide nautique Portolea ; avis aux voyageurs)"
PAUSE_S = 2

NIVEAUX = {1: "Vigilance normale", 2: "Vigilance renforcée", 3: "Déconseillé sauf raison impérative", 4: "Formellement déconseillé"}
SOURCES = {
    "fr": {"organisme": "France Diplomatie", "licence": "Licence Ouverte 2.0 (Etalab)",
           "conditions": "Mentionner la source et la date de dernière mise à jour ; ne pas induire en erreur.",
           "conditions_url": "https://www.diplomatie.gouv.fr/fr/mentions-legales"},
    "us": {"organisme": "U.S. Department of State", "licence": "Domaine public (œuvre du gouvernement fédéral, 17 U.S.C. § 105)",
           "conditions": "Libre réutilisation ; travel.state.gov n'est pas collecté (refus des robots), seule l'API officielle l'est.",
           "conditions_url": "https://cadataapi.state.gov/api/TravelAdvisories"},
    "uk": {"organisme": "UK Foreign, Commonwealth & Development Office", "licence": "Open Government Licence v3.0",
           "conditions": "Attribution : « Contains public sector information licensed under the Open Government Licence v3.0 ».",
           "conditions_url": "https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/"},
    "ca": {"organisme": "Gouvernement du Canada (voyage.gc.ca)", "licence": "Licence du gouvernement ouvert – Canada",
           "conditions": "Attribution : « Contient des informations visées par la Licence du gouvernement ouvert – Canada ».",
           "conditions_url": "https://ouvert.canada.ca/fr/licence-du-gouvernement-ouvert-canada"},
}

# Identifiants par source des pays de la zone pilote. France Diplomatie n'a pas de page pour les territoires français,
# britanniques et néerlandais ; le Département d'État n'en a pas pour les États-Unis et leurs territoires.
FR = {"AG": "antigua-et-barbuda", "BS": "bahamas", "BB": "barbade", "CU": "cuba", "DM": "dominique", "DO": "republique-dominicaine",
      "GD": "grenade", "HT": "haiti", "JM": "jamaique", "KN": "saint-christophe-et-nieves", "LC": "sainte-lucie",
      "VC": "saint-vincent-et-les-grenadines", "TT": "trinite-et-tobago", "PA": "panama", "VE": "venezuela", "US": "etats-unis"}
US = {"AG": ("Antigua and Barbuda",), "AI": ("Anguilla",), "AW": ("Aruba",), "BB": ("Barbados",),
      "BQ": ("Bonaire", "Saba and Sint Eustatius"), "BS": ("The Bahamas",), "BL": ("Saint Barthelemy",), "CU": ("Cuba",),
      "CW": ("Curaçao",), "DM": ("Dominica",), "DO": ("Dominican Republic",), "GD": ("Grenada",), "GP": ("Guadeloupe",),
      "HT": ("Haiti",), "JM": ("Jamaica",), "KN": ("Saint Kitts and Nevis",), "KY": ("Cayman Islands",), "LC": ("Saint Lucia",),
      "MF": ("French Saint Martin",), "MQ": ("Martinique",), "MS": ("Montserrat",), "PA": ("Panama",), "SX": ("Sint Maarten",),
      "TC": ("Turks and Caicos Islands",), "TT": ("Trinidad and Tobago",), "VC": ("Saint Vincent and the Grenadines",),
      "VE": ("Venezuela",), "VG": ("British Virgin Islands",)}
UK = {"AG": "antigua-and-barbuda", "AI": "anguilla", "AW": "aruba", "BB": "barbados", "BQ": "bonaire-st-eustatius-saba",
      "BS": "bahamas", "BL": "st-martin-and-st-barthelemy", "CU": "cuba", "CW": "curacao", "DM": "dominica",
      "DO": "dominican-republic", "GD": "grenada", "GP": "guadeloupe", "HT": "haiti", "JM": "jamaica", "KN": "st-kitts-and-nevis",
      "KY": "cayman-islands", "LC": "st-lucia", "MF": "st-martin-and-st-barthelemy", "MQ": "martinique", "MS": "montserrat", "PA": "panama",
      "SX": "st-maarten", "TC": "turks-and-caicos-islands", "TT": "trinidad-and-tobago", "US": "usa",
      "VC": "st-vincent-and-the-grenadines", "VE": "venezuela", "VG": "british-virgin-islands"}
CA = ("AG", "AI", "AW", "BB", "BL", "BQ", "BS", "CU", "CW", "DM", "DO", "GD", "GP", "HT", "JM", "KN", "KY", "LC", "MF", "MQ",
      "MS", "PA", "PR", "SX", "TC", "TT", "US", "VC", "VE", "VG", "VI")

MOIS = {m: i + 1 for i, m in enumerate(("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre",
                                        "octobre", "novembre", "décembre"))}
FR_NIVEAUX = ((r"formellement déconseill", 4), (r"déconseillée?s? sauf raisons? impératives?", 3), (r"vigilance renforcée", 2),
              (r"vigilance normale", 1))
# Page sans carte en couleurs (Cuba) : l'avis national est une phrase du texte
FR_PAYS = ((r"non essentiels?[^.]*déconseill", 3), (r"formellement déconseill", 4), (r"vigilance renforcée", 2))
FR_RESTE = re.compile(r"(?i)reste du|ensemble du|tout le territoire|reste de l|intégralité d")
CA_NIVEAUX = ((r"évitez tout voyage non essentiel", 3), (r"évitez tout voyage", 4), (r"grande prudence", 2),
              (r"mesures de sécurité normales", 1))
UK_STATUTS = {"avoid_all_travel_to_whole_country": 4, "avoid_all_but_essential_travel_to_whole_country": 3}


# ---- Téléchargement ----
def telecharger(url, nom, hors_ligne=False):
    """Corps de la réponse (texte), en cache sous CACHE/nom ; None hors ligne sans cache."""
    chemin = CACHE / nom
    if hors_ligne:
        return chemin.read_text(encoding="utf-8") if chemin.exists() else None
    CACHE.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(["curl", "-sS", "--fail", "-L", "-m", "60", "-A", USER_AGENT, "-o", str(chemin), url], capture_output=True)
    time.sleep(PAUSE_S)
    if res.returncode:
        print(f"{url} : {res.stderr.decode().strip()}", file=sys.stderr)
        return chemin.read_text(encoding="utf-8") if chemin.exists() else None
    return chemin.read_text(encoding="utf-8")


# ---- Analyse, code pur ----
def texte(fragment):
    t = html.unescape(re.sub(r"<[^>]+>", " ", fragment or ""))
    return re.sub(r"\s+", " ", t).strip()


def extrait(t, n=200):
    return t if len(t) <= n else t[:n].rsplit(" ", 1)[0] + "…"


def niveau_selon(regles, t):
    t = t.lower()
    return next((n for motif, n in regles if re.search(motif, t)), None)


def date_fr(t):
    m = re.search(r"(\d{1,2})(?:er)? (" + "|".join(MOIS) + r") (\d{4})", t)
    return date(int(m.group(3)), MOIS[m.group(2)], int(m.group(1))).isoformat() if m else None


def fr_avis(page):
    """Page « Sécurité » de France Diplomatie -> niveau par défaut, régions colorées, date de mise à jour."""
    debut = page.find("Zones de vigilance")
    if debut < 0:
        return None
    fin = re.compile(r"Risques (?:encourus )?et recommandations").search(page, debut)
    section = page[debut:fin.start() if fin else None]
    regions, niveau, courante = [], None, None
    for balise, contenu in re.findall(r"<(h[3-6]|p|li)[^>]*>(.*?)</\1>", section, flags=re.S):
        t = texte(contenu)
        if not t:
            continue
        if balise == "p" and re.fullmatch(r"\s*<strong>[^<]*</strong>\s*", contenu):
            balise = "h5"  # sous-titre en gras dans un paragraphe (Trinité-et-Tobago)
        n = niveau_selon(FR_NIVEAUX, t) if balise != "p" and balise != "li" else None
        if n and t.lower().startswith("zone"):
            niveau, courante = n, None
        elif balise.startswith("h") and niveau:
            courante = {"nom": t, "niveau": niveau, "extrait": ""}
            regions.append(courante)
        elif niveau and balise in ("p", "li"):
            if courante is None:  # niveau sans sous-titre : la région est décrite par son paragraphe
                courante = {"nom": "", "niveau": niveau, "extrait": ""}
                regions.append(courante)
            if not courante["extrait"]:
                courante["extrait"] = extrait(t)
    reste = [r for r in regions if FR_RESTE.search(r["nom"])]
    niveaux = {r["niveau"] for r in regions}
    if reste:
        defaut, deduit = reste[0]["niveau"], False
    elif not regions:
        defaut, deduit = niveau_selon(FR_PAYS, texte(section)) or 1, True
    else:
        defaut, deduit = (min(niveaux) if niveaux else 1), len(niveaux) > 1
    m = re.search(r"Date de mise à jour le\s*:\s*([^<]+)", page)
    return {"niveau": defaut, "defaut_deduit": deduit, "date": date_fr(m.group(1)) if m else None,
            "regions": [r for r in regions if r not in reste and r["niveau"] != defaut]}


def us_avis(entrees, titres):
    """Entrées de l'API du Département d'État pour un pays (un ou plusieurs titres) -> niveau, date, régions citées."""
    trouves = [e for e in entrees if e["Title"].split(" - Level")[0].strip() in titres]
    if not trouves:
        return None
    niveau = max(int(re.search(r"Level (\d)", e["Title"]).group(1)) for e in trouves)
    regions = []
    for e in trouves:
        for phrase, liste in re.findall(r"(?i)(do not travel|reconsider travel|exercise increased caution)\s+(?:to|in)[^:<]*:.*?<ul>(.*?)</ul>",
                                        e["Summary"], flags=re.S):
            n = {"do not travel": 4, "reconsider travel": 3}.get(phrase.lower(), 2)
            regions += [{"nom": extrait(texte(li), 120), "niveau": n, "extrait": ""} for li in re.findall(r"<li>(.*?)</li>", liste, flags=re.S)
                        if n > niveau]
    principal = max(trouves, key=lambda e: e["Updated"])
    return {"niveau": niveau, "defaut_deduit": False, "date": principal["Updated"][:10], "url": principal["Link"],
            "libelle_source": " ; ".join(sorted(e["Title"] for e in trouves)), "regions": regions}


def uk_avis(doc):
    """Document de l'API de contenu GOV.UK -> niveau par défaut, régions « against all (but essential) travel », date."""
    statuts = doc["details"].get("alert_status") or []
    corps = doc["details"]["parts"][0]["body"] if doc["details"].get("parts") else ""
    defaut = max([UK_STATUTS[s] for s in statuts if s in UK_STATUTS] or [1])
    if re.search(r"(?i)against all but essential travel to (?:the )?(?:remaining areas|rest of|all other)", texte(corps)):
        defaut = max(defaut, 3)
    regions, niveau = [], None
    for balise, contenu in re.findall(r"<(h2|h3)[^>]*>(.*?)</\1>", corps, flags=re.S):
        t = texte(contenu)
        if balise == "h2":
            niveau = 3 if "but essential" in t else 4 if "against all travel" in t else None
        elif niveau and niveau > defaut:
            regions.append({"nom": t, "niveau": niveau, "extrait": ""})
    return {"niveau": defaut, "defaut_deduit": False, "date": doc["public_updated_at"][:10],
            "libelle_source": ", ".join(statuts) or "no FCDO advice against travel", "regions": regions}


def ca_avis(entree, detail=None):
    """Entrée de l'index canadien (et le détail du pays s'il a un avertissement régional) -> niveau, date, régions."""
    regions = []
    blocs = re.findall(r'<div class="AdvisoryContainer RegionalAdv">(.*?)</div>', (detail or {}).get("advisories", ""), flags=re.S)
    for bloc in blocs:
        titre = re.search(r"<h3>(.*?)</h3>", bloc, flags=re.S)
        n = niveau_selon(CA_NIVEAUX, texte(titre.group(1)) if titre else "")
        noms = [texte(li) for li in re.findall(r"<li>(.*?)</li>", bloc, flags=re.S)] or [extrait(texte(bloc))]
        regions += [{"nom": extrait(nom.rstrip(";."), 120), "niveau": n, "extrait": ""} for nom in noms if n]
    return {"niveau": entree["advisory-state"] + 1, "defaut_deduit": False, "date": entree["date-published"]["date"][:10],
            "url": f"https://voyage.gc.ca/destinations/{entree['fra']['url-slug']}", "libelle_source": entree["fra"]["advisory-text"],
            "regions": regions}


# ---- Correspondance région -> zones Portolea ----
def lire_correspondance(chemin=CORRESPONDANCE):
    if not chemin.exists():
        return []
    with chemin.open(encoding="utf-8") as f:
        return [r for r in csv.DictReader(f) if r["source"] and not r["source"].startswith("#")]


def rattacher(avis, correspondance):
    """Zones Portolea de chaque région, d'après le premier motif de la table qui figure dans son nom ou son extrait."""
    for pays, par_source in avis.items():
        for source, a in par_source.items():
            for r in a["regions"]:
                cible = f"{r['nom']} {r['extrait']}".lower()
                ligne = next((c for c in correspondance if c["source"] == source and c["pays"] == pays
                              and c["motif"].lower() in cible), None)
                r["zones"] = [z for z in (ligne["zones"].split(";") if ligne else []) if z]
                if ligne is None:
                    r["a_relire"] = True
                else:
                    r.pop("a_relire", None)
    return avis


def collecter(hors_ligne=False):
    avis = {}

    def ajouter(pays, source, a, url):
        if a:
            a.setdefault("url", url)
            a["libelle"] = NIVEAUX[a["niveau"]]
            avis.setdefault(pays, {})[source] = a

    for pays, slug in FR.items():
        url = f"https://www.diplomatie.gouv.fr/fr/information-par-pays/{slug}/conseils-aux-voyageurs-securite"
        page = telecharger(url, f"fr-{pays}.html", hors_ligne)
        ajouter(pays, "fr", fr_avis(page) if page else None, url)
    brut = telecharger("https://cadataapi.state.gov/api/TravelAdvisories", "us.json", hors_ligne)
    entrees = json.loads(brut) if brut else []
    for pays, titres in US.items():
        ajouter(pays, "us", us_avis(entrees, titres), None)
    for pays, slug in UK.items():
        brut = telecharger(f"https://www.gov.uk/api/content/foreign-travel-advice/{slug}", f"uk-{slug}.json", hors_ligne)
        ajouter(pays, "uk", uk_avis(json.loads(brut)) if brut else None, f"https://www.gov.uk/foreign-travel-advice/{slug}")
    brut = telecharger("https://data.international.gc.ca/travel-voyage/index-updated.json", "ca-index.json", hors_ligne)
    index = json.loads(brut)["data"] if brut else {}
    for pays in CA:
        if pays not in index:
            continue
        detail = None
        if index[pays]["has-regional-advisory"]:
            brut = telecharger(f"https://data.international.gc.ca/travel-voyage/cta-cap-{pays}.json", f"ca-{pays}.json", hors_ligne)
            detail = json.loads(brut)["data"]["fra"] if brut else None
        ajouter(pays, "ca", ca_avis(index[pays], detail), None)
    return avis


def ecrire(avis, aujourd_hui=None, chemin=SORTIE):
    """Écrit le fichier si les avis ont changé ; la date de collecte ne bouge pas sinon. -> True si écrit."""
    contenu = {"niveaux": {str(k): v for k, v in NIVEAUX.items()}, "sources": SOURCES, "pays": avis}
    if chemin.exists():
        ancien = json.loads(chemin.read_text(encoding="utf-8"))
        if {k: v for k, v in ancien.items() if k != "collecte"} == contenu:
            return False
    chemin.parent.mkdir(parents=True, exist_ok=True)
    contenu = {"collecte": (aujourd_hui or date.today()).isoformat(), **contenu}
    chemin.write_text(json.dumps(contenu, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8")
    return True


def main():
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--hors-ligne", action="store_true")
    args = p.parse_args()
    avis = rattacher(collecter(args.hors_ligne), lire_correspondance())
    a_relire = [(pays, s, r["nom"] or r["extrait"]) for pays, ps in avis.items() for s, a in ps.items() for r in a["regions"]
                if r.get("a_relire")]
    print(f"{sum(len(v) for v in avis.values())} avis pour {len(avis)} pays ; "
          f"{'écrit' if ecrire(avis) else 'inchangé'} : {SORTIE.relative_to(ROOT)}")
    for pays, s, nom in a_relire:
        print(f"  à rattacher : {s} {pays} « {nom[:90]} »")


if __name__ == "__main__":
    main()
