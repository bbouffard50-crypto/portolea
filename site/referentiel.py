"""Référentiel d'un mouillage (D029) : docs/REFERENTIEL-MOUILLAGE.md et docs/ALGORITHME-SCORE.md.

Deux familles : les faits (décrire) et les critères notés (évaluer). Chaque valeur de critère a une note sur 10 ;
les étoiles de mer affichées valent la note ÷ 2. Six critères se calculent à partir des faits (le fondateur peut les forcer).
Ce module ne fait que des tables et des conversions ; le calcul des notes est dans evaluation.py.
"""
import re

SECTEURS = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")
OUI_NON = (("oui", "Oui"), ("non", "Non"))
PRESENCE = (("sur_place", "Sur place"), ("proximite", "À proximité (1 à 3 km)"), ("absent", "Absent"))

# Type d'installation, commun aux ports et aux mouillages (fondateur, 15/12/2026) : une valeur = un repère de carte (reperes.PAR_NATURE).
# Un mouillage le reçoit d'office de son type de mouillage (attributs_mouillage.nature_auto), le fondateur peut le forcer.
NATURES = (("marina", "Marina"), ("ancre", "Mouillage à l’ancre"), ("bouee", "Mouillage sur bouée"),
           ("ancre_bouee", "Mouillage sur bouée ou à l’ancre"), ("plaisance_public", "Port de plaisance public"), ("quai", "Quai, ponton"),
           ("peche", "Port de pêche"), ("commerce", "Port de commerce"))

# Faits : (clé, libellé, genre, valeurs). genre : choix (une valeur), multi (plusieurs, séparées par « ; »), texte.
FAITS = [
    ("nature", "Type d’installation", "choix", NATURES),
    ("amarrage", "Type de mouillage", "multi", (("ancre", "Ancre"), ("bouee", "Bouée"), ("quai", "Quai"), ("aussiere", "Aussière à terre"))),
    ("bouees", "Bouées : nombre, gestionnaire, réservation, longueur ou tonnage maximal", "texte", ()),
    ("capacite", "Capacité", "choix", (("petite", "1 à 3 bateaux"), ("moyenne", "Une dizaine de bateaux"), ("grande", "Grand plan d’eau"))),
    ("fond", "Nature du fond", "multi", (("sable", "sable"), ("sable_vaseux", "sable vaseux"), ("vase_compacte", "vase compacte"),
                                          ("vase", "vase"), ("vase_molle", "vase molle"), ("gravier", "gravier"), ("galets", "galets"),
                                          ("herbier", "herbier"), ("corail", "corail"), ("roche", "roche"), ("dalle", "dalle rocheuse"))),
    ("profondeur", "Profondeur (m, ex. 3–8)", "texte", ()),
    ("tirant_max", "Tirant d’eau maximal (m)", "texte", ()),
    ("longueur_max", "Longueur maximale (m)", "texte", ()),
    # D118 : la marée (le niveau monte et descend) et le courant (l'eau se déplace) sont deux faits distincts.
    ("maree", "Marée", "choix", (("oui", "Oui, à prendre en compte"), ("non", "Non, négligeable"))),
    ("courant", "Courant", "choix", (("oui", "Oui, à prendre en compte"), ("non", "Non, négligeable"))),
    ("courant_detail", "Courant : de marée ou permanent, force, direction, quand passer", "texte", ()),
    ("assechement", "Assèche à basse mer", "choix", (("oui", "Assèche : le bateau échoue à basse mer"), ("partiel", "Assèche en partie"),
                                                     ("non", "Reste à flot"))),
    ("acces_maree", "Accès selon la marée", "choix", (("seuil", "Seuil ou barre : passage autour de la pleine mer"),
                                                      ("ecluse", "Écluse ou porte : horaires liés à la marée"), ("non", "À toute marée"))),
    ("acces_fenetre", "Accès : heures de part et d’autre de la pleine mer (ex. 2)", "texte", ()),
    ("acces_detail", "Accès selon la marée : hauteur du seuil, horaires, précision", "texte", ()),
    ("abri_de", "Secteurs abrités du vent", "multi", tuple((s, s) for s in SECTEURS)),
    ("houle_de", "Houle venant de", "multi", tuple((s, s) for s in SECTEURS)),
    ("vent_irregulier", "Vent irrégulier (rafales, catabatiques, évitage)", "choix", OUI_NON),
    ("saison", "Saison défavorable", "texte", ()),
    ("abri_cyclonique", "Abri cyclonique", "choix", (("oui", "Trou à cyclone reconnu"), ("reglemente", "Réglementé en cas d’alerte"),
                                                     ("non", "À quitter en cas d’alerte"))),
    ("statut", "Statut réglementaire", "choix", (("autorise", "Autorisé"), ("bouees", "Bouées obligatoires"),
                                                 ("restreint", "Restreint (zone, période)"), ("interdit", "Interdit"))),
    ("statut_detail", "Détail du statut (texte court)", "texte", ()),
    ("clearance", "Clearance sur place", "choix", OUI_NON),
    ("clearance_detail", "Port d’entrée le plus proche", "texte", ()),
    ("trajet_annexe", "Trajet en annexe", "choix", (("court", "Court (moins de 200 m)"), ("moyen", "Moyen"), ("long", "Long ou exposé au clapot"))),
    ("debarque_mouille", "Débarquement les pieds dans l’eau", "choix", OUI_NON),
    ("prix_montant", "Prix par nuit (nombre ; 0 = gratuit)", "texte", ()),
    ("prix_devise", "Devise", "choix", (("EUR", "€"), ("USD", "US$"), ("XCD", "EC$"), ("BSD", "BS$"), ("BBD", "BB$"), ("TTD", "TT$"),
                                        ("ANG", "Florin (ANG)"), ("AWG", "Florin (AWG)"), ("DOP", "Peso (DOP)"))),
    ("prix_detail", "Détail du prix", "texte", ()),
    ("tenue_experience", "Tenue constatée", "choix", (("bonne", "Bonne tenue confirmée"), ("derapages", "Dérapages signalés"))),
    ("activites", "Activités", "multi", (("plongee", "plongée"), ("randonnee", "randonnée"), ("glisse", "glisse"), ("peche", "pêche"),
                                         ("observation", "nature"), ("visite", "culture et patrimoine"),
                                         ("gastronomie", "marchés et gastronomie"), ("excursion", "excursions"))),
    ("surete_note", "Sûreté : précision", "texte", ()),
    ("calme_note", "Calme : précision", "texte", ()),
    ("affluence_periode", "Période chargée", "texte", ()),
]

