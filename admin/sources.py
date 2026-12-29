"""Suivi des sources collectées (scraping, API, agents web) pour la vue « Sources » de l'admin.

Chaque source déclare ses scripts, ses fichiers de sortie et la façon d'en tirer les pages touchées :
  « lieu » : colonne d'un CSV (ou « lieux » séparés par « ; ») qui porte la clé d'un lieu ou d'une zone ;
  « cles » : clés d'un JSON {clé de lieu ou de zone : …} ;
  « fichier » : un fichier par fiche, nommé d'après son adresse (data/meteo/grenade/carriacou/tyrrel-bay.json,
                data/raw/osm/points-grenade-carriacou-tyrrel-bay.json) ;
  « lot » : motif des fichiers par fiche qui disent quelles pages le dernier passage a touchées ;
  sans impact déclaré : la note `pages` dit ce que la source nourrit.
Dernier passage : la date du fichier de sortie le plus récent, ou le journal de etl/lancer.py quand il est plus précis
(script, arguments, durée, code de sortie). Planification : `planif` ; `actif` est faux tant que rien ne la déclenche.
"""
import csv
import json
import re
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
JOURNAL = RACINE / "data/admin/executions.jsonl"  # écrit par etl/lancer.py
LOT = 20 * 60  # fichiers écrits à moins de 20 min du plus récent : même passage

