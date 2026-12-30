"""Portolea score (D029, docs/ALGORITHME-SCORE.md) : note sur 10 de chaque critère, des cinq groupes et du lieu, nuit, usages.

Code pur : barèmes et règles en tables (referentiel.py). Un critère sans valeur sort de la moyenne et baisse la confiance ;
« sans objet » ne compte pas ; un mouillage interdit n'a pas de note ; plafonds de sécurité.
"""
import csv
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import avis_officiels
import referentiel as R

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "etl"))
import bassin  # noqa: E402

# Avis publiés des membres (D042, etl/avis_membres.py) : jamais de texte, seulement notes, dates et critères.
AVIS_CSV = Path(__file__).resolve().parent.parent / "data/review/avis-membres.csv"
N0 = 5               # poids de la base initiale : cinq avis la contrebalancent (EVALUATION §10)
N0_ORIGINE = {"fondateur": 10, "saisi": 5, "calcule": 3}  # poids de la valeur de la fiche selon sa source (fondateur, 27/11)
VIEUX_MOIS = 24      # au-delà, un avis pèse moitié moins
POIDS_CONFIANCE = 1.5
SECURITE_AVIS = ("roulis", "approche", "surete", "tenue")  # une baisse pèse double dès un avis, une hausse attend deux avis
BAISSE_SECURITE, HAUSSES_SECURITE = 2.0, 2
TENUE_AVIS = {"derapages": "incertaine", "bonne": "bonne"}  # « L'ancre a-t-elle tenu ? » → critère Tenue de l'avis
PLANCHERS = {("tenue", "bonne")}  # valeurs d'avis qui disent « au moins » : « l'ancre a tenu » ne baisse pas une tenue excellente
SEUIL_CONFORT, CRANS_CONFORT = 3, 2  # écart à arbitrer : 3 avis récents à deux crans ou plus de la fiche, dans le même sens
ECART_ETOILES = 3.0  # étoiles × 2 contre score sur 10, à partir de 3 avis
FAITS_AVIS = ("fond", "amarrage", "trajet_annexe", "profondeur", "prix_montant")  # faits des avis qui remplissent une fiche vide
_AVIS = None

TENUE_FOND = {"sable": 10, "vase_compacte": 9, "sable_vaseux": 8, "vase": 7, "vase_molle": 5, "gravier": 4, "galets": 3,
              "herbier": 2, "corail": 1, "roche": 1, "dalle": 0}  # barème du fondateur (24/11), corail ajouté
POIDS_VENT = bassin.courant()["rose_des_vents"]  # part du vent annuel par secteur dans le bassin (D101 ; à recalculer, ERA5)
PRESENT = ("sur_place", "proximite")

USAGES = {  # libellé, exclusions (critère, note maximale qui exclut, raison), poids
    "nuit": ("Nuit sûre", (("surete", 0, "incidents graves"),), {"tenue": 30, "roulis": 25, "abri_vent": 25, "calme": 10, "approche": 10}),
    "midi": ("Pause déjeuner", (), {"fonds_marins": 25, "plage": 25, "paysage": 20, "eau": 15, "approche": 15}),
    "famille": ("Famille, jeunes enfants", (("roulis", 3, "rouleur"), ("debarquement", 3, "débarquement difficile"),
                                            ("surete", 3, "vols signalés")),
                {"debarquement": 20, "plage": 20, "roulis": 20, "eau": 15, "calme": 10, "avitaillement": 15}),
    "snorkeling": ("Snorkeling et nature", (), {"fonds_marins": 45, "eau": 25, "paysage": 20, "affluence": 10}),
    "technique": ("Escale technique", (), {"services_nautiques": 45, "avitaillement": 20, "debarquement": 20, "abri_vent": 15}),
    "sauvage": ("Sauvage", (), {"affluence": 35, "calme": 30, "paysage": 25, "nuisances": 10}),
}
DEBUTANT = (("approche", 3, "approche délicate"), ("roulis", 3, "rouleur"), ("tenue", 4, "tenue incertaine"))
PLAFONDS = (("tenue", 2, 5, "tenue mauvaise"), ("roulis", 1, 5, "très rouleur"), ("surete", 0, 4, "incidents graves"),
            ("approche", 1, 6, "approche technique"))
SEUIL_ADAPTE, SEUIL_DECONSEILLE = 7.0, 4.0
RAISON_AVIS = "avis officiels défavorables"  # D064 : remplace « incidents graves », « vols signalés » quand l'avis a baissé la sûreté