# Critères notés : (clé, libellé, groupe, calculé ?, [(valeur, libellé, note sur 10 ou None pour « sans objet »)]).
CRITERES = [
    ("abri_vent", "Abri du vent", "securite", True, [("tous_temps", "Abri tous temps", 10), ("alizes", "Bien abrité des alizés", 8),
                                                      ("partiel", "Abri partiel", 6), ("peu", "Peu abrité", 4), ("expose", "Exposé", 1)]),
    ("roulis", "Houle et roulis", "securite", False, [("calme", "Plan d’eau calme", 10), ("leger", "Léger roulis", 8),
                                                      ("certaines", "Rouleur par certaines houles ou sillages", 5),
                                                      ("souvent", "Souvent rouleur", 3), ("tres", "Très rouleur", 1)]),
    ("tenue", "Tenue", "securite", True, [("excellente", "Excellente", 10), ("bonne", "Bonne", 8), ("correcte", "Correcte", 6),
                                          ("incertaine", "Incertaine", 4), ("mauvaise", "Mauvaise", 2), ("dangereuse", "Dangereuse", 0)]),
    ("approche", "Approche", "securite", False, [("nuit", "Facile, même de nuit", 10), ("jour", "Facile de jour", 8),
                                                 ("balise", "Dangers balisés, attention", 6), ("delicate", "Délicate, de jour seulement", 3),
                                                 ("technique", "Technique : récifs, casiers", 1)]),
    ("surete", "Sûreté", "securite", False, [("aucun", "Aucun incident connu", 10), ("vigilance", "Vigilance habituelle", 7),
                                             ("vols", "Vols d’annexe signalés", 3), ("graves", "Incidents graves", 0)]),
    ("calme", "Calme", "confort", False, [("silencieux", "Silencieux", 10), ("calme", "Calme", 8), ("anime_jour", "Animé en journée", 6),
                                          ("anime_soir", "Animé le soir", 4), ("bruyant", "Bruyant la nuit", 1)]),
    ("affluence", "Affluence", "confort", False, [("seul", "Souvent seul", 10), ("quelques", "Quelques bateaux", 8),
                                                  ("frequente", "Fréquenté", 6), ("plein", "Souvent plein", 3), ("bonde", "Bondé", 1)]),
    ("eau", "Qualité de l’eau", "confort", False, [("cristalline", "Cristalline", 10), ("claire", "Claire", 8), ("correcte", "Correcte", 6),
                                                   ("trouble", "Trouble", 3), ("polluee", "Polluée", 0)]),
    ("nuisances", "Nuisances", "confort", False, [("aucune", "Aucune", 10), ("ponctuelles", "Ponctuelles, selon le vent ou la saison", 6),
                                                  ("frequentes", "Fréquentes : odeurs, sargasses, moustiques", 2)]),
    ("debarquement", "Débarquement", "terre", True, [("ponton", "Ponton d’annexe", 10), ("plage_facile", "Plage facile", 8),
                                                     ("ressac", "Quai ou plage avec ressac", 5), ("difficile", "Difficile", 3),
                                                     ("impossible", "Impossible", 0)]),
    ("plage", "Plage", "terre", False, [("remarquable", "Plage remarquable", 10), ("belle", "Belle plage", 8), ("petite", "Petite plage", 6),
                                        ("peu", "Plage peu engageante", 3), ("sans_objet", "Pas de plage", None)]),
    ("avitaillement", "Avitaillement", "terre", True, [("bourg", "Bourg complet", 10), ("base", "Commerces de base", 8),
                                                       ("restaurant", "Restaurant ou snack", 5), ("depannage", "Dépannage", 3),
                                                       ("sans_objet", "Rien à terre", None)]),
    ("services_nautiques", "Services nautiques", "terre", True, [("complets", "Complets : chantier, carburant, eau", 10),
                                                                 ("essentiels", "Essentiels : eau, carburant", 8), ("partiels", "Partiels", 5),
                                                                 ("depannage", "Dépannage", 3), ("sans_objet", "Aucun", None)]),
    ("fonds_marins", "Fonds marins", "nature", False, [("exceptionnels", "Exceptionnels", 10), ("tres_beaux", "Très beaux", 8),
                                                       ("interessants", "Intéressants", 6), ("pauvres", "Pauvres", 3), ("rien", "Rien à voir", 1)]),
    ("paysage", "Paysage", "nature", False, [("exceptionnel", "Exceptionnel", 10), ("tres_beau", "Très beau", 8), ("agreable", "Agréable", 6),
                                             ("ordinaire", "Ordinaire", 4), ("urbain", "Urbain ou industriel", 2)]),
    ("prix", "Prix", "prix", True, [("gratuit", "Gratuit", 10), ("modique", "Modique", 8), ("moyen", "Moyen", 6), ("cher", "Cher", 3),
                                    ("tres_cher", "Très cher", 1)]),
]
GROUPES = [("securite", "Sécurité", 35, {"abri_vent": 25, "roulis": 25, "tenue": 25, "approche": 15, "surete": 10}),
           ("confort", "Confort", 20, {"calme": 30, "affluence": 25, "eau": 25, "nuisances": 20}),
           ("terre", "À terre", 20, {"debarquement": 35, "plage": 25, "avitaillement": 25, "services_nautiques": 15}),
           ("nature", "Nature", 15, {"fonds_marins": 55, "paysage": 45}),
           ("prix", "Prix", 10, {"prix": 100})]
