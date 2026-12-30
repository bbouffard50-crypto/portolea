"""Fiabilité des fiches (D142) : ce que l'admin montre pour tenir la véracité des fiches, sans LLM.
Usage : python3 etl/fiabilite.py [--json FICHIER]
  Chaque nuit, surveillance-sources.yml l'écrit sur la branche `donnees` (fiabilite/fiabilite.json) : l'admin en ligne lit
  ce fichier (repli : l'instantané de son déploiement) ; en local, l'admin recalcule à chaque lecture.
  Pour chaque fiche (port ou mouillage) : ses sources (couverture_sources, D106), sa vérification par le fondateur
  (`verifiee_le` posé dans l'admin, ou une proposition du site acceptée, ou une fiche de mouillage relue), les faits proposés
  par les agents qui attendent sa relecture (attributs-ia.csv, attributs-ports-ia.csv) et une note :
    A  sources complètes, vérifiée depuis moins de 12 mois, aucune proposition du site en attente ;
    B  sources complètes, mais pas vérifiée dans les 12 mois, ou une proposition du site attend ;
    C  une source manque, ou son lien est mort ou bloqué ;
    D  aucune source qui s'ouvre, à aucun niveau.
  Indicateurs : fiches par note, sources complètes, ports avec leur propre site, liens confirmés / seulement actifs / morts /
  bloqués, fiches vérifiées, faits en attente, surveillance (D107 : dernier passage, pages, changements de la semaine).
  Liste « à vérifier » : les fiches hors A, les ports d'abord (prix, VHF, places changent), puis les publiées, puis les jamais
  vérifiées, puis la vérification la plus ancienne. L'état de la surveillance est lu sur la branche `donnees` (git) quand elle est
  là, sinon dans data/raw/surveillance/etat.json.
"""
import csv
import json
import subprocess
import sys
from collections import Counter
from datetime import date, timedelta
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
sys.path.insert(0, str(RACINE / "etl"))
import couverture_sources  # noqa: E402
import surveillance_sources  # noqa: E402

IA = (RACINE / "data/review/attributs-ia.csv", RACINE / "data/review/attributs-ports-ia.csv")
VALIDITE = 365  # jours : une vérification plus ancienne ne compte plus
CONFIRMES = {"verifie", "valide"}
NOTES = ("A", "B", "C", "D")
LIBELLE_GENRE = {"port": "site du port", "tourisme": "office de tourisme", "evenements": "agenda"}
LIBELLE_ETAT = {"absent": "absent", "mort": "lien mort", "bloque": "lien bloqué", "a_verifier": "lien à vérifier"}


