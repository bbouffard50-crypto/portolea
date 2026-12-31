"""Instantané du dépôt pour l'admin sur Cloudflare (D096, lot 1), pris au déploiement (copier.sh) : noms et adresses des
lieux, libellés de la file, valeurs du fondateur sur les critères des avis, photos d'avis déjà sur une fiche.
Écrit genere/instantane.json, importé par worker.js (jamais servi tel quel), et genere/bref/ (formulaires « En bref », lot 2b)."""
import csv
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
            "pays": serveur.imp.PAYS, "bbox": serveur.imp.bassin.emprise(serveur.imp.B),  # D101 : l'emprise du bassin
            "bassins": {b["cle"]: serveur.imp.bassin.emprise(b) for b in serveur.imp.bassin.tous()},  # D114 : position
            "pays_bassins": serveur.imp.bassin.par_pays()}  # dans un des bassins du pays du lieu


def bref(d):
    """Lot 2b : le formulaire « En bref » de chaque mouillage (etl/attributs_mouillages.py) et de chaque port (etl/attributs_ports.py),
    rendu ici tel que le codespace l'envoie, avec ce que le Worker doit savoir pour l'enregistrer : valeurs sans le fondateur (`base`,
    le Worker y pose les colonnes du fondateur lues sur GitHub), valeurs automatiques (colonne_fondateur), colonnes « _auto » de sa
    ligne du CSV. Un fichier par lieu dans genere/bref/ (servi au Worker seul) ; renvoie {index, regles}."""
    import attributs_mouillages as amf
    import attributs_ports as apf
    import attributs_port as ap
    import passages
    import services_port
    fiche_auto = serveur.fiche_auto
    am = amf.am
    dossier = ICI / "genere/bref"
    dossier.mkdir(parents=True, exist_ok=True)
    for f in dossier.glob("*.json"):
        f.unlink()
    propre = lambda h: (h.replace('href="http://localhost:8000', f'href="{SITE}')
                        .replace(f'<a href="{amf.ADMIN}" target="_blank">localhost:8003</a>', "admin"))
    valeurs = lambda a: {k: v for k, v in a.items() if not k.startswith("_") and isinstance(v, str)}
    index = {}

    def ecrire(cle, genre, i, contenu):
        index[cle] = [genre, i]
        (dossier / f"{genre[0]}-{i}.json").write_text(json.dumps(contenu, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

    fondateur, ia, lieux = am.corrections(), am.ia_lignes(), amf.lieux_courants()
    for i, (cle, nom, zone, chemin, passage) in enumerate(amf.mouillages()):
        auto = am.automatique(passage)
        ecrire(cle, "mouillage", i, {
            "html": propre(amf.carte(cle, nom, zone, chemin, passage, fondateur, ia.get(cle, {}), lieux.get(cle) or {})),
            "base": valeurs(am.attributs(cle, passage, {})), "auto": auto, "nom": nom, "zone": zone,
            "autos": {f"{k}_auto": v for k, v in auto.items() if f"{k}_auto" in amf.COLONNES},
            "empreinte": fiche_auto.empreinte(passage) if passage else ""})
    fp, officiels = ap.corrections(services_port.CORRECTIONS), services_port.officiels()
    clearance_, avitaillement_ = passages.clearance(), passages.avitaillement()
    for i, (cle, nom, zone, nom_fiche, passage, x) in enumerate(apf.ports()):
        auto = ap.automatique(x, passage, nom_fiche, officiels.get(cle), nom=nom)
        autos = ap.automatique(x, passage, nom_fiche, officiels.get(cle), clearance_=clearance_, avitaillement_=avitaillement_, nom=nom)
        ecrire(cle, "port", i, {
            "html": propre(apf.carte(cle, nom, zone, nom_fiche, passage, x, fp, d["chemins_lieux"].get(cle, ""))),
            "base": valeurs(ap.attributs(cle, passage, x, nom_fiche, {}, nom=nom)), "auto": auto, "nom": nom, "zone": zone,
            "autos": {f"{k}_auto": v for k, v in autos.items() if k in apf.AUTO}})
    regle = lambda m: {"colonnes": m.COLONNES, "champs": m.CHAMPS, "permis": m.PERMIS}
    return {"index": index, "regles": {"mouillage": regle(amf), "port": regle(apf)}, "multiples": list(referentiel.MULTIPLES),
            "modes": list(am.MODES), "desc_colonnes": fiche_auto.COLONNES_DESC}


def services_auto(d, lieux):
    """Les cinq services du bandeau proposés par les sources pour chaque port (serveur.services, « auto »)."""
    import services_port
    publies, officiels = {x["ext_key"] for x in d["lieux"]}, services_port.officiels()
    passages_ = serveur.fiche_auto.passages()
    return {x["ext_key"]: services_port.automatique(passages_.get(x["ext_key"]),
                                                    serveur.fiche_auto.nom_fiche(d, x) if x["ext_key"] in publies else "",
                                                    officiels.get(x["ext_key"]))
            for x in lieux if x["type"] == "port_marina"}


def lignes_csv(chemin):
    """{clé : ligne brute} d'un CSV écrit par Python, découpé comme FichierCSV (csv.js) : le Worker y voit ce qui a changé."""
    with open(chemin, encoding="utf-8", newline="") as f:
        brut, res = f.read().split("\r\n"), {}
    if brut and brut[-1] == "":
        brut.pop()
    i = 1
    while i < len(brut):
        r = brut[i]
        while r.count('"') % 2 and i + 1 < len(brut):
            i += 1
            r += "\r\n" + brut[i]
        res[next(csv.reader([r]))[0]] = r
        i += 1
    return res


def export():
    """Lot 4b : serveur.exporter() au déploiement, en lignes « l|z, clé, … » séparées par des tabulations (valeurs JSON) : le Worker
    garde la partie en lecture seule (texte des guides, fiche) et refait le reste (formulaire, vidéos, crédits) d'après GitHub ;
    bref et services d'un lieu dont la ligne de CSV n'a pas changé depuis sont repris tels quels, sinon recalculés sur `bref0`
    (le bref sans le fondateur). genere/export/aide.json, puis des parties d'une soixantaine de fiches (n.txt, une requête du Worker
    chacune : 10 ms de CPU) ; renvoie {parties, partie : {clé : n}}."""
    import attributs_mouillages as amf
    import attributs_ports as apf
    e = serveur.exporter()
    csv_m = serveur.lire_csv_mouillages(attributs_mouillage.corrections())
    passages = {cle: p for cle, *_, p in amf.mouillages()}
    brut_m, brut_p = lignes_csv(amf.am.CORRECTIONS), lignes_csv(serveur.services_port.CORRECTIONS)
    j = lambda v: "" if v is None else json.dumps(v, ensure_ascii=False, separators=(",", ":"))  # noqa: E731
    lignes = []
    for z in e["zones"]:
        lignes.append("\t".join(["z", z["cle"], "", "", "", "", "", "", j(z["fiche"])]))
    for x in e["lieux"]:
        cle = x["cle"]
        bref0 = None
        if "bref" in x:
            a = attributs_mouillage.attributs(cle, passages[cle], **{**csv_m, "fondateur": {}})
            bref0 = {c: str(a.get(c, "")) for c in amf.CHAMPS}
        lignes.append("\t".join(["l", cle, j(brut_m.get(cle)), j(x.get("bref")), j(bref0), j(brut_p.get(cle)), j(x.get("services")),
                                  j(x["info"].get("texte_des_guides")), j(x.get("fiche"))]))
    dossier = ICI / "genere/export"
    dossier.mkdir(parents=True, exist_ok=True)
    for f in dossier.glob("*"):
        f.unlink()
    (dossier / "aide.json").write_text(j(e["aide"]), encoding="utf-8")
    parties, partie, morceau, taille = 0, {}, [], 0
    for i, ligne in enumerate(lignes + [None]):
        if ligne is None or len(morceau) >= 60 or taille > 250_000:
            (dossier / f"{parties}.txt").write_text("\n".join(morceau) + "\n", encoding="utf-8")
            parties, morceau, taille = parties + 1, [], 0
        if ligne is not None:
            morceau.append(ligne)
            taille += len(ligne.encode("utf-8"))
            partie[ligne.split("\t", 2)[1]] = parties
    return {"parties": parties, "partie": partie}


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
        "bref": bref(d),
        "services": [[cle, libelle, tarif] for cle, libelle, _, tarif in serveur.services_port.SERVICES],
        "services_auto": services_auto(d, lieux),
        "noms_traces": serveur.zones_mouillages.lire_noms(),
        "photos_sur_fiche": sorted({g["avis_photo"] for v in galeries.values() for g in v if g.get("avis_photo")}),
    }


if __name__ == "__main__":
    (ICI / "genere").mkdir(exist_ok=True)
    # les tableaux (texte automatique, bref, médias) : servis tels quels par le Worker, sans les relire (CPU)
    (ICI / "genere/tableau.json").write_text(json.dumps(serveur.tableau(), ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    # vue « Sources » (lot 4a) : l'état des collectes au déploiement
    (ICI / "genere/sources.json").write_text(json.dumps(serveur.collectes.mesurer(serveur.donnees.charger()), ensure_ascii=False,
                                                        separators=(",", ":")), encoding="utf-8")
    # bloc « Fiabilité » (D142) : sources, vérifications et faits en attente par fiche, au déploiement
    (ICI / "genere/fiabilite.json").write_text(json.dumps(serveur.fiabilite.mesurer(serveur.donnees.charger()), ensure_ascii=False,
                                                          separators=(",", ":")), encoding="utf-8")
    # vue « Véracité » (D148) : grades des faits et X à arbitrer, au déploiement (la nuit les recalcule sur `donnees`)
    serveur.veracite.ecrire_json(serveur.veracite.mesurer(serveur.donnees.charger()), ICI / "genere/veracite.json")
    parties = export()  # lot 4b
    (ICI / "genere/instantane.json").write_text(json.dumps({**instantane(), "export": parties}, ensure_ascii=False, separators=(",", ":")),
                                                encoding="utf-8")