NUIT = (("agreable", "Nuit agréable"), ("calme", "Nuit possible par temps calme"), ("jour", "Mouillage de jour"))

# Autour : (catégorie, [(clé, libellé)]) ; champ svc_<clé>, valeur sur_place, proximite ou absent.
AUTOUR = [
    ("Avitaillement", [("supermarche", "Supermarché ou épicerie"), ("boulangerie", "Boulangerie"), ("marche", "Marché"), ("glace", "Glace")]),
    ("Restauration", [("restaurant", "Restaurant"), ("bar", "Bar ou snack")]),
    ("Eau", [("eau_quai", "Plein d’eau au quai"), ("eau_bidons", "Eau en bidons")]),
    ("Carburant", [("gazole", "Gazole"), ("essence", "Essence")]),
    ("Déchets", [("poubelles", "Poubelles"), ("tri", "Tri sélectif"), ("huiles", "Huiles usagées"), ("eaux_noires", "Pompage des eaux noires")]),
    ("Santé", [("pharmacie", "Pharmacie"), ("medecin", "Médecin"), ("urgences", "Urgences ou hôpital")]),
    ("Réparation", [("mecanique", "Mécanique"), ("voilerie", "Voilerie"), ("electricite", "Électricité, électronique"), ("greement", "Gréement")]),
    ("Accastillage", [("shipchandler", "Shipchandler")]),
    ("Sortie de l’eau", [("travel_lift", "Travel-lift"), ("grue", "Grue"), ("cale", "Cale de halage"), ("carenage", "Aire de carénage")]),
    ("Confort", [("douches", "Douches"), ("laverie", "Laverie"), ("gaz", "Recharge de gaz")]),
    ("Transport et argent", [("location_voiture", "Location de voitures"), ("taxi", "Taxi ou bus"), ("ferry", "Ferry"),
                             ("aeroport", "Aéroport"), ("distributeur", "Distributeur")]),
]
SERVICES = [s for _, liste in AUTOUR for s, _ in liste]
LIBELLE_SERVICE = {s: libelle for _, liste in AUTOUR for s, libelle in liste}

PAR_CLE = {c[0]: c for c in CRITERES}
CALCULES = [c for c, _, _, calcule, _ in CRITERES if calcule]
SAISIS = [c for c, _, _, calcule, _ in CRITERES if not calcule]
LIBELLE_VALEUR = {(c, v): libelle for c, _, _, _, valeurs in CRITERES for v, libelle, _ in valeurs}
NOTE_VALEUR = {(c, v): note for c, _, _, _, valeurs in CRITERES for v, _, note in valeurs}
LIBELLE_FAIT = {(c, v): libelle for c, _, _, valeurs in FAITS for v, libelle in valeurs}

