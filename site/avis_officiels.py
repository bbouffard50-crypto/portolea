"""Avis officiels aux voyageurs (D064, etl/avis_voyageurs.py) : niveau de 1 à 4 de chaque gouvernement pour une zone ou un lieu.

Code pur sur data/avis-voyageurs/avis.json. Une région d'avis rattachée à une zone vaut pour ses sous-zones et ses lieux ;
sinon le niveau du pays s'applique. Barème du fondateur (26/11/2026) : Portolea retient le niveau sur lequel deux
gouvernements au moins s'accordent (le deuxième plus sévère) ; à 3 et 4, le lieu sort des classements et sa sûreté est
plafonnée (PLAFOND_SURETE) ; à 2, une mention seule. Les mentions citent l'organisme et la date (exception à D036).
"""
import json
from pathlib import Path

AVIS_JSON = Path(__file__).resolve().parent.parent / "data/avis-voyageurs/avis.json"
ORDRE = ("fr", "us", "uk", "ca")
HORS_CLASSEMENT = 3  # niveau retenu à partir duquel un lieu n'est plus recommandé (accueil, tops, palmarès)
PLAFOND_SURETE = {3: 3, 4: 0}  # note maximale du critère sûreté : 0 déclenche le plafond « incidents graves » (note ≤ 4)
_DONNEES = {}
_ZONES = {}


def lire(chemin=AVIS_JSON):
    if chemin not in _DONNEES:
        _DONNEES[chemin] = json.loads(chemin.read_text(encoding="utf-8")) if chemin.exists() else {"pays": {}, "sources": {}}
    return _DONNEES[chemin]


def _ancetres(zone_key):
    """« VE/archipel:Los Roques/ile:Gran Roque » -> la clé et chacun de ses préfixes : VE/archipel:Los Roques, VE."""
    parts = zone_key.split("/")
    return {"/".join(parts[:i]) for i in range(1, len(parts) + 1)}


def par_source(zone_key, avis=None):
    """{source: {niveau, libelle, date, url, organisme, region}} des avis qui couvrent la zone, dans l'ordre fr, us, uk, ca.
    `region` : le nom de la région d'avis qui remplace le niveau du pays (la plus sévère de celles qui couvrent la zone, plus
    ou moins sévère que le pays : Los Roques en jaune dans un Venezuela orange), sinon None."""
    avis = avis or lire()
    pays = zone_key.split("/")[0]
    zones = _ancetres(zone_key)
    res = {}
    for source in ORDRE:
        a = avis["pays"].get(pays, {}).get(source)
        if not a:
            continue
        couvrantes = [r for r in a["regions"] if zones & set(r.get("zones", ()))]
        region = max(couvrantes, key=lambda r: r["niveau"], default=None)
        niveau = region["niveau"] if region else a["niveau"]
        res[source] = {"niveau": niveau, "libelle": avis["niveaux"][str(niveau)], "date": a["date"], "url": a["url"],
                       "organisme": avis["sources"][source]["organisme"], "region": region["nom"] or region["extrait"] if region else None}
    return res


def retenu(zone_key, avis=None):
    """{niveau, libelle, sources: par_source(...)} : le niveau que deux avis au moins atteignent (le seul s'il n'y en a qu'un) ;
    None sans aucun avis."""
    sources = par_source(zone_key, avis)
    if not sources:
        return None
    niveaux = sorted((s["niveau"] for s in sources.values()), reverse=True)
    niveau = niveaux[1] if len(niveaux) > 1 else niveaux[0]
    return {"niveau": niveau, "libelle": (avis or lire())["niveaux"][str(niveau)], "sources": sources}


def du_lieu(cle):
    """Avis retenu pour le lieu de clé `cle` (sa zone, donnees.charger), ou None."""
    if not _ZONES:
        import donnees
        _ZONES.update({x["ext_key"]: x["zone_key"] for x in donnees.charger()["lieux"]})
    return retenu(_ZONES[cle]) if cle in _ZONES else None


def hors_classement(score):
    return bool(score and score.get("avis_officiel") and score["avis_officiel"]["niveau"] >= HORS_CLASSEMENT)


PHRASE = {3: "Au moins deux gouvernements déconseillent de s’y rendre sauf raison impérative.",
          4: "Au moins deux gouvernements déconseillent formellement de s’y rendre."}


def encadre(zone_key, d=None):
    """Avertissement des fiches, des pages de zone et de pays : rien au niveau 1, une ligne au niveau 2, un encadré daté par
    gouvernement aux niveaux 3 et 4. `d` (donnees.charger), sur une page de pays : les zones dont le niveau retenu diffère."""
    from composants import date_fr, e, icones
    r = retenu(zone_key)
    if not r or r["niveau"] < 2:
        return ""

    def source(s):
        region = f" ({e(s['region'])})" if s["region"] and len(s["region"]) < 60 else ""
        return (f'<a href="{e(s["url"])}">{e(s["organisme"])}</a> : {e(s["libelle"].lower())}{region}, '
                f'avis du {date_fr(s["date"])}')
    if r["niveau"] == 2:  # une ligne, sans lien ni icône : la fiche garde son poids (test_site, budget des pages)
        cites = [f'{e(s["organisme"])} ({date_fr(s["date"])})' for s in r["sources"].values() if s["niveau"] >= 2]
        return f'<p class="l-corriger n-avis-officiel">Vigilance renforcée selon les avis officiels aux voyageurs : {", ".join(cites)}.</p>'
    autres = ""
    if d and "/" not in zone_key:
        avis = lire()["pays"].get(zone_key, {})
        cles = sorted({z for a in avis.values() for reg in a["regions"] for z in reg.get("zones", ()) if z in d["par_cle"]})
        ecarts = [(z, retenu(z)) for z in cles]
        ecarts = [f'<li><a href="{d["chemins"][z]}">{e(d["par_cle"][z]["nom"])}</a> : {e(x["libelle"].lower())}</li>'
                  for z, x in ecarts if x["niveau"] != r["niveau"] and z in d["chemins"]]
        autres = f'<p>Zones à part :</p><ul>{"".join(ecarts)}</ul>' if ecarts else ""
    lignes = "".join(f"<li>{source(s)}</li>" for s in r["sources"].values())
    return (f'<div class="n-alerte n-alerte--{"danger" if r["niveau"] == 4 else "attention"} n-avis-officiel" role="note">'
            f'{icones.svg("triangle-alert")}<div><div class="n-alerte__titre">{e(r["libelle"])}</div>{PHRASE[r["niveau"]]}'
            f'<ul>{lignes}</ul>{autres}<p>Consultez ces avis avant de partir.</p></div></div>')
