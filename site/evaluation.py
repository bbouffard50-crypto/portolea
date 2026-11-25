"""Nootik score (D029, docs/ALGORITHME-SCORE.md) : note sur 10 de chaque critère, des cinq groupes et du lieu, nuit, usages.

Code pur : barèmes et règles en tables (referentiel.py). Un critère sans valeur sort de la moyenne et baisse la confiance ;
« sans objet » ne compte pas ; un mouillage interdit n'a pas de note ; plafonds de sécurité.
"""
import re

import referentiel as R

TENUE_FOND = {"sable": 10, "vase_compacte": 9, "sable_vaseux": 8, "vase": 7, "vase_molle": 5, "gravier": 4, "galets": 3,
              "herbier": 2, "corail": 1, "roche": 1, "dalle": 0}  # barème du fondateur (24/11), corail ajouté
POIDS_VENT = {"E": 35, "NE": 25, "SE": 20, "N": 7, "S": 5, "NO": 3, "SO": 3, "O": 2}  # part du vent annuel aux Antilles (à recalculer, ERA5)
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


def critere(a, cle):
    """(valeur, note, origine) d'un critère : « saisi » (valeur choisie : fondateur, guides, web), « calcule », ou rien."""
    v = a.get(cle)
    if (cle, v) in R.NOTE_VALEUR and cle != "debarquement":
        return v, R.NOTE_VALEUR[(cle, v)], "saisi"
    if cle in CALCUL:
        v, n = CALCUL[cle](a)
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


def libelle(note):
    if note is None:
        return "Pas encore de note"
    return "Excellent" if note >= 9 else "Très bon" if note >= 8 else "Bon" if note >= 7 else "Correct" if note >= 5 else "Mitigé"


def evaluer(a):
    """Nootik score d'un mouillage d'après ses attributs (attributs_mouillage.attributs) :
    {interdit, note, libelle, confiance, part_connue, plafond, groupes, criteres, nuit, usages, adapte, deconseille, debutant}."""
    a = a or {}
    crit, notes = [], {}
    for cle, nom, groupe, _, _ in R.CRITERES:
        v, n, origine = critere(a, cle)
        sans_objet = v is not None and n is None
        notes[cle] = n
        crit.append({"cle": cle, "libelle": nom, "groupe": groupe, "valeur": v, "origine": origine, "sans_objet": sans_objet,
                     "valeur_libelle": R.LIBELLE_VALEUR.get((cle, v), "Non renseigné"),
                     "note": None if n is None else round(n, 1), "etoiles": None if n is None else round(n) / 2})
    applicables = {c["cle"] for c in crit if not c["sans_objet"]}

    groupes, poids_global = [], {}
    for g, nom, poids_g, poids in R.GROUPES:
        poids_a = {c: p for c, p in poids.items() if c in applicables}
        note_g = _pondere(notes, poids_a)[0] if poids_a else None
        groupes.append({"cle": g, "libelle": nom, "note": None if note_g is None else round(note_g, 1), "poids": poids_g})
        total = sum(p for c, p in poids.items() if c in applicables) or 1
        poids_global.update({c: poids_g * p / total for c, p in poids.items() if c in applicables})
    part = sum(p for c, p in poids_global.items() if notes[c] is not None) / (sum(poids_global.values()) or 1)
    notes_g = {g["cle"]: g["note"] for g in groupes}
    poids_g = {g["cle"]: g["poids"] for g in groupes}
    note = _pondere(notes_g, poids_g)[0]

    interdit = a.get("statut") == "interdit"
    securite_connus = sum(1 for c in R.GROUPES[0][3] if notes.get(c) is not None)
    plafond = None
    if interdit or securite_connus < 2 or part < 0.25:  # 25 % des poids (fondateur, 25/11 ; 40 % avant)
        note = None
    else:
        for c, seuil, maximum, raison in PLAFONDS:
            if notes.get(c) is not None and notes[c] <= seuil and note > maximum:
                note, plafond = float(maximum), raison
        note = round(note, 1)

    usages, adapte, deconseille = [], [], []
    for cle, (nom, exclusions, poids) in USAGES.items():
        raison = "mouillage interdit" if interdit else None
        if not raison and cle == "nuit" and nuit(a, notes) == "jour":
            raison = "mouillage de jour"
        raison = raison or next((r for c, seuil, r in exclusions if notes.get(c) is not None and notes[c] <= seuil), None)
        poids = {c: p for c, p in poids.items() if c in applicables}
        n, connue = _pondere(notes, poids) if poids else (None, 0.0)
        n = None if raison or n is None or connue < 0.5 else round(n, 1)
        usages.append({"cle": cle, "libelle": nom, "note": n, "exclu": raison})
        if raison:
            deconseille.append((nom, raison))
        elif n is not None and n < SEUIL_DECONSEILLE:
            deconseille.append((nom, "note basse"))
        elif n is not None and n >= SEUIL_ADAPTE:
            adapte.append(nom)
    debutant = [r for c, seuil, r in DEBUTANT if notes.get(c) is not None and notes[c] <= seuil]
    return {"interdit": interdit, "note": note, "libelle": "Interdit" if interdit else libelle(note),
            "confiance": "elevee" if part >= 0.75 else "moyenne" if part >= 0.5 else "estimee", "part_connue": round(part, 2),
            "plafond": plafond, "groupes": groupes, "criteres": crit, "nuit": nuit(a, notes), "usages": usages,
            "adapte": adapte, "deconseille": deconseille, "debutant": debutant}