def lire_ia(chemins=IA):
    """{lieu : {attente, attente_site, acceptes, refuses, site_acceptee_le}} des faits proposés par les agents."""
    par = {}
    for chemin in chemins:
        if not Path(chemin).exists():
            continue
        with open(chemin, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                x = par.setdefault(r["lieu"], {"attente": 0, "attente_site": 0, "acceptes": 0, "refuses": 0, "site_acceptee_le": None})
                relu, site = (r.get("relu") or "").strip(), (r.get("source") or "").strip() == "site"
                if relu == "oui":
                    x["acceptes"] += 1
                    if site and (r.get("date") or "") > (x["site_acceptee_le"] or ""):
                        x["site_acceptee_le"] = r["date"]
                elif relu == "non":
                    x["refuses"] += 1
                else:
                    x["attente"] += 1
                    x["attente_site"] += site
    return par


def lire_surveillance(aujourdhui):
    """L'état de la surveillance D107 : branche `donnees` (relue chaque jour par GitHub Actions) sinon la copie locale."""
    try:
        texte = subprocess.run(["git", "show", "origin/donnees:surveillance/etat.json"], cwd=RACINE, capture_output=True,
                               text=True, timeout=20, check=True).stdout
        etat = json.loads(texte)
    except (subprocess.SubprocessError, OSError, ValueError):
        etat = surveillance_sources.lire_etat()
    return resumer_surveillance(etat, aujourdhui)


def resumer_surveillance(etat, aujourdhui):
    if not etat or not etat.get("pages"):
        return None
    pages = etat["pages"]
    passage = etat.get("passage") or {}
    return {"date": passage.get("date"), "pages": len(pages), "lues": passage.get("lues"), "dues": passage.get("dues"),
            "changements_7j": len(surveillance_sources.recents(etat, aujourdhui)),
            "en_retard": sum(1 for p in pages.values() if (p.get("prochain") or "") < aujourdhui.isoformat()),
            "en_echec": sum(1 for p in pages.values() if p.get("echecs"))}


def _verification(cle, corr_lieux, ia, relues):
    """(date ISO ou None, relue) : quand le fondateur a vérifié la fiche pour la dernière fois."""
    dates = [corr_lieux.get(cle, {}).get("verifiee_le"), ia.get(cle, {}).get("site_acceptee_le")]
    return max((x for x in dates if x), default=None), cle in relues


def noter(couv, verifiee_le, relue, faits, aujourdhui):
    """(note, raisons) d'une fiche. `couv` : {port, tourisme, evenements} de couverture_sources ('' = sans objet)."""
    raisons = []
    genres = [g for g in couverture_sources.GENRES if couv[g]]
    manques = [g for g in genres if couv[g] != "ok"]
    for g in manques:
        raisons.append(f"{LIBELLE_GENRE[g]} : {LIBELLE_ETAT[couv[g]]}")
    recente = bool(verifiee_le) and date.fromisoformat(verifiee_le) >= aujourdhui - timedelta(days=VALIDITE)
    verifiee = recente or relue
    if not verifiee:
        raisons.append("jamais vérifiée" if not verifiee_le else f"vérifiée le {verifiee_le}, il y a plus de 12 mois")
    if faits["attente_site"]:
        raisons.append(f"{faits['attente_site']} proposition{'s' if faits['attente_site'] > 1 else ''} du site en attente")
    if faits["attente"] - faits["attente_site"]:
        n = faits["attente"] - faits["attente_site"]
        raisons.append(f"{n} fait{'s' if n > 1 else ''} d’agent à relire")
    if genres and len(manques) == len(genres):
        note = "D"
    elif manques:
        note = "C"
    elif not verifiee or faits["attente_site"]:
        note = "B"
    else:
        note = "A"
    return note, raisons, verifiee


def calculer(lieux, par_cle, sources, ia, corr_lieux, relues, surveillance, aujourdhui, chemins=None, pays_noms=None):
    """Tout ce que l'admin montre : indicateurs, une ligne par fiche (note, raisons, vérification), état de la surveillance."""
    chemins, pays_noms = chemins or {}, pays_noms or {}
    couv = {r["fiche"]: r for r in couverture_sources.couverture(lieux, par_cle, sources)}
    vide = {"attente": 0, "attente_site": 0, "acceptes": 0, "refuses": 0, "site_acceptee_le": None}
    fiches = []
    for l in lieux:
        cle = l["ext_key"]
        c = couv[cle]
        faits = ia.get(cle, vide)
        verifiee_le, relue = _verification(cle, corr_lieux, ia, relues)
        note, raisons, verifiee = noter(c, verifiee_le, relue, faits, aujourdhui)
        publie = l.get("statut_publication", "publie") == "publie"
        fiches.append({"k": cle, "nom": l["nom"], "type": l["type"], "pays": c["pays"], "pays_nom": pays_noms.get(c["pays"], c["pays"]),
                       "url": chemins.get(cle), "publie": publie, "note": note, "raisons": raisons,
                       "sources": {g: c[g] for g in couverture_sources.GENRES}, "verifiee_le": verifiee_le, "relue": relue,
                       "verifiee": verifiee, "attente": faits["attente"], "attente_site": faits["attente_site"],
                       "acceptes": faits["acceptes"], "refuses": faits["refuses"],
                       # ordre de la liste « à vérifier » : ports, publiées, jamais vérifiées, vérification la plus ancienne
                       "enjeu": (l["type"] == "port_marina") * 4 + publie * 2 + (verifiee_le is None)})
    statuts = Counter(x["statut"] for x in sources)
    ports = [f for f in fiches if f["type"] == "port_marina"]
    ind = {
        "fiches": len(fiches), "publiees": sum(f["publie"] for f in fiches),
        "notes": {n: sum(f["note"] == n for f in fiches) for n in NOTES},
        "completes": sum(all(f["sources"][g] in ("", "ok") for g in couverture_sources.GENRES) for f in fiches),
        "ports": len(ports), "ports_site": sum(f["sources"]["port"] == "ok" for f in ports),
        "liens": {"total": len(sources), "confirmes": sum(statuts[s] for s in CONFIRMES), "actifs": statuts["actif"],
                  "a_verifier": statuts["a_verifier"], "bloques": statuts["bloque"], "morts": statuts["mort"], "ecartes": statuts["ecarte"]},
        "verifiees": sum(f["verifiee"] for f in fiches), "jamais_verifiees": sum(f["verifiee_le"] is None and not f["relue"] for f in fiches),
        "attente_site": sum(f["attente_site"] for f in fiches), "attente_faits": sum(f["attente"] for f in fiches),
        "faits_acceptes": sum(f["acceptes"] for f in fiches), "faits_refuses": sum(f["refuses"] for f in fiches),
        "surveillance": surveillance,
    }
    return {"date": aujourdhui.isoformat(), "indicateurs": ind, "fiches": fiches}


def a_verifier(fiches, n=None):
    """Les fiches hors A, les plus urgentes d'abord."""
    ordre = sorted((f for f in fiches if f["note"] != "A"),
                   key=lambda f: (-NOTES.index(f["note"]), -f["enjeu"], f["verifiee_le"] or "", f["nom"]))
    return ordre[:n] if n else ordre


def mesurer(d, aujourdhui=None):
    """Sur les données du site (`d` : donnees.charger()), avec les corrections de l'admin et l'état de la surveillance."""
    import attributs_mouillage
    import corrections
    import fiche_auto
    import import_points_gps as imp
    aujourdhui = aujourdhui or date.today()
    lieux = list(fiche_auto.escales(d, set()))
    with open(couverture_sources.SOURCES, newline="", encoding="utf-8") as f:
        sources = list(csv.DictReader(f))
    relues = {k for k, v in attributs_mouillage.corrections().items() if v.get("relu") == "oui"}
    return calculer(lieux, d["par_cle"], sources, lire_ia(), corrections.lire()["lieux"], relues, lire_surveillance(aujourdhui),
                    aujourdhui, d["chemins_lieux"], imp.PAYS)


def rapport(res):
    i = res["indicateurs"]
    print(f"{i['fiches']} fiches · notes " + " ".join(f"{n} {i['notes'][n]}" for n in NOTES))
    print(f"  sources complètes {i['completes']} · ports avec leur site {i['ports_site']}/{i['ports']}")
    li = i["liens"]
    print(f"  liens : confirmés {li['confirmes']}, actifs {li['actifs']}, à vérifier {li['a_verifier']}, bloqués {li['bloques']}, morts {li['morts']}")
    print(f"  vérifiées {i['verifiees']} · jamais vérifiées {i['jamais_verifiees']} · propositions du site en attente {i['attente_site']}"
          f" · faits d’agents en attente {i['attente_faits']}")
    s = i["surveillance"]
    print("  surveillance : " + (f"{s['pages']} pages, passage du {s['date']}, {s['changements_7j']} changement(s) sur 7 jours, "
                                 f"{s['en_retard']} en retard" if s else "état absent"))
    print("À vérifier d'abord :")
    for f in a_verifier(res["fiches"], 10):
        print(f"  {f['note']} {f['nom']} ({f['pays']}, {f['type']}) : {' ; '.join(f['raisons'])}")


def main():
    import donnees
    res = mesurer(donnees.charger())
    rapport(res)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(json.dumps(res, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


if __name__ == "__main__":
    main()