# ---- Port et marina (D052, docs/REFERENTIEL-PORT.md) : mêmes principes, autre grille ----
# Les clés communes aux deux grilles (maree, longueur_max, houle_de, approche, surete, calme, prix…) reprennent la définition
# du mouillage telle quelle : un seul vocabulaire pour les avis et la base (valeurs_permises).
_FAIT = {c: (c, libelle, genre, valeurs) for c, libelle, genre, valeurs in FAITS}
TARIF_PONTON = (("compris", "Compris dans la nuitée"), ("gratuit", "Gratuit"), ("payant", "Payant"))
FAITS_PORT = [
    ("nature", "Type d’installation", "choix", NATURES),
    ("visiteurs", "Accueil des visiteurs", "choix", (("oui", "Oui"), ("reservation", "Sur réservation seulement"),
                                                     ("non", "Non (club privé, pêche, commerce)"))),
    ("tirant_entree", "Tirant d’eau à l’entrée (m)", "texte", ()),
    ("chenal", "Chenal", "choix", (("balise", "Balisé"), ("non_balise", "Non balisé"), ("maree", "Assujetti à la marée"))),
    ("vhf", "Canal VHF", "texte", ()),
    _FAIT["maree"], _FAIT["courant"], _FAIT["courant_detail"],
    _FAIT["assechement"], _FAIT["acces_maree"], _FAIT["acces_fenetre"], _FAIT["acces_detail"],
    ("pont", "Pont, écluse, horaires d’entrée", "texte", ()),
    ("poste", "Type de poste", "multi", (("catway", "Catway ou ponton flottant"), ("pendille", "Pendilles, cul au quai"), ("couple", "À couple"),
                                         ("quai", "Le long d’un quai"), ("bouee", "Bouée du port"))),
    ("places", "Places au total (nombre)", "texte", ()),
    ("places_visiteurs", "Places visiteurs (nombre)", "texte", ()),
    _FAIT["longueur_max"],
    ("tirant_poste", "Tirant d’eau aux postes (m)", "texte", ()),
    ("catamarans", "Catamarans", "choix", (("oui", "Acceptés"), ("limite", "Places larges limitées"), ("non", "Refusés"))),
    ("reservation", "Réservation", "choix", (("en_ligne", "En ligne"), ("telephone", "Téléphone ou VHF"), ("arrivee", "À l’arrivée seulement"),
                                             ("obligatoire", "Obligatoire"))),
    _FAIT["houle_de"],
    _FAIT["abri_cyclonique"],
    ("politique_cyclone", "Consigne cyclonique", "choix", (("reste", "Les bateaux restent"), ("evacuation", "Évacuation imposée"),
                                                           ("ferme", "Port fermé en saison"))),
    ("tension", "Tension au quai", "multi", (("110", "110 V"), ("220", "220 V"), ("380", "380 V"))),
    ("frequence", "Fréquence", "choix", (("50", "50 Hz"), ("60", "60 Hz"))),
    ("amperage", "Ampérage (16 A, 32 A, 50 A…)", "texte", ()),
    ("gardiennage", "Gardiennage", "choix", (("24h", "24 h sur 24"), ("jour", "De jour"), ("aucun", "Aucun"))),
    ("acces_controle", "Accès contrôlé aux pontons", "choix", OUI_NON),
    ("aide_amarrage", "Aide à l’amarrage", "choix", OUI_NON),
    ("langues", "Langues parlées", "multi", (("fr", "français"), ("en", "anglais"), ("es", "espagnol"), ("nl", "néerlandais"))),
    _FAIT["clearance"], _FAIT["clearance_detail"],
    ("prix_montant", "Prix pour un voilier de 12 m (nombre ; 0 = gratuit)", "texte", ()),
    _FAIT["prix_devise"],
    ("prix_unite", "Unité du prix", "choix", (("nuit", "Par nuit et par bateau"), ("pied", "Par pied et par nuit"), ("metre", "Par mètre et par nuit"))),
    ("prix_inclus", "Ce que le prix comprend (eau, électricité, wifi)", "texte", ()),
    ("aeroport_min", "Aéroport (minutes en taxi)", "texte", ()),
    ("saison_pleine", "Période chargée", "texte", ()),
    _FAIT["activites"], _FAIT["surete_note"], _FAIT["calme_note"],
]


def _commun(cle, groupe):
    """Un critère du mouillage repris dans la grille port, dans le groupe du port."""
    c = PAR_CLE[cle]
    return (cle, c[1], groupe, c[3], c[4])