def _liste(v):
    return R._liste(v)


def _profondeur_min(texte):
    nombres = re.findall(r"\d+(?:[.,]\d+)?", str(texte or ""))
    return float(nombres[0].replace(",", ".")) if nombres else None


# ---- Critères calculés : (valeur, note sur 10) ou (None, None) ----
def tenue(a):
    notes = [TENUE_FOND[f] for f in _liste(a.get("fond")) if f in TENUE_FOND]
    n = None
    if notes:
        meilleur = max(notes)
        mediocres = sum(1 for x in notes if x <= 3) - (1 if meilleur <= 3 else 0)
        n = max(min(notes), meilleur - min(3, mediocres))  # fonds mêlés : on vise la meilleure tache
    experience = a.get("tenue_experience")
    if experience == "derapages":
        n = 3 if n is None else min(n, 3)
    elif experience == "bonne":
        n = 8 if n is None else max(n, 8)
    if n is not None and (_profondeur_min(a.get("profondeur")) or 0) > 15:
        n = max(0, n - 1)
    if n is None:
        return None, None
    v = ("excellente" if n >= 9 else "bonne" if n >= 7 else "correcte" if n >= 5 else "incertaine" if n >= 3
         else "mauvaise" if n >= 1 else "dangereuse")
    return v, n


def abri_vent(a):
    secteurs = [s for s in _liste(a.get("abri_de")) if s in POIDS_VENT]
    if not secteurs:
        return None, None
    n = sum(POIDS_VENT[s] for s in secteurs) / 10
    if a.get("vent_irregulier") == "oui":
        n = max(0, n - 2)
    v = ("tous_temps" if n >= 9 and len(secteurs) >= 7 else "alizes" if n >= 7.5 else "partiel" if n >= 5 else "peu" if n >= 2.5
         else "expose")
    return v, n


def _present(a, *services):
    return any(a.get(f"svc_{s}") in PRESENT for s in services)


def _sur_place(a, *services):
    return any(a.get(f"svc_{s}") == "sur_place" for s in services)


def _renseigne(a, *services):
    return any(a.get(f"svc_{s}") for s in services)


def avitaillement(a):
    commerces = ("supermarche", "boulangerie", "marche", "restaurant", "bar")
    if all(_sur_place(a, s) for s in ("supermarche", "boulangerie", "restaurant")):
        v = "bourg"
    elif _sur_place(a, "supermarche"):
        v = "base"
    elif _sur_place(a, "restaurant", "bar"):
        v = "restaurant"
    elif _present(a, *commerces):
        v = "depannage"
    elif _renseigne(a, *commerces):
        v = "sans_objet"
    else:
        return None, None
    return v, R.NOTE_VALEUR[("avitaillement", v)]


def services_nautiques(a):
    eau, carburant = _present(a, "eau_quai", "eau_bidons"), _present(a, "gazole", "essence")
    reparation = _present(a, "mecanique", "voilerie", "electricite", "greement")
    sortie, accastillage = _present(a, "travel_lift", "grue", "cale", "carenage"), _present(a, "shipchandler")
    if eau and carburant and (reparation or sortie) and accastillage:
        v = "complets"
    elif eau and carburant:
        v = "essentiels"
    elif eau or carburant or _present(a, "eaux_noires"):
        v = "partiels"
    elif reparation or sortie or accastillage:
        v = "depannage"
    elif _renseigne(a, *R.SERVICES):
        v = "sans_objet"
    else:
        return None, None
    return v, R.NOTE_VALEUR[("services_nautiques", v)]


def prix(a):
    euros = R.prix_euros(a)
    if euros is None:
        return None, None
    v = "gratuit" if euros == 0 else "modique" if euros <= 10 else "moyen" if euros <= 25 else "cher" if euros <= 50 else "tres_cher"
    return v, R.NOTE_VALEUR[("prix", v)]


def debarquement(a):
    v = a.get("debarquement")
    if not v:
        if a.get("_ponton"):
            v = "ponton"
        elif a.get("plage") in ("remarquable", "belle", "petite") and a.get("roulis") in ("calme", "leger"):
            v = "plage_facile"
        else:
            return None, None
    n = R.NOTE_VALEUR[("debarquement", v)]
    n -= {"moyen": 1, "long": 2}.get(a.get("trajet_annexe"), 0) + (1 if a.get("debarque_mouille") == "oui" else 0)
    return v, max(0, n)


CALCUL = {"tenue": tenue, "abri_vent": abri_vent, "avitaillement": avitaillement, "services_nautiques": services_nautiques,
          "prix": prix, "debarquement": debarquement}