# planif : {"quand": libellé, "utc": "HH:MM" pour une tâche quotidienne, "toutes_h": n, "par": qui la lance, "actif": bool}
SANS_DEPOT = "dépôt GitHub pas encore créé : l'action ne tourne pas"
SOURCES = [
    {"id": "osm-escales", "nom": "OpenStreetMap : escales", "fournisseur": "Overpass API", "licence": "ODbL",
     "scripts": ["escales_osm.py", "georef_osm.py", "gemini_bassin.py"], "sorties": ["data/raw/osm/escales-*.json", "data/raw/caraibes/osm-escales.csv",
                                                               "data/raw/caraibes/georef-*.csv"],
     "pages": "Position des escales, carte de l'accueil, pages d'îles"},
    {"id": "osm-reperes", "nom": "OpenStreetMap : repères autour des fiches", "fournisseur": "Overpass API", "licence": "ODbL",
     "scripts": ["points_osm.py"], "sorties": ["data/raw/osm/points-*.json", "data/raw/osm/groupe-*.json"],
     "impact": {"mode": "fichier", "glob": "data/raw/osm/points-*.json"}, "pages": "Carte de la fiche : douane, commerces, plongée"},
    {"id": "osm-plans", "nom": "OpenSeaMap : plans de port", "fournisseur": "Overpass API", "licence": "ODbL",
     "scripts": ["plan_port.py"], "sorties": ["data/raw/osm/plan-*.json"],
     "impact": {"mode": "fichier", "glob": "data/raw/osm/plan-*.json"}, "pages": "Bouton « Plan du port » des fiches de port"},
    {"id": "osm-reglementation", "nom": "OpenSeaMap : zones réglementées", "fournisseur": "Overpass (miroir français)",
     "licence": "ODbL", "scripts": ["reglementation.py"], "sorties": ["site/contenu/reglementation/*"],
     "pages": "Encadré réglementation des fiches à moins de 4 milles d'une zone"},
    {"id": "protomaps", "nom": "Fonds de carte", "fournisseur": "Protomaps (build.protomaps.com)", "licence": "ODbL",
     "scripts": ["fond_carte.py"], "sorties": ["site/assets/carte/*.pmtiles", "site/contenu/fonds.json"],
     "impact": {"mode": "cles", "fichier": "site/contenu/fonds.json"}, "pages": "Carte de chaque fiche et de l'accueil"},
    {"id": "relief", "nom": "Relief et profondeurs (D086)", "fournisseur": "Terrain Tiles (AWS Open Data)", "licence": "libre, attribution (Crédits)",
     "scripts": ["relief.py"], "sorties": ["data/raw/relief/*", "site/assets/carte/relief-*.pmtiles"], "pages": "Cinéma 3D de l'itinéraire"},
    {"id": "web-ouvert", "nom": "Sources ouvertes (complétion des mouillages)",
     "fournisseur": "Overpass, Wikidata, EMODnet, Wikipédia", "licence": "ODbL, CC0, libre, CC BY-SA",
     "scripts": ["completer_web.py"], "sorties": ["data/raw/web/*.json", "data/review/attributs-web.csv"],
     "impact": {"mode": "lieu", "fichier": "data/review/attributs-web.csv", "lot": "data/raw/web/*.json"}, "pages": "Bandeau du mouillage (fond, profondeur…)"},
    {"id": "agent-ia", "nom": "Agent de recherche web (mouillages et ports)", "fournisseur": "claude -p, sites officiels et forums",
     "licence": "faits seulement", "scripts": ["completer_ia.py", "rediger_iles.py"],
     "sorties": ["data/raw/ia/*.json", "data/review/attributs-ia.csv", "data/review/attributs-ports-ia.csv"],
     "impact": {"mode": "lieu", "fichier": ["data/review/attributs-ia.csv", "data/review/attributs-ports-ia.csv"],
                "lot": "data/raw/ia/*.json"},
     "pages": "Champs vides des fiches de mouillage et de port, textes des îles"},
    {"id": "commons", "nom": "Photos libres", "fournisseur": "Wikimedia Commons", "licence": "CC BY, CC BY-SA, domaine public",
     "scripts": ["photos_candidats.py", "photos_elargi.py", "photos.py", "terre.py"], "sorties": ["data/review/photos-candidats.json", "site/contenu/photos-escales.json"],
     "impact": {"mode": "cles", "fichier": "site/contenu/photos-escales.json"}, "pages": "Galerie des fiches (après validation)"},
    {"id": "youtube", "nom": "Vidéos", "fournisseur": "YouTube Data API v3", "licence": "lecteur intégré",
     "scripts": ["videos.py", "revue_videos.py"], "sorties": ["data/raw/videos/api/*", "data/review/videos-candidats.json", "site/contenu/videos-escales.json"],
     "impact": {"mode": "cles", "fichier": "site/contenu/videos-escales.json"}, "pages": "Vidéos des fiches et des îles"},
    {"id": "videos-faits", "nom": "Faits tirés des vidéos (D085)", "fournisseur": "YouTube (transcriptions lues par claude -p --chrome)",
     "licence": "faits seulement", "scripts": ["videos_faits.py"],
     "sorties": ["data/raw/videos/faits/*.json", "data/review/videos-contradictions.csv", "data/review/videos-retirees.csv"],
     "impact": {"mode": "fichier", "glob": "data/raw/videos/faits/*.json"}, "pages": "Champs vides des fiches (source « video »)"},
    {"id": "meteo", "nom": "Météo marine", "fournisseur": "NOAA WaveWatch III et GFS (ERDDAP PacIOOS)", "licence": "libre",
     "scripts": ["meteo.py"], "sorties": ["data/meteo/**/*.json"],
     "impact": {"mode": "fichier", "glob": "data/meteo/**/*.json", "base": "data/meteo"}, "pages": "Section météo des fiches",
     "planif": {"quand": "toutes les 6 h", "toutes_h": 6, "par": "à choisir (GitHub Actions ou Cloudflare)", "actif": False}},
    {"id": "sargasses", "nom": "Sargasses", "fournisseur": "NOAA/AOML Sargassum Inundation Risk (avec NOAA CoastWatch et USF)",
     "licence": "libre, attribution", "scripts": ["sargasses.py"], "sorties": ["data/meteo/**/*.json"],
     "pages": "Ligne « Sargasses » du cartouche météo des fiches (D104)"},
    {"id": "sources-reference", "nom": "Sites de référence des lieux", "fournisseur": "Wikidata, OpenStreetMap, sites cités par les agents",
     "licence": "CC0 et ODbL (adresses seulement)", "scripts": ["sources_reference.py"],
     "sorties": ["data/review/sources-reference.csv", "data/raw/wikidata/sites-officiels.csv"],
     "pages": "Aucune pour l'instant : liste des sites à surveiller pour chaque fiche (D106)"},
    {"id": "surveillance-sources", "nom": "Surveillance des sites de référence", "fournisseur": "Sites officiels des fiches (D106)",
     "licence": "empreintes et courts extraits, usage interne", "scripts": ["surveillance_sources.py"],
     "sorties": ["data/raw/surveillance/etat.json"],
     "planif": {"quand": "chaque jour", "par": "GitHub Actions (surveillance-sources.yml)", "actif": True},
     "pages": "Aucune : changements à relire dans le mail du lundi (D107)"},
    {"id": "ais", "nom": "Fréquentation AIS", "fournisseur": "aisstream.io", "licence": "positions anonymisées",
     "scripts": ["frequentation_ais.py"], "sorties": ["data/frequentation/**/*.json"],
     "impact": {"mode": "fichier", "glob": "data/frequentation/**/*.json", "base": "data/frequentation"},
     "pages": "Carte de fréquentation des mouillages",
     "planif": {"quand": "chaque jour, 30 min d'écoute", "par": "à brancher (cron)", "actif": False}},
    {"id": "icoads", "nom": "Climatologie du vent", "fournisseur": "NOAA ICOADS (ERDDAP CoastWatch)", "licence": "libre",
     "scripts": ["climatologie_vent.py"], "sorties": ["data/raw/icoads/*", "data/raw/passages/climatologie-vent.csv"],
     "pages": "Itinéraires préparés au-delà des prévisions"},
    {"id": "marees", "nom": "Marées (D118)", "fournisseur": "modèle mondial EOT20 (DGFI-TUM, archive SEANOE)", "licence": "CC BY 4.0",
     "scripts": ["marees.py"], "sorties": ["data/marees/constantes.json"],
     "impact": {"mode": "cles", "fichier": "data/marees/constantes.json"},
     "pages": "Bloc « Marées » des fiches (constantes calculées une fois, à relancer quand des escales s'ajoutent)"},
    {"id": "marineregions", "nom": "Juridictions maritimes", "fournisseur": "Marine Regions (VLIZ)", "licence": "CC BY 4.0",
     "scripts": ["juridictions.py"], "sorties": ["data/raw/marineregions/*", "data/raw/caraibes/juridictions.csv"],
     "impact": {"mode": "lieu", "fichier": "data/raw/caraibes/juridictions.csv", "colonne": "ext_key"},
     "pages": "Pays et eaux de chaque lieu"},
    {"id": "wikidata", "nom": "Faits des pays, noms, drapeaux", "fournisseur": "Wikidata, Wikimedia Commons", "licence": "CC0",
     "scripts": ["wikidata_zones.py", "noms_zones.py", "drapeaux.py"], "sorties": ["data/raw/wikidata/*.json"],
     "pages": "Pages de pays, recherche multilingue, pavillon de courtoisie"},
    {"id": "avis-voyageurs", "nom": "Avis officiels aux voyageurs",
     "fournisseur": "Diplomatie (FR), State Dept (US), FCDO (UK), Affaires mondiales (CA)", "licence": "données publiques",
     "scripts": ["avis_voyageurs.py"], "sorties": ["data/raw/avis-voyageurs/*", "data/avis-voyageurs/avis.json"],
     "pages": "Avertissements des pages de pays et des itinéraires"},
    {"id": "evenements", "nom": "Calendrier des événements", "fournisseur": "recherche web (agents)", "licence": "faits seulement",
     "scripts": ["calendrier.py"], "sorties": ["data/review/evenements.csv"],
     "impact": {"mode": "lieu", "fichier": "data/review/evenements.csv", "colonne": "lieux"}, "pages": "Agenda des fiches et itinéraires"},
    {"id": "veille-evenements", "nom": "Veille du calendrier des événements", "fournisseur": "offices de tourisme, organisateurs ; Gemini",
     "licence": "faits seulement (dates), textes rédigés", "scripts": ["veille_evenements.py", "veille_gemini.py"],
     "sorties": ["data/review/sources-evenements.csv", "data/review/veille-evenements.json", "data/review/veille-ia.json"],
     "impact": {"mode": "lieu", "fichier": "data/review/evenements.csv", "colonne": "lieux"},
     "pages": "Prochaine édition de l'agenda des fiches et des itinéraires",
     "planif": {"quand": "chaque lundi, 6 h aux Antilles", "toutes_h": 168, "par": "GitHub Actions (veille-evenements.yml)",
                "actif": "depot"}},
    {"id": "reservations", "nom": "Réservation des ports", "fournisseur": "sites des marinas, Dockwa, Snag-A-Slip (agents)",
     "licence": "liens seulement", "scripts": ["reservations_ports.py"],
     "sorties": ["data/raw/reservations/*.json", "data/review/reservations-ports.csv"],
     "impact": {"mode": "lieu", "fichier": "data/review/reservations-ports.csv"}, "pages": "Bouton « Réserver » des fiches de port"},
    {"id": "documents-ports", "nom": "Documents officiels des ports", "fournisseur": "sites des exploitants",
     "licence": "liens seulement", "scripts": [], "sorties": ["data/review/documents-ports.csv", "data/review/services-officiels.csv"],
     "impact": {"mode": "lieu", "fichier": "data/review/documents-ports.csv"}, "pages": "Liens « Documents » des fiches de port"},
    {"id": "avis-membres", "nom": "Avis des membres", "fournisseur": "Supabase (site) + DeepL", "licence": "CGU Portolea",
     "scripts": ["traduire_avis.py", "avis_membres.py"], "sorties": ["data/review/avis-membres.csv"],
     "impact": {"mode": "lieu", "fichier": "data/review/avis-membres.csv"}, "pages": "Portolea score des fiches",
     "planif": {"quand": "chaque nuit, 1 h aux Antilles", "utc": "05:00", "par": "GitHub Actions (avis-membres.yml)",
                "actif": "depot"}},
    {"id": "flotte", "nom": "Flotte des entreprises", "fournisseur": "sites web des loueurs", "licence": "faits seulement",
     "scripts": ["flotte_entreprise.py"], "sorties": [], "pages": "Comptes entreprise (écrit dans Supabase)",
     "planif": {"quand": "chaque nuit, 1 h 30 aux Antilles, et à la demande", "utc": "05:30",
                "par": "GitHub Actions (flotte.yml)", "actif": "depot"}},
    {"id": "avis-concurrents", "nom": "Avis des communautés concurrentes (D028)", "fournisseur": "Navily et autres",
     "licence": "notes par critère seulement, collecte unique", "scripts": [], "sorties": ["data/raw/avis/**/*"],
     "pages": "Notes par critère du Portolea score",
     "planif": {"quand": "une seule fois, au lancement", "par": "fondateur", "actif": False}},
]