CRITERES_PORT = [
    ("abri_bassin", "Abri du bassin", "securite", False, [("ferme", "Bassin fermé, calme par tout temps", 10), ("calme", "Calme, clapot par vent fort", 8),
                                                          ("ressac", "Ressac par certaines houles", 5), ("agite", "Souvent agité", 3),
                                                          ("intenable", "Intenable par certaines houles", 1)]),
    _commun("approche", "securite"),
    ("installations", "État des installations", "securite", False, [("neuves", "Neuves ou excellentes", 10), ("bonnes", "Bon état", 8),
                                                                     ("correctes", "Correctes", 6), ("vetustes", "Vétustes", 3), ("dangereuses", "Dangereuses", 0)]),
    _commun("surete", "securite"),
    ("services_ponton", "Services au ponton", "services", True, [("complets", "Complets : eau, électricité, carburant, douches, wifi", 10),
                                                                 ("essentiels", "Essentiels : eau, électricité", 8), ("partiels", "Partiels", 5),
                                                                 ("minimaux", "Minimaux", 3), ("aucun", "Aucun", 1)]),
    ("sanitaires", "Sanitaires", "services", False, [("impeccables", "Impeccables", 10), ("corrects", "Corrects", 7), ("vetustes", "Vétustes", 4),
                                                     ("sales", "Sales", 1), ("sans_objet", "Aucun", None)]),
    ("technique", "Technique", "services", True, [("complet", "Complet : levage, mécanique, accastillage", 10), ("partiel", "Partiel", 7),
                                                  ("depannage", "Dépannage", 4), ("aucun", "Aucun", 2)]),
    ("accueil", "Accueil", "confort", False, [("chaleureux", "Chaleureux, aide à l’amarrage", 10), ("bon", "Bon", 8), ("correct", "Correct", 6),
                                              ("indifferent", "Indifférent", 3), ("mauvais", "Mauvais", 1)]),
    ("disponibilite", "Disponibilité des places", "confort", False, [("assuree", "Place presque assurée", 10), ("generalement", "Généralement de la place", 8),
                                                                     ("reserver", "Réserver en saison", 6), ("complet", "Souvent complet", 3),
                                                                     ("rarement", "Rarement de place", 1)]),
    _commun("calme", "confort"),
    ("proprete", "Propreté du bassin et des quais", "confort", False, [("impeccable", "Impeccable", 10), ("correcte", "Correcte", 7),
                                                                       ("negligee", "Négligée", 4), ("polluee", "Polluée : hydrocarbures, déchets", 1)]),
    _commun("nuisances", "confort"),
    _commun("avitaillement", "terre"),
    ("desserte", "Desserte", "terre", True, [("base", "Base de départ : aéroport proche, taxis, location", 10), ("bonne", "Bonne", 8),
                                             ("limitee", "Limitée", 5), ("isolee", "Isolé", 2)]),
    _commun("paysage", "terre"),
    _commun("prix", "prix"),
]
GROUPES_PORT = [("securite", "Abri et accès", 30, {"abri_bassin": 35, "approche": 25, "installations": 25, "surete": 15}),
                ("services", "Services", 25, {"services_ponton": 45, "sanitaires": 25, "technique": 30}),
                ("confort", "Accueil et confort", 20, {"accueil": 30, "disponibilite": 25, "calme": 20, "proprete": 15, "nuisances": 10}),
                ("terre", "À terre et cadre", 15, {"avitaillement": 40, "desserte": 35, "paysage": 25}),
                ("prix", "Prix", 10, {"prix": 100})]

# Au ponton (avec tarif svc_<clé>_tarif) et autour ; les clés communes gardent le libellé du mouillage.
_AUTOUR = dict(AUTOUR)
_NOUVEAUX_SERVICES = {"electricite_quai": "Électricité au quai", "toilettes": "Toilettes", "wifi": "Wifi", "stockage_sec": "Stockage à sec"}
PONTON = tuple((s, LIBELLE_SERVICE.get(s) or _NOUVEAUX_SERVICES[s]) for s in
               ("eau_quai", "electricite_quai", "gazole", "essence", "douches", "toilettes", "wifi", "laverie", "eaux_noires", "poubelles", "tri",
                "huiles", "glace", "gaz"))
AUTOUR_PORT = [
    ("Au ponton", list(PONTON)),
    ("Avitaillement", [s for s in _AUTOUR["Avitaillement"] if s[0] != "glace"]),
    ("Restauration", _AUTOUR["Restauration"]), ("Santé", _AUTOUR["Santé"]), ("Réparation", _AUTOUR["Réparation"]),
    ("Accastillage", _AUTOUR["Accastillage"]),
    ("Sortie de l’eau", _AUTOUR["Sortie de l’eau"] + [("stockage_sec", _NOUVEAUX_SERVICES["stockage_sec"])]),
    ("Transport et argent", _AUTOUR["Transport et argent"]),
]
SERVICES_PORT = [s for _, liste in AUTOUR_PORT for s, _ in liste]
SERVICES_PONTON = [s for s, _ in PONTON]
LIBELLE_SERVICE.update({s: libelle for _, liste in AUTOUR_PORT for s, libelle in liste})
PAR_CLE_PORT = {c[0]: c for c in CRITERES_PORT}
CALCULES_PORT = [c for c, _, _, calcule, _ in CRITERES_PORT if calcule]
SAISIS_PORT = [c for c, _, _, calcule, _ in CRITERES_PORT if not calcule]
LIBELLE_VALEUR.update({(c, v): libelle for c, _, _, _, valeurs in CRITERES_PORT for v, libelle, _ in valeurs})
NOTE_VALEUR.update({(c, v): note for c, _, _, _, valeurs in CRITERES_PORT for v, _, note in valeurs})
LIBELLE_FAIT.update({(c, v): libelle for c, _, _, valeurs in FAITS_PORT for v, libelle in valeurs})

# Les deux grilles, par genre de lieu (« mouillage », « port ») : evaluation.py, l'admin et la fiche lisent celle du lieu.
GRILLES = {"mouillage": {"faits": FAITS, "criteres": CRITERES, "groupes": GROUPES, "autour": AUTOUR, "services": SERVICES, "tarifs": ()},
           "port": {"faits": FAITS_PORT, "criteres": CRITERES_PORT, "groupes": GROUPES_PORT, "autour": AUTOUR_PORT, "services": SERVICES_PORT,
                    "tarifs": tuple(SERVICES_PONTON)}}


def grille(genre):
    return GRILLES["port" if genre in ("port", "port_marina") else "mouillage"]