# ---- Port et marina (D052, docs/REFERENTIEL-PORT.md §2) : critères calculés depuis « Au ponton » et « Autour » ----
def services_ponton(a):
    """Au ponton, « sur place » seulement : l'eau à 2 km n'est pas l'eau au quai."""
    eau, electricite = _sur_place(a, "eau_quai"), _sur_place(a, "electricite_quai")
    gazole, douches, wifi = _sur_place(a, "gazole"), _sur_place(a, "douches"), _sur_place(a, "wifi")
    if eau and electricite and gazole and douches and wifi:
        v = "complets"
    elif eau and electricite and (douches or gazole):
        v = "essentiels"
    elif eau or electricite:
        v = "partiels"
    elif _sur_place(a, *R.SERVICES_PONTON):
        v = "minimaux"
    elif _renseigne(a, *R.SERVICES_PONTON):
        v = "aucun"
    else:
        return None, None
    return v, R.NOTE_VALEUR[("services_ponton", v)]


TECHNIQUE = ("travel_lift", "grue", "mecanique", "voilerie", "electricite", "greement", "shipchandler", "cale", "carenage", "stockage_sec")


def technique(a):
    levage, mecanique, accastillage = _present(a, "travel_lift", "grue"), _present(a, "mecanique"), _present(a, "shipchandler")
    if levage and mecanique and accastillage:
        v = "complet"
    elif levage or (mecanique and accastillage):
        v = "partiel"
    elif _present(a, *TECHNIQUE):
        v = "depannage"
    elif _renseigne(a, *TECHNIQUE):
        v = "aucun"
    else:
        return None, None
    return v, R.NOTE_VALEUR[("technique", v)]


def desserte(a):
    minutes = _profondeur_min(a.get("aeroport_min"))
    aeroport = (minutes is not None and minutes <= 45) or _present(a, "aeroport")
    taxi, location, ferry = _present(a, "taxi"), _present(a, "location_voiture"), _present(a, "ferry")
    if aeroport and (taxi or location):
        v = "base"
    elif taxi and location:
        v = "bonne"
    elif taxi or ferry:
        v = "limitee"
    elif minutes is not None or _renseigne(a, "taxi", "location_voiture", "ferry", "aeroport"):
        v = "isolee"
    else:
        return None, None
    return v, R.NOTE_VALEUR[("desserte", v)]


def prix_port(a):
    """Nuit pour 12 m en euros (R.prix_euros ramène le pied et le mètre) : seuils d'un port, plus hauts qu'au mouillage."""
    euros = R.prix_euros(a)
    if euros is None:
        return None, None
    v = "gratuit" if euros == 0 else "modique" if euros <= 30 else "moyen" if euros <= 60 else "cher" if euros <= 100 else "tres_cher"
    return v, R.NOTE_VALEUR[("prix", v)]


CALCUL_PORT = {"services_ponton": services_ponton, "technique": technique, "avitaillement": avitaillement, "desserte": desserte, "prix": prix_port}
USAGES_PORT = {
    "escale": ("Escale d’une nuit", (("surete", 0, "incidents graves"),), {"abri_bassin": 30, "approche": 25, "disponibilite": 20, "prix": 15, "accueil": 10}),
    "technique": ("Escale technique", (("technique", 2, "aucun service technique"),), {"technique": 45, "services_ponton": 20, "abri_bassin": 20, "avitaillement": 15}),
    "base": ("Base de départ", (), {"desserte": 30, "avitaillement": 25, "services_ponton": 20, "accueil": 15, "disponibilite": 10}),
    "cyclonique": ("Saison cyclonique et hivernage", (), {"abri_bassin": 30, "technique": 25, "surete": 25, "installations": 20}),
    "budget": ("Petit budget", (("prix", 1, "très cher"),), {"prix": 55, "services_ponton": 25, "avitaillement": 20}),  # sans le prix, moins de la moitié des poids : pas affiché
    "famille": ("Famille", (("surete", 3, "vols signalés"),), {"sanitaires": 25, "calme": 20, "surete": 20, "avitaillement": 20, "proprete": 15}),
}
PLAFONDS_PORT = (("abri_bassin", 1, 5, "intenable par houle"), ("installations", 0, 4, "installations dangereuses"),
                 ("surete", 0, 4, "incidents graves"), ("approche", 1, 6, "approche technique"))
DEBUTANT_PORT = (("approche", 3, "approche délicate"),)