def _fichiers(motifs):
    vus = {}
    for motif in motifs:
        for p in RACINE.glob(motif):
            if p.is_file():
                vus[p] = p.stat().st_mtime
    return vus


def _index_pages(d):
    """Clé de lieu ou de zone, adresse sans langue (« a/b/c ») ou nom de fiche (« a-b-c ») → adresse publique."""
    idx = {}
    for cle, url in [*d["chemins_lieux"].items(), *d["chemins"].items()]:
        idx[cle] = url
        brut = url.strip("/").split("/", 1)[-1]
        idx.setdefault(brut, url)
        idx.setdefault(brut.replace("/", "-"), url)
    return idx


def _cle_fichier(p, base):
    if base:
        return str(p.relative_to(RACINE / base).with_suffix(""))
    nom = re.sub(r"^(points|plan|groupe|zone)-", "", p.name)
    return nom.split(".", 1)[0]


def _cles_impact(impact, fichiers, recents):
    """Clés des pages alimentées par la source, et celles du dernier passage quand on peut le dire."""
    mode = impact["mode"]
    if mode == "fichier":
        cibles = [p for p in RACINE.glob(impact["glob"]) if p in fichiers]
        tout = {_cle_fichier(p, impact.get("base")) for p in cibles}
        return tout, {_cle_fichier(p, impact.get("base")) for p in cibles if p in recents}
    tout = set()
    for f in [impact["fichier"]] if isinstance(impact["fichier"], str) else impact["fichier"]:
        p = RACINE / f
        if not p.exists():
            continue
        if mode == "cles":
            tout |= set(json.loads(p.read_text(encoding="utf-8")))
        else:
            col = impact.get("colonne", "lieu")
            with p.open(encoding="utf-8", newline="") as fh:
                for ligne in csv.DictReader(fh):
                    tout |= {c.strip() for c in (ligne.get(col) or "").split(";") if c.strip()}
    lot = {_cle_fichier(p, None) for p in recents if p.match(impact["lot"])} if "lot" in impact else None
    return tout, lot


