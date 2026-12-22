"""Calendrier événementiel des escales (D039) : data/review/evenements.csv.

Usage : python3 etl/calendrier.py <fichiers JSON collectés...>
  Fusionne les événements collectés sur le web (JSON par région, format de docs/EVENEMENTS.md) dans le CSV de relecture :
  identifiant stable (pays + nom + ville), genre et mois contrôlés, zone connue, lieux rattachés complétés par distance
  (≤ evenements.RAYON milles du site de l'événement), doublons fusionnés. Les lignes déjà présentes gardent leurs colonnes
  éditées par le fondateur (texte, conseil, quand, prochaine, relu) : relancer le script ne défait pas une relecture.
  Idempotent : sans JSON, réécrit le CSV trié et recomplète les lieux.
  Bassins (D101, D109) : un JSON placé dans data/raw/evenements/<bassin>/ est contrôlé dans l'emprise des événements de ce
  bassin ; ailleurs, le bassin est celui dont l'emprise contient le site. Les lieux et les zones sont ceux du site entier.
"""
import csv
import json
import sys
from datetime import date
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import donnees  # noqa: E402
import evenements  # noqa: E402
from composants import milles  # noqa: E402

FONDATEUR = ("texte", "conseil", "quand", "prochaine", "relu", "nom", "genre", "mois")  # colonnes gardées telles quelles
MAX_LIEUX = 8


def dans_emprise(b, lat, lon):
    """Vrai si le site est dans l'emprise des événements du bassin `b` (D101 : `emprise_evenements`, sinon son emprise)."""
    e = b["emprise_evenements"] if "emprise_evenements" in b else b["emprise"]
    return donnees.bassin.dans_axe(lat, *e["lat"]) and donnees.bassin.dans_axe(lon, *e["lon"])


def bassin_du_site(lat, lon, slug=None):
    """La clé du bassin d'un événement : `slug` si son emprise contient le site, sinon None ; sans slug, le premier bassin
    (ordre de data/bassins/) dont l'emprise des événements contient le site, None hors de tous."""
    candidats = [donnees.bassin.charger(slug)] if slug else donnees.bassin.tous()
    return next((b["cle"] for b in candidats if dans_emprise(b, lat, lon)), None)


def bassin_du_fichier(fichier):
    """Le slug du dossier parent d'un JSON collecté quand c'est un bassin (data/raw/evenements/<bassin>/x.json), sinon None."""
    parent = Path(fichier).resolve().parent.name
    return parent if parent in donnees.bassin.slugs() else None


def identifiant(ev, zone):
    pays = zone.split("/")[0].lower()
    return f"{pays}/{donnees.slug(ev['nom'])}" + (f"/{donnees.slug(ev['ville'])}" if ev.get("ville") else "")


def lieux_proches(ev, lieux, deja):
    """Les lieux rattachés : ceux donnés (connus), puis les escales à moins de RAYON milles du site, les plus proches d'abord."""
    pos = (ev["lat"], ev["lon"])
    proches = sorted(((milles(pos, (l["lat"], l["lon"])), l["ext_key"]) for l in lieux
                      if l["lat"] is not None and l["type"] in ("mouillage", "port_marina")), key=lambda x: x[0])
    out = [k for k in deja if k in {x[1] for x in proches}]
    for dist, cle in proches:
        if dist > evenements.RAYON or len(out) >= MAX_LIEUX:
            break
        if cle not in out:
            out.append(cle)
    return out


