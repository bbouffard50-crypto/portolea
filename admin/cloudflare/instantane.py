"""Instantané du dépôt pour l'admin sur Cloudflare (D096, lot 1), pris au déploiement (copier.sh) : noms et adresses des
lieux, libellés de la file, valeurs du fondateur sur les critères des avis, photos d'avis déjà sur une fiche.
Écrit genere/instantane.json, importé par worker.js (jamais servi tel quel)."""
import importlib.util
import json
import sys
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
spec = importlib.util.spec_from_file_location("admin_serveur", ICI.parent / "serveur.py")
serveur = importlib.util.module_from_spec(spec)
spec.loader.exec_module(serveur)
import attributs_mouillage  # noqa: E402  (site/, mis sur le chemin par serveur.py)
import moderation  # noqa: E402
import referentiel  # noqa: E402
import avis_officiels  # noqa: E402

E = serveur.evaluation
R = referentiel
SITE = "https://portolea.com"


def fiche(lieu, d, csv_m):
    """Ce que evaluation.js doit savoir d'une fiche (comparer_avis, ecarts) : chaque critère de la fiche (valeur, note, origine,
    poids face aux avis), l'avis officiel, la fermeture, la nuit forcée, et les faits que les avis peuvent contredire."""
    a, genre = serveur.fiche_avis(lieu, d, csv_m)
    g = E.grille(genre)
    crit = {}
    for c in g["criteres"]:
        v, n, origine = E.critere(a, c[0], genre)
        if origine:
            crit[c[0]] = [v, n, origine, E.n0_fiche(a, c[0], origine)]
    officiel = avis_officiels.du_lieu(a["_lieu"]) if a.get("_lieu") else None
    return {"genre": "port" if genre == "port" else "mouillage", "crit": crit,
            "officiel": {"niveau": officiel["niveau"], "libelle": officiel["libelle"]} if officiel else None,
            "ferme": g["ferme"](a), "nuit": a.get("nuit") if a.get("nuit") in ("agreable", "calme", "jour") else None,
            "abri_cyclonique": a.get("abri_cyclonique"), "remplis": list(a.get("_avis") or ()),
            "faits": {c: a.get(c) for c in ("fond", "amarrage", "trajet_annexe", "profondeur") if a.get(c)}}


def grilles():
    """Tables du Portolea score (referentiel.py, evaluation.py) pour evaluation.js."""
    o = {}
    for nom, g in E.GRILLES.items():
        o[nom] = {"criteres": [[c, libelle, groupe, [x[0] for x in valeurs]] for c, libelle, groupe, _, valeurs in g["criteres"]],
                  "groupes": [list(x) for x in g["groupes"]], "usages": [[c, *u] for c, u in g["usages"].items()],
                  "plafonds": g["plafonds"], "debutant": g["debutant"], "raison_ferme": g["raison_ferme"]}
    return {"grilles": o, "note_valeur": {f"{c}|{v}": n for (c, v), n in R.NOTE_VALEUR.items()},
            "libelle_valeur": {f"{c}|{v}": x for (c, v), x in R.LIBELLE_VALEUR.items()},
            "libelle_fait": {f"{c}|{v}": x for (c, v), x in R.LIBELLE_FAIT.items()},
            "nom_fait": {c: f[1] for c, f in R._FAIT.items()}, "plafond_surete": avis_officiels.PLAFOND_SURETE}


def edition(d):
    """Lot 2 : lieux et zones des sources (sans corrections : le Worker applique data/admin/corrections.json lu sur GitHub),
    adresses des pages, et les tables de l'admin (types, activités, pays, zone couverte)."""
    zones, lieux = serveur.sources()
    champs_l = ("ext_key", "nom", "type", "sous_type", "zone_key", "lat", "lon", "coord_status", "note", "statut_publication")
    return {"zones": [{k: z[k] for k in ("ext_key", "nom", "niveau", "pays", "parent")} for z in zones.values()],
            "lieux": [{k: x[k] for k in champs_l} for x in lieux.values()],
            "chemins_lieux": d["chemins_lieux"], "chemins_zones": d["chemins"],
            "types": [[libelle, type_] for libelle, type_ in serveur.imp.TYPES.items()], "libelles": serveur.donnees.LIBELLE_TYPE,
            "activites": [[cle, libelle, icone] for cle, (libelle, icone) in serveur.corrections.ACTIVITES.items()],
            "genres_repere": {g: v[0] for g, v in serveur.corrections.GENRES_REPERE.items()},
            "pays": serveur.imp.PAYS, "bbox": serveur.imp.BBOX}


def instantane():
    zones, lieux = serveur.imp.load()
    d = serveur.donnees.charger()
    csv_m = serveur.lire_csv_mouillages(attributs_mouillage.corrections())
    criteres = {c for c, *_ in referentiel.CRITERES}
    galeries = json.loads(moderation.GALERIES.read_text(encoding="utf-8")) if moderation.GALERIES.exists() else {}
    return {
        "site": SITE,
        "lieux": {x["ext_key"]: [x["nom"], d["chemins_lieux"].get(x["ext_key"])] for x in lieux},
        "libelles": moderation.libelles(),
        "fondateur": {k: f for k, v in attributs_mouillage.corrections().items() if (f := {c: x for c, x in v.items() if c in criteres})},
        "edition": edition(d),
        "fiches": {x["ext_key"]: fiche(x, d, csv_m) for x in lieux},
        "score": grilles(),
        "arbitrages": json.loads(serveur.ARBITRAGES.read_text(encoding="utf-8")) if serveur.ARBITRAGES.exists() else {},
        "photos_sur_fiche": sorted({g["avis_photo"] for v in galeries.values() for g in v if g.get("avis_photo")}),
    }


if __name__ == "__main__":
    (ICI / "genere").mkdir(exist_ok=True)
    # les tableaux (texte automatique, bref, médias) : servis tels quels par le Worker, sans les relire (CPU)
    (ICI / "genere/tableau.json").write_text(json.dumps(serveur.tableau(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (ICI / "genere/instantane.json").write_text(json.dumps(instantane(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