def _taille(fichiers):
    lignes = 0
    for p in fichiers:
        if p.suffix == ".csv":
            with p.open(encoding="utf-8", errors="replace") as fh:
                lignes += max(sum(1 for _ in fh) - 1, 0)
    return {"fichiers": len(fichiers), "lignes_csv": lignes, "octets": sum(p.stat().st_size for p in fichiers)}


def _journal():
    if not JOURNAL.exists():
        return []
    return [json.loads(l) for l in JOURNAL.read_text(encoding="utf-8").splitlines() if l.strip()]


def _git_depot():
    try:
        return bool(subprocess.run(["git", "remote"], cwd=RACINE, capture_output=True, text=True, timeout=5).stdout.strip())
    except (OSError, subprocess.SubprocessError):
        return False


def _prochain(planif, dernier, depot):
    actif = depot if planif.get("actif") == "depot" else planif.get("actif", False)
    res = {"quand": planif["quand"], "par": planif["par"], "actif": bool(actif), "prochain": None}
    if planif.get("actif") == "depot" and not depot:
        res["raison"] = SANS_DEPOT
    maintenant = datetime.now(timezone.utc)
    if not actif:
        return res
    if "utc" in planif:
        h, m = map(int, planif["utc"].split(":"))
        p = maintenant.replace(hour=h, minute=m, second=0, microsecond=0)
        res["prochain"] = (p if p > maintenant else p + timedelta(days=1)).isoformat()
    elif "toutes_h" in planif and dernier:
        p = datetime.fromtimestamp(dernier, timezone.utc) + timedelta(hours=planif["toutes_h"])
        res["prochain"] = max(p, maintenant).isoformat()
    return res