def champs(genre="mouillage"):
    """[(clé, libellé, valeurs permises ou None)] de tous les champs saisissables du genre, dans l'ordre du formulaire."""
    g = grille(genre)
    o = [(c, libelle, tuple(v for v, _ in valeurs) or None) for c, libelle, _, valeurs in g["faits"]]
    o += [(c, libelle, tuple(v for v, _, _ in valeurs)) for c, libelle, _, _, valeurs in g["criteres"]]
    if g is GRILLES["mouillage"]:
        o += [("nuit", "Nuit (synthèse forcée)", tuple(v for v, _ in NUIT))]
    for s in g["services"]:
        o.append((f"svc_{s}", LIBELLE_SERVICE[s], tuple(v for v, _ in PRESENCE)))
        if s in g["tarifs"]:
            o.append((f"svc_{s}_tarif", f"{LIBELLE_SERVICE[s]} : tarif", tuple(v for v, _ in TARIF_PONTON)))
    return o


MULTIPLES = tuple(dict.fromkeys(c for c, _, genre, _ in FAITS + FAITS_PORT if genre == "multi"))
TEXTES = tuple(dict.fromkeys(c for c, _, genre, _ in FAITS + FAITS_PORT if genre == "texte"))


def _liste(valeur):
    return [v for v in str(valeur or "").split(";") if v and v != "-"]


# ---- Prix : montant et devise lus dans un texte, ramenés en euros (taux fixes, à mettre à jour une fois par mois) ----
TAUX_EUR = {"EUR": 1, "USD": 0.92, "XCD": 0.34, "BSD": 0.92, "BBD": 0.46, "TTD": 0.135, "ANG": 0.51, "AWG": 0.51, "DOP": 0.015}
SYMBOLES = [("USD", r"US\$|USD|\$US"), ("XCD", r"EC\$|XCD"), ("EUR", r"€|EUR|euros?"), ("BSD", r"BS\$|BSD"), ("BBD", r"BB\$|BBD"),
            ("TTD", r"TT\$|TTD"), ("ANG", r"ANG|NAf"), ("AWG", r"AWG|Afl"), ("DOP", r"DOP|RD\$")]
_DEVISE = "|".join(f"(?P<{code}>{motif})" for code, motif in SYMBOLES)
MONTANT = re.compile(rf"(?P<n>\d+(?:[.,]\d+)?)\s?(?:{_DEVISE})|(?:{_DEVISE.replace('?P<', '?P<a')})\s?(?P<m>\d+(?:[.,]\d+)?)", re.I)
GRATUIT = re.compile(r"^\W*gratuit|aucune redevance|pas de redevance|sans redevance|\bfree\b|gratuit (au|à l['’]) ?(mouillage|ancre)", re.I)


def lire_prix(texte):
    """(montant, devise) du premier prix du texte ; ("0", "") s'il dit gratuit d'abord ; None sinon."""
    texte = str(texte or "")
    g, m = GRATUIT.search(texte), MONTANT.search(texte)
    if g and (not m or g.start() <= m.start()):
        return "0", ""
    if not m:
        return None
    nombre = (m.group("n") or m.group("m")).replace(",", ".")
    devise = next((code for code, _ in SYMBOLES if m.group(code) or m.group(f"a{code}")), "")
    return nombre, devise


UNITE_12M = {"pied": 39.37, "metre": 12.0}  # prix au pied ou au mètre : ramené à une nuit pour un voilier de 12 m (D052)


def prix_euros(a):
    """Montant d'une nuit en euros pour un voilier de 12 m, ou None (montant inconnu ou devise sans taux)."""
    try:
        montant = float(str(a.get("prix_montant", "")).replace(",", "."))
    except ValueError:
        return None
    if montant == 0:
        return 0.0
    taux = TAUX_EUR.get(a.get("prix_devise") or "EUR")
    return None if taux is None else montant * taux * UNITE_12M.get(a.get("prix_unite") or "", 1.0)


# ---- Conversion des anciens champs (D016, D024, D025 et D028 du 24/11) vers le référentiel ----
ANCIENS = {  # ancien champ : (nouveau champ, {ancienne valeur : nouvelle valeur})
    "houle": ("roulis", {"abrite": "calme", "variable": "certaines", "rouleur": "souvent"}),
    "securite": ("surete", {"sur": "aucun", "vigilance": "vigilance", "risque": "vols"}),
    "ambiance": ("calme", {"calme": "calme", "anime": "anime_jour", "bruyant": "bruyant"}),
    "affluence": ("affluence", {"faible": "quelques", "moyenne": "frequente", "forte": "plein"}),
    "annexe": ("debarquement", {"oui": "ponton", "non": "difficile"}),
    "plage": ("plage", {"oui": "petite", "non": "sans_objet"}),
    "tenue": ("tenue_experience", {"bonne": "bonne", "mediocre": "derapages"}),
    "eau": ("eau", {"claire": "claire", "trouble": "trouble"}),
    "nuisances": ("nuisances", {"aucune": "aucune", "odeurs": "ponctuelles", "pollution": "frequentes"}),
    "fonds_marins": ("fonds_marins", {"remarquable": "tres_beaux", "correct": "interessants", "pauvre": "pauvres"}),
    "paysage": ("paysage", {"exceptionnel": "tres_beau", "beau": "agreable", "ordinaire": "ordinaire"}),
    "nuit": ("nuit", {"non": "jour"}),
    "statut": ("statut", {v: v for v in ("autorise", "bouees", "restreint", "interdit")}),
}
RENOMMES = {"securite_note": "surete_note", "ambiance_note": "calme_note", "reglemente_detail": "statut_detail"}
GARDES = ("amarrage", "fond", "profondeur", "tirant_max", "longueur_max", "maree", "courant", "courant_detail", "assechement", "acces_maree", "acces_fenetre", "acces_detail",
          "abri_de", "houle_de", "prix_detail",
          "affluence_periode", "relu", "statut_detail", "surete_note", "calme_note")