def _ferme_mouillage(a):
    """Sans note : mouillage interdit, ou halte de jour déclarée (fondateur, guide) : D137, 23/12, personne n'y dort."""
    return "Interdit" if a.get("statut") == "interdit" else "Mouillage de jour" if a.get("nuit") == "jour" else None


def _ferme_port(a):
    return "Pas de place visiteurs" if a.get("visiteurs") == "non" else None


def _exclu_mouillage(a, notes, usage):
    return "mouillage de jour" if usage == "nuit" and nuit(a, notes) == "jour" else None


def _exclu_port(a, notes, usage):
    return "à quitter en cas d’alerte" if usage == "cyclonique" and a.get("abri_cyclonique") == "non" else None


# Par genre : critères et groupes (referentiel), critères calculés, usages, plafonds, filtre débutant, fermeture (pas de note,
# libellé à la place), raison d'exclusion d'un usage tirée des faits, raison d'exclusion quand le lieu est fermé.
RAISONS_FERME = {"Interdit": "mouillage interdit", "Mouillage de jour": "mouillage de jour", "Pas de place visiteurs": "pas de place visiteurs"}
GRILLES = {
    "mouillage": {"criteres": R.CRITERES, "groupes": R.GROUPES, "calcul": CALCUL, "usages": USAGES, "plafonds": PLAFONDS, "debutant": DEBUTANT,
                  "ferme": _ferme_mouillage, "exclu": _exclu_mouillage, "raison_ferme": "mouillage interdit"},
    "port": {"criteres": R.CRITERES_PORT, "groupes": R.GROUPES_PORT, "calcul": CALCUL_PORT, "usages": USAGES_PORT, "plafonds": PLAFONDS_PORT,
             "debutant": DEBUTANT_PORT, "ferme": _ferme_port, "exclu": _exclu_port, "raison_ferme": "pas de place visiteurs"},
}


def grille(genre):
    return GRILLES["port" if genre in ("port", "port_marina") else "mouillage"]


def critere(a, cle, genre="mouillage"):
    """(valeur, note, origine) d'un critère : « saisi » (valeur choisie : fondateur, guides, web), « calcule », ou rien."""
    v = a.get(cle)
    if (cle, v) in R.NOTE_VALEUR and cle != "debarquement":
        return v, R.NOTE_VALEUR[(cle, v)], "saisi"
    calcul = grille(genre)["calcul"]
    if cle in calcul:
        v, n = calcul[cle](a)
        if v is not None:
            return v, n, "saisi" if a.get(cle) == v else "calcule"
    return None, None, None


def nuit(a, notes=None):
    """Synthèse : agreable, calme (par temps calme) ou jour ; None faute de données. Le fondateur peut la forcer (champ « nuit »)."""
    if a.get("nuit") in ("agreable", "calme", "jour"):
        return a["nuit"]
    if notes is None:
        notes = {c: critere(a, c)[1] for c in ("abri_vent", "roulis", "tenue", "calme")}
    r, t, ab, ca = notes.get("roulis"), notes.get("tenue"), notes.get("abri_vent"), notes.get("calme")
    if (r is not None and r <= 3) or (t is not None and t <= 3):
        return "jour"
    if r is None or t is None:
        return None
    if r >= 8 and t >= 8 and ab is not None and ab >= 8 and (ca is None or ca >= 6):
        return "agreable"
    return "calme"


def _pondere(notes, poids):
    """(moyenne pondérée des critères notés, part des poids connus). Les poids passés ne contiennent que des critères applicables."""
    connus = {c: p for c, p in poids.items() if notes.get(c) is not None}
    if not connus:
        return None, 0.0
    return sum(notes[c] * p for c, p in connus.items()) / sum(connus.values()), sum(connus.values()) / sum(poids.values())


def lire_avis(chemin=AVIS_CSV):
    """{lieu : [{note, visite, confiance, criteres}]} du CSV des avis publiés ; {} sans fichier."""
    if not chemin.exists():
        return {}
    o = {}
    with chemin.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            try:
                criteres = json.loads(r.get("criteres") or "{}")
            except ValueError:
                criteres = {}
            autres = {}
            for c in ("conditions", "faits"):  # colonnes ajoutées le 27/11 : absentes d'un ancien export
                try:
                    autres[c] = json.loads(r.get(c) or "{}")
                except ValueError:
                    autres[c] = {}
            o.setdefault(r["lieu"], []).append({"id": int(r["id"]), "note": int(r["note"]), "visite": r.get("visite") or "", "confiance": r.get("confiance") == "oui",
                                                "criteres": criteres if isinstance(criteres, dict) else {}, **autres})
    return o


