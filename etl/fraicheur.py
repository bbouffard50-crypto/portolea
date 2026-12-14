"""Alarme de fraîcheur (D104) : ce qui vieillit sur le site sans que personne ne le voie.

Usage : python3 etl/fraicheur.py [--envoyer]
  Chaque info a une durée de vie. Le rapport liste ce qui l'a dépassée : flux rapides arrêtés (météo, sargasses),
  événements dont la prochaine édition est passée, sources de la veille qui ne répondent plus, pays sans aucune source
  d'événements, fiches inchangées depuis 18 mois, sites de référence qui ont changé (D107). Aucun LLM, une seule requête réseau (le flux météo publié).
  --envoyer : envoie le rapport par mail au fondateur s'il contient une alerte (RESEND_CLE, VIDEOS_DESTINATAIRE).
  Lancé chaque lundi après la veille des événements (.github/workflows/veille-evenements.yml).
"""
import csv
import json
import os
import sys
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "site"))
import evenements  # noqa: E402
sys.path.insert(0, str(RACINE / "etl"))
import surveillance_sources  # noqa: E402

SOURCES = RACINE / "data/review/sources-evenements.csv"
ETAT_VEILLE = RACINE / "data/review/veille-evenements.json"
MAJ_FICHES = RACINE / "site/contenu/maj-fiches.json"
METEO = (os.environ.get("PORTOLEA_METEO") or "https://portolea-meteo.pages.dev").rstrip("/")
TEMOIN = "grenade/carriacou/tyrrel-bay.json"  # une fiche toujours couverte par la météo et les sargasses
EXPEDITEUR = "Portolea <videos@portolea.com>"

# Durées de vie.
METEO_MAX = timedelta(hours=18)  # 4 passages par jour : au-delà, deux exécutions ont manqué
SARGASSES_MAX = timedelta(days=3)  # au-delà, la fiche cache déjà le bloc
FICHE_MAX = timedelta(days=548)  # 18 mois sans aucun changement
ECHECS_MAX = 2  # passages de suite sans réponse : la source est morte
ESCALES_MIN = 5  # un pays qui a au moins autant d'escales mérite sa veille d'événements


def flux(maintenant, lire=None):
    """Alertes sur les flux rapides, lus sur le fichier publié de la fiche témoin."""
    try:
        p = lire() if lire else json.loads(urllib.request.urlopen(urllib.request.Request(
            f"{METEO}/{TEMOIN}", headers={"User-Agent": "PortoleaBot/0.1 (alarme de fraicheur)"}), timeout=60).read())
    except (OSError, ValueError) as ex:
        return [f"Flux météo illisible ({METEO}/{TEMOIN}) : {ex}"]
    alertes = []
    produite = datetime.strptime(p["produite"], "%Y-%m-%dT%H:%MZ").replace(tzinfo=timezone.utc)
    if maintenant - produite > METEO_MAX:
        alertes.append(f"Météo arrêtée : dernière prévision du {produite:%d/%m à %H h} UTC (workflow « Météo et AIS »).")
    sg = p.get("sargasses")
    if not sg:
        alertes.append("Sargasses absentes du flux météo (rapport NOAA introuvable ?).")
    elif maintenant.date() - date.fromisoformat(sg["observe"]) > SARGASSES_MAX:
        alertes.append(f"Sargasses arrêtées : dernier constat du {sg['observe']} (cwcgom.aoml.noaa.gov/SIR).")
    return alertes


def evenements_passes(liste, aujourdhui):
    """Événements publiés dont la prochaine édition est finie : la fiche n'affiche plus de date, il faut la nouvelle."""
    return sorted(f"{ev['zone'].split('/')[0]} · {ev['nom']} (édition du {ev['prochaine'].split('/')[0]})"
                  for ev in liste if ev["prochaine"] and not evenements.a_venir(ev["prochaine"], aujourdhui))