ACTIVITES_ANCIENNES = {"snorkeling": None, "plage": None}  # notées par Fonds marins et Plage, plus des activités


def depuis_ancien(d):
    """Dict aux anciens champs → dict au référentiel. « - » (le fondateur efface) suit son champ. Les cas ambigus sont omis."""
    o = {}
    for k, v in d.items():
        if k.startswith("_"):
            continue
        v = str(v).strip()
        if k in GARDES:
            o[k] = v
        elif k in RENOMMES:
            o.setdefault(RENOMMES[k], v)
        elif k in ANCIENS:
            cible, table = ANCIENS[k]
            if v == "-":
                o[cible] = "-"
            elif v in table:
                o[cible] = table[v]
        elif k == "activites":
            o[k] = ";".join(a for a in _liste(v) if a not in ACTIVITES_ANCIENNES)
    if d.get("reglemente") == "oui" and "statut" not in o:
        o["statut"] = "restreint"
    elif d.get("reglemente") == "non" and "statut" not in o:
        o["statut"] = "autorise"
    acces, arrivee = d.get("acces"), d.get("arrivee_nuit")
    if acces == "facile":
        o["approche"] = "nuit" if arrivee == "possible" else "jour"
    elif acces == "delicat" or arrivee == "deconseillee":
        o["approche"] = "delicate"
    elif acces == "-":
        o["approche"] = "-"
    prix = None
    if d.get("prix") == "gratuit":
        prix = ("0", "")
    elif d.get("prix_detail"):
        prix = lire_prix(d["prix_detail"])
    if prix:
        o["prix_montant"], devise = prix
        if devise:
            o["prix_devise"] = devise
    if o.get("activites") == "":
        del o["activites"]
    return o


# ---- Faits nouveaux lus dans les guides (mots déclencheurs) ----
VENT_IRREGULIER = re.compile(r"rafales|catabatique|évitage|on tourne|tourne beaucoup|vent tournant|risées", re.I)
CYCLONE_OUI = re.compile(r"trous? à cyclones?|abri cyclonique|abri (en cas de|contre les) cyclones?", re.I)
CYCLONE_REGLE = re.compile(r"arrêtés?|réglement|plan cyclone|autorisation", re.I)
SILLAGES = re.compile(r"sillages?|clapot (des|d['’])\s?(navettes|annexes|ferr)|vagues? des (navettes|bateaux|ferr)", re.I)
PETITE = re.compile(r"(place pour|accueillir|tient) (un|deux|trois|1|2|3|quelques)( à (deux|trois|2|3))? (bateaux|voiliers|yachts)|"
                    r"\b(un|deux|trois|1|2|3) (à (deux|trois|2|3) )?(bateaux|voiliers|yachts) (au )?maximum", re.I)
NEGATION = re.compile(r"(pas d['’e]|pas de |aucune? |ni |sans )(\w+['’ ]){0,2}$", re.I)
MOTS_SERVICES = {
    "supermarche": r"supermarch|supérette|épicerie|carrefour|leader price|8 à huit|minimarket|mini[- ]market",
    "boulangerie": r"boulang|baguette", "marche": r"\bmarchés?\b(?! (aux|de) poissons)", "glace": r"\bglace\b|\bice\b",
    "restaurant": r"restaurants?|restos?\b", "bar": r"\bbars?\b|snacks?|beach bar", "eau_quai": r"eau (au|à) (quai|ponton)|plein d['’]eau|eau douce au",
    "gazole": r"gazole|gasoil|diesel", "essence": r"essence|sans[- ]plomb", "poubelles": r"poubelles?|déchets|ordures|bennes?",
    "eaux_noires": r"pompage|eaux noires", "pharmacie": r"pharmacie", "medecin": r"médecin|cabinet médical|dispensaire",
    "urgences": r"hôpital|urgences|clinique", "mecanique": r"mécani", "voilerie": r"voilerie|sailmaker",
    "electricite": r"électroni|électricien", "greement": r"gréement|gréeur|rigging", "shipchandler": r"shipchandler|accastillage|chandlery",
    "travel_lift": r"travel[- ]?lift|élévateur", "grue": r"\bgrue", "cale": r"cale de halage|slipway", "carenage": r"carénage",
    "douches": r"douches?", "laverie": r"laverie|laundry", "gaz": r"recharge (de |des )?(bouteilles de )?gaz|\bgaz\b",
    "location_voiture": r"location de voitures?|loueurs? de voitures|car rental|location de véhicules", "taxi": r"\btaxis?\b|\bbus\b",
    "ferry": r"\bferry\b|ferries|navette maritime", "aeroport": r"aéroport|aérodrome", "distributeur": r"distributeur|\bDAB\b|\bATM\b|banque",
}
# Faits du web (etl/completer_web.py, rubriques services et terre) : début du libellé → services
WEB_SERVICES = [("Restaurants", ("restaurant",)), ("Bars", ("bar",)), ("Supérette", ("supermarche",)), ("Boulangerie", ("boulangerie",)),
                ("Pharmacie", ("pharmacie",)), ("Distributeur", ("distributeur",)), ("Laverie", ("laverie",)),
                ("Eau potable", ("eau_bidons",)), ("Station-service", ("gazole", "essence")), ("Cale ou chantier", ("cale",)),
                ("Accastillage", ("shipchandler",))]


