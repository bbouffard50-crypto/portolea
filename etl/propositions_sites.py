"""Mises à jour de fiche lues sur les sites officiels surveillés (suite de D107) : faits seulement, validés par le fondateur.

Usage : python3 etl/propositions_sites.py [--essai]
  Lancé chaque jour après etl/surveillance_sources.py (.github/workflows/surveillance-sources.yml). Pour chaque changement à
  relire d'une page propre à une fiche (niveau « lieu » de data/review/sources-reference.csv) qui n'a pas encore été lu,
  Gemini (palier gratuit, etl/veille_gemini.py) reçoit les seuls passages changés et les valeurs actuelles des faits qu'un site
  peut changer (prix, VHF, places, réservation, horaires de pont, statut réglementaire), et répond par un JSON contraint.
  Le code ne garde une proposition que si sa citation est écrite mot pour mot dans les passages, que la valeur est permise
  (completer_ia.verifier), qu'un montant ou un nombre figure dans la citation, et qu'elle change la fiche.
  Les propositions vont, en attente (relu vide, source « site »), dans data/review/attributs-ia.csv ou attributs-ports-ia.csv :
  le mail de validation du lundi (D126, un mail par semaine) les montre sur la page des vidéos (D093) ; acceptées, elles remplacent la valeur de la fiche ; refusées, jamais
  reproposées. Rien ne change sur le site sans ce choix.
  Cache des réponses : data/raw/surveillance/ia.json (gardé sur la branche `donnees`, comme l'état de la surveillance).
  --essai : affiche les dossiers sans appeler Gemini ni rien écrire.
"""
import json
import os
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI))
import completer_ia as ci  # noqa: E402
import surveillance_sources as ss  # noqa: E402
import veille_gemini  # noqa: E402
from completer_ia import RACINE, donnees, fiche_auto  # noqa: E402

CACHE = ss.DOSSIER / "ia.json"
# Ce qu'une page officielle peut changer : des faits datés, jamais l'abri, le fond ou la tenue.
FAITS = {"mouillage": ("prix_montant", "prix_devise", "prix_detail", "bouees", "statut", "statut_detail"),
         "port": ("prix_montant", "prix_devise", "prix_unite", "prix_inclus", "vhf", "places", "places_visiteurs", "reservation",
                  "pont", "visiteurs")}
MAX_CITATION = 200
NOMBRE = re.compile(r"\d+(?:[.,]\d+)?")


def schema(champs):
    return {"type": "object", "required": ["propositions"], "properties": {"propositions": {"type": "array", "items": {
        "type": "object", "required": ["champ", "valeur", "citation"], "properties": {
            "champ": {"type": "string", "enum": list(champs)}, "valeur": {"type": "string"}, "citation": {"type": "string"}}}}}}


def consigne(genre, nom, zone, champs, extraits):
    """`champs` : {champ : {libelle, actuel, valeurs?}} ; `extraits` : passages nouveaux de la page officielle de la fiche."""
    return (f"Tu mets à jour la fiche d'un {genre} du guide nautique Portolea : {nom} ({zone}). Voici des passages qui viennent "
            "d'apparaître sur son site officiel, puis les champs de la fiche avec leur valeur actuelle et, pour un champ à choix, "
            "les valeurs permises (donne la clé). Propose une valeur seulement si un passage l'écrit clairement pour ce lieu-ci "
            "et qu'elle diffère de la valeur actuelle. Un prix : un nombre seul, "
            + ("pour une nuit d'un voilier de 12 m" if genre == "port" else "par nuit")
            + " ; un texte : court, reformulé, sans nom de site. `citation` : les mots exacts du passage qui le disent, "
            f"{MAX_CITATION} caractères au plus. Rien de sûr : une liste vide.\n"
            f"Passages : {json.dumps(extraits, ensure_ascii=False)}\nChamps : {json.dumps(champs, ensure_ascii=False)}")


def _norme(t):
    t = unicodedata.normalize("NFKC", t or "").lower()
    return re.sub(r"\s+", " ", t.replace("’", "'")).strip()


def controler(reponse, extraits, actuels, cibles, champs):
    """Les propositions recevables : [{champ, valeur, citation}] (voir le docstring du module)."""
    texte = _norme(" \n ".join(extraits))
    gardees = []
    for p in (reponse or {}).get("propositions", []):
        citation = str(p.get("citation", "")).strip()[:MAX_CITATION]
        if p.get("champ") not in champs or len(citation) < 8 or _norme(citation) not in texte:
            continue
        v = ci.verifier([{**p, "confiance": "moyenne", "source": "site"}], [p["champ"]], cibles, ("site",))
        if not v:
            continue
        champ, valeur = v[0]["champ"], v[0]["valeur"]
        if champ in ci.NUMERIQUES and not any(float(n.replace(",", ".")) == float(valeur.replace(",", "."))
                                              for n in NOMBRE.findall(citation)):
            continue
        if _norme(str(actuels.get(champ, ""))) == _norme(valeur):
            continue
        gardees.append({"champ": champ, "valeur": valeur, "citation": citation})
    return gardees