def sources(registre, etat, escales_par_pays):
    """(sources mortes, pays sans veille) d'après le registre de la veille et son état."""
    suivies = [s for s in registre if s["suivi"] == "oui"]
    mortes = sorted(f"{s['zone']} · {s['url']} ({etat[s['id']]['echecs']} échecs, code {etat[s['id']].get('code')})"
                    for s in suivies if etat.get(s["id"], {}).get("echecs", 0) >= ECHECS_MAX)
    couverts = {s["zone"] for s in suivies}
    sans = sorted(f"{pays} ({n} escales)" for pays, n in escales_par_pays.items() if n >= ESCALES_MIN and pays not in couverts)
    return mortes, sans


def surveillance_arretee(etat, aujourdhui):
    """Alerte si la surveillance des sites de référence (D107) n'a pas tourné depuis 3 jours."""
    vu = (etat.get("passage") or {}).get("date")
    if not vu:
        return ["Surveillance des sites de référence : aucun passage connu (workflow « Surveillance des sites de référence »)."]
    if aujourdhui - date.fromisoformat(vu) > timedelta(days=3):
        return [f"Surveillance des sites de référence arrêtée : dernier passage le {vu}."]
    return []


def fiches_figees(registre, aujourdhui):
    limite = (aujourdhui - FICHE_MAX).isoformat()
    return sorted(chemin for chemin, x in registre.items() if x["date"] < limite)


def rapport(maintenant, lire_flux=None):
    """{titre de section : [lignes]} ; seules les sections non vides comptent comme alertes."""
    sys.path.insert(0, str(RACINE / "site"))
    import donnees
    import fiche_auto
    d = donnees.charger()
    par_pays = {}
    for lieu in fiche_auto.escales(d, set()):
        pays = d["par_cle"][lieu["zone_key"]]["pays"]
        par_pays[pays] = par_pays.get(pays, 0) + 1
    with open(SOURCES, newline="", encoding="utf-8") as f:
        registre = list(csv.DictReader(f))
    etat = json.loads(ETAT_VEILLE.read_text(encoding="utf-8"))["sources"] if ETAT_VEILLE.exists() else {}
    mortes, sans = sources(registre, etat, par_pays)
    figees = fiches_figees(json.loads(MAJ_FICHES.read_text(encoding="utf-8")), maintenant.date()) if MAJ_FICHES.exists() else []
    surveillance = surveillance_sources.lire_etat()
    return {
        "Flux rapides": flux(maintenant, lire_flux) + surveillance_arretee(surveillance, maintenant.date()),
        "Sites de référence qui ont changé (à relire)": [
            f"{c['fiches'][0][2]} · {c['url']} : « {c['extraits'][0]} »"
            for c in surveillance_sources.recents(surveillance, maintenant.date())],
        "Événements à redater": evenements_passes(evenements.lire(), maintenant.date()),
        "Sources d'événements mortes": mortes,
        "Pays sans aucune source d'événements": sans,
        "Fiches inchangées depuis 18 mois": figees,
    }


def texte(r, maintenant):
    lignes = [f"Fraîcheur du site au {maintenant:%d/%m/%Y}"]
    for titre, items in r.items():
        lignes.append(f"\n{titre} : {len(items) or 'rien à signaler'}")
        lignes += [f"  - {x}" for x in items[:30]]
        if len(items) > 30:
            lignes.append(f"  … et {len(items) - 30} autres")
    return "\n".join(lignes)


def main():
    maintenant = datetime.now(timezone.utc)
    r = rapport(maintenant)
    corps = texte(r, maintenant)
    print(corps)
    n = sum(len(x) for x in r.values())
    if "--envoyer" in sys.argv and n:
        donnees = json.dumps({"from": EXPEDITEUR, "to": [os.environ["VIDEOS_DESTINATAIRE"]],
                              "subject": f"Portolea : {n} infos à rafraîchir", "text": corps}, ensure_ascii=False).encode()
        requete = urllib.request.Request("https://api.resend.com/emails", data=donnees, method="POST",
                                         headers={"Content-Type": "application/json", "User-Agent": "Portolea",
                                                  "Authorization": "Bearer " + os.environ["RESEND_CLE"]})
        urllib.request.urlopen(requete, timeout=60).read()
        print("Mail envoyé.")


if __name__ == "__main__":
    main()