def etat(d):
    """Une entrée par source : dernier passage, bilan, pages touchées, planification. `d` : donnees.charger()."""
    idx = _index_pages(d)
    journal = _journal()
    depot = _git_depot()
    res = []
    for s in SOURCES:
        fichiers = _fichiers(s["sorties"])
        dernier = max(fichiers.values(), default=None)
        recents = {p for p, t in fichiers.items() if dernier - t <= LOT} if dernier else set()
        execs = [e for e in journal if e["script"] in s["scripts"]][-5:]
        entree = {k: s[k] for k in ("id", "nom", "fournisseur", "licence", "scripts", "pages")}
        entree.update(dernier=dernier and datetime.fromtimestamp(dernier, timezone.utc).isoformat(), executions=execs[::-1],
                      bilan=_taille(fichiers), dernier_lot={"fichiers": len(recents),
                                                            "exemples": sorted(str(p.relative_to(RACINE)) for p in recents)[:8]})
        if "impact" in s:
            tout, lot = _cles_impact(s["impact"], fichiers, recents)
            pages = sorted({idx[c] for c in tout if c in idx})
            entree["impact"] = {"pages": len(pages), "sans_page": len(tout) - sum(c in idx for c in tout),
                                "liste": pages[:300], "dernier_lot": None if lot is None else sorted({idx[c] for c in lot if c in idx})}
        if "planif" in s:
            entree["planif"] = _prochain(s["planif"], dernier, depot)
        res.append(entree)
    return {"sources": res, "genere_le": datetime.now(timezone.utc).isoformat(), "depot_git": depot,
            "journal": bool(journal), "duree_ms": None}


def mesurer(d):
    t = time.monotonic()
    r = etat(d)
    r["duree_ms"] = round((time.monotonic() - t) * 1000)
    return r