def avis_du_lieu(lieu):
    """Les avis publiés d'un lieu, lus une fois par construction."""
    global _AVIS
    if _AVIS is None:
        _AVIS = lire_avis()
    return _AVIS.get(lieu, [])


def age_mois(avis, aujourd_hui=None):
    """Mois écoulés depuis le séjour ; None sans date lisible."""
    aujourd_hui = aujourd_hui or date.today()
    v = avis.get("visite") or ""
    try:
        return (aujourd_hui.year - int(v[:4])) * 12 + aujourd_hui.month - int(v[5:7])
    except ValueError:
        return None


def poids_avis(avis, aujourd_hui=None):
    """1, × 1,5 pour un contributeur de confiance, ÷ 2 au-delà de 24 mois de séjour."""
    w = POIDS_CONFIANCE if avis.get("confiance") else 1.0
    age = age_mois(avis, aujourd_hui)
    return w * 0.5 if age is not None and age > VIEUX_MOIS else w


def criteres_avis(avis):
    """Les critères d'un avis, plus la Tenue tirée du fait « L'ancre a-t-elle tenu ? » quand l'avis ne la note pas."""
    c = dict(avis.get("criteres") or {})
    t = TENUE_AVIS.get((avis.get("faits") or {}).get("tenue_experience"))
    if t:
        c.setdefault("tenue", t)
    return c


def poids_conditions(cle, note, avis):
    """Houle et roulis noté par houle forte ou vent de plus de 25 nd : un mauvais roulis pèse moitié moins (les conditions
    l'expliquent), un plan d'eau calme pèse 1,5 (il a tenu par gros temps)."""
    c = avis.get("conditions") or {}
    if cle != "roulis" or (c.get("houle") != "forte" and c.get("force") != "tres_fort"):
        return 1.0
    return 0.5 if note <= 5 else 1.5 if note >= 8 else 1.0


def n0_fiche(a, cle, origine):
    """Poids de la valeur de la fiche face aux avis : fondateur 10, guides, web ou IA 5, calculée 3, vide 0."""
    if origine is None:
        return 0
    return N0_ORIGINE["fondateur"] if cle in (a.get("_fondateur") or ()) else N0_ORIGINE.get(origine, N0)


def note_avec_avis(cle, note_initiale, avis, aujourd_hui=None, n0=N0):
    """(note, valeur la plus citée, n) d'un critère d'après les avis : moyenne bayésienne (n0 × note initiale + Σ poids × note)
    / (n0 + Σ poids) ; sans note initiale, la moyenne pondérée des avis. (None, None, 0) si aucun avis ne renseigne le critère.
    Sécurité (SECURITE_AVIS) : un avis plus bas que la fiche pèse double ; plus haut, il ne compte qu'à partir de deux tels avis."""
    notes = []
    for a in avis:
        v = criteres_avis(a).get(cle)
        n = R.NOTE_VALEUR.get((cle, v))
        if n is not None and not ((cle, v) in PLANCHERS and note_initiale is not None and n < note_initiale):
            notes.append((n, poids_avis(a, aujourd_hui) * poids_conditions(cle, n, a), v))
    if note_initiale is not None and cle in SECURITE_AVIS:
        if sum(1 for n, _, _ in notes if n > note_initiale) < HAUSSES_SECURITE:
            notes = [x for x in notes if x[0] <= note_initiale]
        notes = [(n, w * BAISSE_SECURITE if n < note_initiale else w, v) for n, w, v in notes]
    if not notes:
        return None, None, 0
    somme, poids = sum(n * w for n, w, _ in notes), sum(w for _, w, _ in notes)
    note = somme / poids if note_initiale is None or not n0 else (n0 * note_initiale + somme) / (n0 + poids)
    return note, Counter(v for _, _, v in notes).most_common(1)[0][0], len(notes)