def services_du_texte(texte):
    """{svc_<clé> : sur_place | absent} d'après un texte de guide ; une mention niée (« pas de laverie ») vaut absent."""
    o = {}
    for phrase in re.split(r"(?<=[.;!?])\s+", texte or ""):
        for s, motif in MOTS_SERVICES.items():
            for m in re.finditer(motif, phrase, re.I):
                nie = NEGATION.search(phrase[:m.start()])
                o.setdefault(f"svc_{s}", "absent" if nie else "sur_place")
    return o


def services_du_web(faits):
    """{svc_<clé> : sur_place} d'après les libellés des faits web (relevés à moins de 1,2 km)."""
    o = {}
    for texte in faits:
        for debut, cles in WEB_SERVICES:
            if texte.startswith(debut):
                o.update({f"svc_{s}": "sur_place" for s in cles})
    return o


def faits_du_texte(amarrage, tout):
    """Faits nouveaux (D029) tirés du passage du guide : vent irrégulier, abri cyclonique, roulis des sillages, capacité, services."""
    o = {}
    if VENT_IRREGULIER.search(amarrage):
        o["vent_irregulier"] = "oui"
    cyclone = next((p for p in re.split(r"(?<=[.;!?])\s+", tout) if CYCLONE_OUI.search(p)), None)
    if cyclone:
        o["abri_cyclonique"] = "reglemente" if CYCLONE_REGLE.search(cyclone) else "oui"
    if SILLAGES.search(tout):
        o["_sillages"] = "oui"
    if PETITE.search(amarrage):
        o["capacite"] = "petite"
    o.update(services_du_texte(tout))
    return o


# ---- Aucune source citée sur les pages (décision du fondateur, 25/11) ----
SOURCES_CITEES = (r"Navily|Noonsite|Waterway ?Guide|Active ?Captain|Navionics|No ?Foreign ?Land|Facebook|Google(?: ?Maps)?|TripAdvisor|"
                  r"Abaco Sun|Caribbean Compass|All At Sea|Boatcible|Doyle(?:['’]s)?\s+(?:cruising\s+)?guide|guide\s+(?:de\s+)?Doyle|Imray|Cruisers? ?Forum|Hisse et Oh|Sandee|Sail ?blogs?|Wikip[ée]dia|Wikidata|OpenStreetMap|OpenSeaMap|\bOSM\b")
_INDICES = r"avis|commentaires?|témoignages?|récits?|blogs?|forums?|fiches?|guides?|sources?|infos?"
_PARENTHESE = re.compile(rf"\s*\((?:[^()]*\b(?:{SOURCES_CITEES}|{_INDICES})\b[^()]*|(?-i:[a-z]+_[a-z_]+|[a-z_]+=[^)]*))\)", re.I)
_SUR = re.compile(rf"\s+(?:cartographiée?s?\s+|relevée?s?\s+)?(?:sur|dans)\s+(?:{SOURCES_CITEES})\b", re.I)
_CLAUSE = re.compile(rf",?\s*(?:selon|d[’']après|signalée?s? (?:sur|par)|décrite? par|cité(?:e|s)? par|info|source\s*:)\s+"
                     rf"(?:(?:un|une|des|les?|la|l[’'])\s*)?(?:(?:site|fiche|page|groupe|blog|guide)\s+)?"
                     rf"(?:{SOURCES_CITEES}|{_INDICES})\b(?:\s+(?:de \d{{4}}|sans date|non datée?|ancien(?:ne)?s?|\d{{4}}))?", re.I)
_NOM = re.compile(SOURCES_CITEES, re.I)


def sans_source(texte):
    """Le texte sans mention de la source d'un fait : parenthèses (« (Navily) », « (témoignage ancien) »), tournures
    (« selon Noonsite », « selon des avis ») ; une proposition qui nomme encore un site est retirée. « Selon la longueur » reste."""
    if not texte:
        return texte
    t = _PARENTHESE.sub("", str(texte))
    t = _SUR.sub("", _CLAUSE.sub("", t))
    parties = [p.strip(" ,") for p in re.split(r"\s*;\s*", t)]
    t = " ; ".join(p for p in parties if p and not _NOM.search(p))
    t = re.sub(r"\s{2,}", " ", t).strip(" ;,")
    return t[:1].upper() + t[1:] if t else ""