def normaliser(ev, d, lieux, bassin=None):
    """Un événement collecté → ligne du CSV, ou None (incomplet, ou hors de l'emprise du bassin `bassin` / de tout bassin)."""
    try:
        lat, lon = float(ev["lat"]), float(ev["lon"])
        mois = sorted({int(m) for m in ev["mois"]})
    except (KeyError, TypeError, ValueError):
        return None
    if bassin_du_site(lat, lon, bassin) is None or not mois or min(mois) < 1 or max(mois) > 12:
        return None
    if ev.get("genre") not in evenements.GENRES or not ev.get("nom") or not ev.get("texte") or not ev.get("quand"):
        return None
    par_cle = {l["ext_key"]: l for l in lieux}
    rattaches = [k for k in ev.get("lieux") or [] if k in par_cle]
    rattaches = lieux_proches(dict(ev, lat=lat, lon=lon), lieux, rattaches)
    zone = ev.get("zone") if ev.get("zone") in d["par_cle"] else None
    if zone is None and rattaches:
        zone = par_cle[rattaches[0]]["zone_key"]
    if zone is None:
        return None
    confiance = ev.get("confiance") if ev.get("confiance") in ("haute", "moyenne", "faible") else "faible"
    return {
        "id": identifiant(ev, zone), "nom": ev["nom"].strip(), "genre": ev["genre"], "zone": zone, "lieux": ";".join(rattaches),
        "ville": (ev.get("ville") or "").strip(), "lat": f"{lat:.4f}", "lon": f"{lon:.4f}", "mois": ";".join(map(str, mois)),
        "quand": ev["quand"].strip(), "prochaine": (ev.get("prochaine") or "").strip(), "texte": ev["texte"].strip(),
        "conseil": (ev.get("conseil") or "").strip(), "source": (ev.get("source") or "").strip(), "url": (ev.get("url") or "").strip(),
        "confiance": confiance, "date": date.today().isoformat(),
        "relu": "oui" if confiance in ("haute", "moyenne") else "non",  # faible : attend la relecture du fondateur
    }


def fusionner(existantes, nouvelles):
    """Les nouvelles lignes complètent les existantes ; le fondateur garde ses colonnes ; même id → lieux réunis."""
    par_id = {x["id"]: dict(x) for x in existantes}
    for n in nouvelles:
        if n["id"] in par_id:
            x = par_id[n["id"]]
            x["lieux"] = ";".join(dict.fromkeys([k for k in (x["lieux"] + ";" + n["lieux"]).split(";") if k]))
            for c in evenements.COLONNES:
                if c not in FONDATEUR and c not in ("id", "lieux") and not x.get(c):
                    x[c] = n[c]
        else:
            par_id[n["id"]] = n
    return sorted(par_id.values(), key=lambda x: (x["zone"], int(x["mois"].split(";")[0]), x["nom"]))


def recompleter(lignes, d, lieux):
    for x in lignes:
        ev = {"lat": float(x["lat"]), "lon": float(x["lon"])}
        x["lieux"] = ";".join(lieux_proches(ev, lieux, [k for k in x["lieux"].split(";") if k]))
    return lignes


def ecrire(lignes, chemin=evenements.CSV):
    Path(chemin).parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=evenements.COLONNES, lineterminator="\n")
        w.writeheader()
        w.writerows({c: x.get(c, "") for c in evenements.COLONNES} for x in lignes)


def run(fichiers, chemin=evenements.CSV):
    d = donnees.charger()
    lieux = d["lieux"]
    existantes = []
    if Path(chemin).exists():
        with open(chemin, newline="", encoding="utf-8") as f:
            existantes = list(csv.DictReader(f))
    nouvelles, ecartes = [], []
    for fichier in fichiers:
        bassin = bassin_du_fichier(fichier)
        for ev in json.loads(Path(fichier).read_text(encoding="utf-8")):
            ligne = normaliser(ev, d, lieux, bassin)
            (nouvelles if ligne else ecartes).append(ligne or ev.get("nom", "?"))
    lignes = recompleter(fusionner(existantes, nouvelles), d, lieux)
    ecrire(lignes, chemin)
    return lignes, ecartes


if __name__ == "__main__":
    lignes, ecartes = run(sys.argv[1:])
    sans = [x for x in lignes if not x["lieux"]]
    print(f"{len(lignes)} événements, {sum(x['relu'] == 'oui' for x in lignes)} relus, {len(sans)} sans lieu à moins de {evenements.RAYON} M, "
          f"{len(ecartes)} écartés" + (f" : {', '.join(map(str, ecartes[:10]))}" if ecartes else ""))