def faits_avis(avis):
    """{champ : (valeur, confirmé)} des faits constatés par les avis, pour remplir une fiche vide : la valeur la plus citée
    (fond et amarrage : valeurs séparées par « ; »), profondeur « min–max » en mètres, prix par nuit seulement ; confirmé
    quand deux avis au moins la donnent."""
    o = {}
    for champ in FAITS_AVIS:
        vals = []
        for a in avis:
            f = a.get("faits") or {}
            if champ == "profondeur":
                v = f.get("profondeur_m")
                v = float(v) if isinstance(v, (int, float)) and v > 0 else None
            elif champ == "prix_montant":
                v = (f.get("prix_montant"), f.get("prix_devise") or "EUR") if f.get("prix_unite") in (None, "nuit") and isinstance(
                    f.get("prix_montant"), (int, float)) else None
            else:
                v = ";".join(sorted(f[champ])) if isinstance(f.get(champ), list) else f.get(champ)
            if v not in (None, ""):
                vals.append(v)
        if not vals:
            continue
        if champ == "profondeur":
            bas, haut = min(vals), max(vals)
            texte = f"{bas:g}" if bas == haut else f"{bas:g}–{haut:g}"
            o[champ] = (texte, len(vals) >= 2 and haut - bas <= 2)
        else:
            v, n = Counter(vals).most_common(1)[0]
            o[champ] = (v, n >= 2)
    if "prix_montant" in o:
        (montant, devise), ok = o.pop("prix_montant")
        o["prix_montant"], o["prix_devise"] = (f"{montant:g}", ok), (devise, ok)
    return o


def resume_avis(avis):
    """(n, moyenne des notes sur 5 à une décimale, répartition {5: n, …, 1: n}) ; (0, None, {}) sans avis."""
    if not avis:
        return 0, None, {}
    notes = [a["note"] for a in avis]
    return len(notes), round(sum(notes) / len(notes), 1), {k: notes.count(k) for k in (5, 4, 3, 2, 1)}


def libelle(note):
    if note is None:
        return "Pas encore de note"
    return "Excellent" if note >= 9 else "Très bon" if note >= 8 else "Bon" if note >= 7 else "Correct" if note >= 5 else "Mitigé"