def a_lire(etat):
    """[(changement, [clés des fiches propres à la page])] des changements pas encore lus par le LLM."""
    return [(c, [f[1] for f in c["fiches"] if f[0] == "lieu"]) for c in etat.get("changements", [])
            if not c.get("lu_ia") and any(f[0] == "lieu" for f in c["fiches"])]


def run(etat, ia, aujourdhui, essai=False, charger=None):
    """Lit les changements dus ; ajoute les propositions aux CSV ; renvoie le nombre de propositions ajoutées."""
    d = (charger or donnees.charger)()
    lieux = {l["ext_key"]: l for l in fiche_auto.escales(d, set())}
    dus = [(c, [k for k in cles if k in lieux]) for c, cles in a_lire(etat)]
    if not dus:
        return 0
    fiches, passages = ci.redigees(), fiche_auto.passages()
    fondateurs = {"mouillage": ci.am.corrections(), "port": ci.ap.corrections()}
    sorties = {"mouillage": ci.SORTIE, "port": ci.SORTIE_PORT}
    lignes = {g: ci.lire(sorties[g]) for g in sorties}
    connues = {g: {(r["lieu"], r["champ"], r["valeur"]) for r in lignes[g]} for g in sorties}
    officiels = None
    ajoutees = 0
    for c, cles in dus:
        for cle in cles:
            l = lieux[cle]
            genre = "port" if l["type"] == "port_marina" else "mouillage"
            cibles = ci.CIBLES_PORT if genre == "port" else ci.CIBLES
            if genre == "port" and officiels is None:
                import services_port
                officiels = services_port.officiels()
            _, nom, zone, a = ci.attributs_lieu(d, l, genre == "port", fiches, fondateurs[genre], passages, officiels)
            champs = {}
            for champ in FAITS[genre]:
                titre, g, valeurs = cibles[champ]
                champs[champ] = {"libelle": titre, "actuel": a.get(champ) or ""}
                if g != "texte":
                    champs[champ]["valeurs"] = {v: t for v, t in valeurs}
            if essai:
                print(consigne(genre, nom, zone, champs, c["extraits"]), "\n")
                continue
            rep = ia._demander("site", consigne(genre, nom, zone, champs, c["extraits"]), schema(champs))
            if rep is None:  # plafond ou panne : le changement reste à lire au passage suivant
                continue
            for p in controler(rep, c["extraits"], a, cibles, champs):
                k = (cle, p["champ"], p["valeur"])
                if k in connues[genre]:  # déjà proposée, acceptée ou refusée : jamais deux fois
                    continue
                connues[genre].add(k)
                noms = dict(cibles[p["champ"]][2])
                actuel = " ; ".join(noms.get(v, v) for v in str(a.get(p["champ"]) or "").split(";") if v) or "vide"
                lignes[genre].append({"lieu": cle, "champ": p["champ"], "valeur": p["valeur"], "confiance": "moyenne",
                                      "source": "site", "url": c["url"], "date": aujourdhui.isoformat(), "relu": "",
                                      "justification": f"Site officiel, changé le {c['date']} : « {p['citation'][:80]} » "
                                                       f"(actuellement : {actuel})"[:ci.LONGUEUR_JUSTIFICATION]})
                ajoutees += 1
        if not essai and not ia.arret:  # lu en entier : plus jamais relu
            c["lu_ia"] = aujourdhui.isoformat()
    if not essai:
        for g in sorties:
            ci.ecrire(lignes[g], sorties[g])
    return ajoutees


def main():
    aujourdhui = date.today()
    etat = ss.lire_etat()
    essai = "--essai" in sys.argv
    cle = os.environ.get("GEMINI_API_KEY", "")
    if not cle and not essai:
        print("Sans clé GEMINI_API_KEY : aucun changement lu.")
        return
    ia = veille_gemini.Gemini(cle, cache=CACHE)
    n = run(etat, ia, aujourdhui, essai)
    if not essai:
        ia.enregistrer()
        ss.ecrire_etat(etat)
    print(f"{n} mises à jour de fiche proposées ; {ia.appels} appels Gemini" + (f" ({ia.arret})" if ia.arret else ""))


if __name__ == "__main__":
    main()