def evaluer(a, avis=None, genre="mouillage"):
    """Portolea score d'un mouillage (attributs_mouillage.attributs) ou d'un port (`genre` = port, grille D052) d'après ses attributs :
    {interdit, note, libelle, confiance, part_connue, plafond, groupes, criteres, nuit, usages, adapte, deconseille, debutant, nb_avis}.
    `interdit` : le lieu n'a pas de note (mouillage interdit, port sans place visiteurs) et `libelle` dit pourquoi.
    `avis` : les avis publiés des membres (sinon ceux du lieu `_lieu` des attributs) : chaque critère qu'ils renseignent
    est pondéré par la moyenne bayésienne de note_avec_avis (D042, EVALUATION §10) ; un critère inconnu prend leur valeur."""
    a = a or {}
    a_confirmer_ = a.get("_c", set())  # D148 (règle transitoire du 29/12) : les faits C notent, la confiance plafonne à « moyenne »
    g = grille(genre)
    mouillage = g is GRILLES["mouillage"]
    if avis is None:
        avis = avis_du_lieu(a["_lieu"]) if a.get("_lieu") else []
    officiel = avis_officiels.du_lieu(a["_lieu"]) if a.get("_lieu") else None  # D064
    plafond_surete = avis_officiels.PLAFOND_SURETE.get(officiel["niveau"]) if officiel else None
    abaisse = False  # la sûreté vient de l'avis officiel, plus basse que celle des faits
    crit, notes = [], {}
    for cle, nom, groupe, _, _ in g["criteres"]:
        v, n, origine = critere(a, cle, genre)
        sans_objet = v is not None and n is None
        nb = 0
        if avis and not sans_objet:
            n2, v2, nb = note_avec_avis(cle, n, avis, n0=n0_fiche(a, cle, origine))
            if nb:
                n, v, origine = n2, v if v is not None else v2, origine or "avis"
        if cle == "surete" and plafond_surete is not None and not sans_objet and (n is None or n > plafond_surete):
            n, v, origine, abaisse = float(plafond_surete), "avis_officiel", "avis_officiel", True
        notes[cle] = n
        crit.append({"cle": cle, "libelle": nom, "groupe": groupe, "valeur": v, "origine": origine, "sans_objet": sans_objet, "avis": nb,
                     "a_confirmer": cle in a_confirmer_ and origine == "saisi" and not nb,
                     "valeur_libelle": f"Avis officiels : {officiel['libelle'].lower()}" if v == "avis_officiel"
                     else R.LIBELLE_VALEUR.get((cle, v), "Non renseigné"),
                     "note": None if n is None else round(n, 1), "etoiles": None if n is None else round(n) / 2})
    applicables = {c["cle"] for c in crit if not c["sans_objet"]}

    groupes, poids_global = [], {}
    for cle_g, nom, poids_g, poids in g["groupes"]:
        poids_a = {c: p for c, p in poids.items() if c in applicables}
        note_g = _pondere(notes, poids_a)[0] if poids_a else None
        groupes.append({"cle": cle_g, "libelle": nom, "note": None if note_g is None else round(note_g, 1), "poids": poids_g})
        total = sum(p for c, p in poids.items() if c in applicables) or 1
        poids_global.update({c: poids_g * p / total for c, p in poids.items() if c in applicables})
    part = sum(p for c, p in poids_global.items() if notes[c] is not None) / (sum(poids_global.values()) or 1)
    notes_g = {g["cle"]: g["note"] for g in groupes}
    poids_g = {g["cle"]: g["poids"] for g in groupes}
    note = _pondere(notes_g, poids_g)[0]

    ferme = g["ferme"](a)
    interdit = ferme is not None
    securite_connus = sum(1 for c in g["groupes"][0][3] if notes.get(c) is not None)
    plafond = None
    if interdit or securite_connus < 2 or part < 0.25:  # 25 % des poids (fondateur, 25/11 ; 40 % avant)
        note = None
    else:
        for c, seuil, maximum, raison in g["plafonds"]:
            if notes.get(c) is not None and notes[c] <= seuil and note > maximum:
                note, plafond = float(maximum), RAISON_AVIS if c == "surete" and abaisse else raison
        note = round(note, 1)

    usages, adapte, deconseille = [], [], []
    for cle, (nom, exclusions, poids) in g["usages"].items():
        raison = RAISONS_FERME[ferme] if interdit else g["exclu"](a, notes, cle)
        raison = raison or next((RAISON_AVIS if c == "surete" and abaisse else r for c, seuil, r in exclusions
                                 if notes.get(c) is not None and notes[c] <= seuil), None)
        poids = {c: p for c, p in poids.items() if c in applicables}
        n, connue = _pondere(notes, poids) if poids else (None, 0.0)
        n = None if raison or n is None or connue < 0.5 else round(n, 1)
        usages.append({"cle": cle, "libelle": nom, "note": n, "exclu": raison})
        if raison and not interdit:  # fermé : le libellé le dit une fois, pas une fois par usage (Chub Cay, 23/12)
            deconseille.append((nom, raison))
        elif n is not None and n < SEUIL_DECONSEILLE:
            deconseille.append((nom, "note basse"))
        elif n is not None and n >= SEUIL_ADAPTE:
            adapte.append(nom)
    debutant = [r for c, seuil, r in g["debutant"] if notes.get(c) is not None and notes[c] <= seuil]
    return {"genre": "mouillage" if mouillage else "port", "interdit": interdit, "note": note, "libelle": ferme if interdit else libelle(note),
            "confiance": "moyenne" if part >= 0.75 and any(c["a_confirmer"] for c in crit) else "elevee" if part >= 0.75 else "moyenne" if part >= 0.5 else "estimee",
            "part_connue": round(part, 2), "a_confirmer": sum(1 for c in crit if c["a_confirmer"]),
            "plafond": plafond, "groupes": groupes, "criteres": crit, "nuit": nuit(a, notes) if mouillage else None, "usages": usages,
            "adapte": adapte, "deconseille": deconseille, "debutant": debutant, "nb_avis": len(avis),
            # D137 : usage réel pour le classement : halte de jour déclarée (fondateur ou guide), amarrage jamais confirmé
            "halte_jour": mouillage and a.get("nuit") == "jour",
            "amarrage_incertain": mouillage and bool(a.get("amarrage")) and all(m.endswith("?") for m in str(a["amarrage"]).split(";")),
            "avis_officiel": {"niveau": officiel["niveau"], "libelle": officiel["libelle"]} if officiel else None}


def etat_avis(cle, fiche, valeur, genre="mouillage"):
    """Ce que la valeur d'un avis fait à celle de la fiche : complete (fiche vide), confirme, ecart (un cran), conflit (deux crans
    ou plus, ou sécurité plus basse que la fiche)."""
    if fiche is None:
        return "complete"
    if valeur == fiche or ((cle, valeur) in PLANCHERS and R.NOTE_VALEUR.get((cle, valeur), 0) <= R.NOTE_VALEUR.get((cle, fiche), 0)):
        return "confirme"
    rangs = [x[0] for x in next((c[4] for c in grille(genre)["criteres"] if c[0] == cle), ())]
    if fiche not in rangs or valeur not in rangs:
        return "ecart"
    if cle in SECURITE_AVIS and rangs.index(valeur) > rangs.index(fiche):
        return "conflit"
    return "conflit" if abs(rangs.index(valeur) - rangs.index(fiche)) >= CRANS_CONFORT else "ecart"


def _plage(texte):
    nombres = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", str(texte or ""))]
    return (min(nombres), max(nombres)) if nombres else None


def ecarts(a, avis=None, genre="mouillage", aujourd_hui=None, score=None):
    """Ce que les avis publiés contredisent sur la fiche, pour l'admin (« Écarts à arbitrer ») : [{cle, libelle, type, valeur_fiche,
    fiche, valeur, avis, n}]. securite : un avis récent (≤ 24 mois) plus bas que la fiche sur un critère de SECURITE_AVIS ;
    confort : SEUIL_CONFORT avis récents à CRANS_CONFORT crans ou plus de la fiche, dans le même sens ; fait : un fait constaté qui ne
    recoupe pas celui de la fiche (hors faits remplis par les avis) ; etoiles : la moyenne des étoiles × 2 à plus de ECART_ETOILES
    du score sur 10 (`score`, sinon evaluer()), à partir de trois avis."""
    a = a or {}
    if avis is None:
        avis = avis_du_lieu(a["_lieu"]) if a.get("_lieu") else []
    recents = [x for x in avis if (age_mois(x, aujourd_hui) or 0) <= VIEUX_MOIS]
    o = []
    for cle, nom, _, _, valeurs in grille(genre)["criteres"]:
        v, n, _ = critere(a, cle, genre)
        rangs = [x[0] for x in valeurs]
        if n is None or v not in rangs:
            continue
        cites = [c for c in (criteres_avis(x).get(cle) for x in recents) if c in rangs and R.NOTE_VALEUR.get((cle, c)) is not None]
        groupes = []
        if cle in SECURITE_AVIS:
            groupes.append(("securite", [c for c in cites if R.NOTE_VALEUR[(cle, c)] < n and (cle, c) not in PLANCHERS]))
        else:
            for sens in (1, -1):
                loin = [c for c in cites if (rangs.index(c) - rangs.index(v)) * sens >= CRANS_CONFORT]
                groupes.append(("confort", loin if len(loin) >= SEUIL_CONFORT else []))
        for genre_ecart, liste in groupes:
            if liste:
                w = Counter(liste).most_common(1)[0][0]
                o.append({"cle": cle, "libelle": nom, "type": genre_ecart, "valeur_fiche": v, "fiche": R.LIBELLE_VALEUR.get((cle, v), v),
                          "valeur": w, "avis": R.LIBELLE_VALEUR.get((cle, w), w), "n": len(liste)})
    remplis = a.get("_avis") or ()
    for champ, (v, _) in faits_avis(recents).items():
        actuel = a.get(champ)
        if champ in remplis or not actuel or champ == "prix_devise":
            continue
        if champ in ("fond", "amarrage"):  # « ancre? » : mode probable des guides, il compte comme « ancre »
            contredit = not {x.rstrip("?") for x in _liste(v)} & {x.rstrip("?") for x in _liste(actuel)}
        elif champ == "profondeur":
            p, r = _plage(actuel), _plage(v)
            contredit = bool(p and r) and (r[0] > p[1] + 1 or r[1] < p[0] - 1)
        elif champ == "prix_montant":
            continue  # les prix changent avec la saison et le change : remplir seulement
        else:
            contredit = v != actuel
        if contredit:
            libelle_ = R._FAIT.get(champ, (champ, champ))[1]
            texte = lambda x: ", ".join(R.LIBELLE_FAIT.get((champ, y), y) for y in _liste(x)) or str(x)  # noqa: E731
            o.append({"cle": champ, "libelle": libelle_, "type": "fait", "valeur_fiche": actuel, "fiche": texte(actuel),
                      "valeur": v, "avis": texte(v), "n": sum(1 for x in recents if (x.get("faits") or {}).get(
                          "profondeur_m" if champ == "profondeur" else champ) not in (None, "", []))})
    if len(avis) >= 3:
        note = score if score is not None else evaluer(a, avis, genre)["note"]
        moyenne = sum(x["note"] for x in avis) / len(avis)
        if note is not None and abs(moyenne * 2 - note) > ECART_ETOILES:
            o.append({"cle": "etoiles", "libelle": "Étoiles des marins et Portolea score", "type": "etoiles", "valeur_fiche": note,
                      "fiche": f"score {note:.1f}/10", "valeur": round(moyenne, 1), "avis": f"{moyenne:.1f}/5 ({moyenne * 2:.1f}/10)",
                      "n": len(avis)})
    return o
