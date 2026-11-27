# Prompts Gemini : qualifier une fiche (mouillage, port, marina)

Clés et valeurs = celles de `site/referentiel.py` (FAITS, CRITERES, AUTOUR, versions `_PORT`) : la réponse s'importe sans retraduction.
Les critères **calculés** (abri du vent, tenue, débarquement, avitaillement, services, technique, desserte, prix) ne sont pas demandés : on fournit les faits, le code calcule.
À utiliser avec la recherche Google activée (Gemini « Deep Research » ou Gemini 2.5 Pro avec Grounding). Remplacer les `{…}` avant l'envoi.

---

## 1. Mouillage

```text
Tu es un documentaliste nautique expert des Antilles et des Caraïbes. Tu qualifies UN mouillage pour un guide nautique.
Ton travail : rechercher sur le web, recouper, puis remplir une fiche structurée de façon EXHAUSTIVE, champ par champ.

## Le mouillage
- Nom : {NOM}
- Pays / île / région : {PAYS} / {ILE} / {REGION}
- Coordonnées (WGS 84, repère et non point d'approche) : {LAT}, {LON}
- Ce que je sais déjà (à vérifier, compléter, corriger) : {INFOS_EN_BASE}

## Règles (impératives)
1. Cherche dans : guides nautiques, cartes marines et instructions nautiques, sites officiels (parcs marins, autorités portuaires,
   douanes, préfectures, arrêtés), OpenStreetMap/OpenSeaMap, offices de tourisme, récits de navigateurs et forums de plaisanciers.
   Recoupe au moins deux sources pour chaque valeur notée ; signale les contradictions.
2. N'INVENTE RIEN. Si une information est introuvable, mets "v": null. Une case vide vaut mieux qu'une valeur fausse.
   Ne déduis pas une valeur d'un mouillage voisin ; ne confonds pas avec un lieu homonyme (vérifie les coordonnées).
3. Faits seulement : ne recopie AUCUN texte, avis, description ou photo d'un site. Les champs texte sont courts (≤ 25 mots),
   écrits avec tes propres mots, et ne citent jamais leurs sources (pas de « selon Navily », « d'après les avis »…).
4. Pour les champs à valeurs fermées, utilise EXACTEMENT un des codes listés (ou une liste de codes pour « plusieurs »).
5. Chaque champ : {"v": valeur, "src": ["url", …], "conf": "haute" | "moyenne" | "basse"}.
   haute = source officielle ou ≥ 2 sources concordantes récentes ; moyenne = une source fiable ; basse = indice indirect ou ancien.
6. Les infos datées (tarif, réglementation, incidents) : privilégie les plus récentes, indique l'année dans "note".
7. Réponds UNIQUEMENT par le JSON ci-dessous, complet (toutes les clés présentes, null si inconnu), sans texte avant ni après.

## JSON attendu
{
  "identite": {
    "nom": …, "noms_alternatifs": [texte], "type_confirme": "mouillage" | "autre : préciser",
    "coordonnees_verifiees": {"lat": nombre, "lon": nombre, "ecart_m": nombre}
  },
  "faits": {
    "amarrage":        plusieurs de ["ancre","bouee","quai","aussiere"],
    "bouees":          texte (nombre, gestionnaire, réservation, longueur ou tonnage max),
    "capacite":        "petite" (1 à 3 bateaux) | "moyenne" (une dizaine) | "grande" (grand plan d'eau),
    "fond":            plusieurs de ["sable","sable_vaseux","vase_compacte","vase","vase_molle","gravier","galets","herbier","corail","roche","dalle"],
    "profondeur":      texte "min–max" en mètres, ex. "3–8",
    "tirant_max":      nombre (m),
    "longueur_max":    nombre (m),
    "maree":           "oui" | "non"  (marée ou courant à prendre en compte),
    "abri_de":         plusieurs de ["N","NE","E","SE","S","SO","O","NO"]  (secteurs de VENT dont on est abrité),
    "houle_de":        plusieurs de ["N","NE","E","SE","S","SO","O","NO"]  (secteurs d'où la HOULE rentre),
    "vent_irregulier": "oui" | "non"  (rafales, vents catabatiques, évitage la nuit),
    "saison":          texte (mois défavorables et pourquoi),
    "abri_cyclonique": "oui" (trou à cyclone reconnu) | "reglemente" (réglementé en cas d'alerte) | "non" (à quitter),
    "statut":          "autorise" | "bouees" (bouées obligatoires) | "restreint" (zone, période) | "interdit",
    "statut_detail":   texte (réserve, zone interdite à l'ancre, période, n° ou lien de l'arrêté),
    "clearance":       "oui" | "non"  (formalités de douane possibles sur place),
    "clearance_detail":texte (port d'entrée le plus proche et distance en milles),
    "trajet_annexe":   "court" (< 200 m) | "moyen" | "long" (ou exposé au clapot),
    "debarque_mouille":"oui" | "non"  (débarque-t-on les pieds dans l'eau ?),
    "prix_montant":    nombre par nuit pour un voilier de 12 m (0 = gratuit),
    "prix_devise":     "EUR" | "USD" | "XCD" | "BSD" | "BBD" | "TTD" | "ANG" | "AWG" | "DOP",
    "prix_detail":     texte (unité, qui encaisse, taxe de parc, permis de croisière),
    "tenue_experience":"bonne" (bonne tenue confirmée) | "derapages" (dérapages signalés) | null,
    "activites":       plusieurs de ["plongee","randonnee","glisse","peche","observation","visite","gastronomie","excursion"]
                       (observation = nature : oiseaux, tortues, mangrove ; visite = culture et patrimoine),
    "reperes":         [ {"type": "ponton_annexe" | "epave" | "danger" | "autre", "description": texte, "lat": nombre, "lon": nombre} ],
    "vhf":             texte, "telephone": texte, "site_web": url,
    "surete_note":     texte court, "calme_note": texte court, "affluence_periode": texte (période chargée)
  },
  "criteres": {
    "roulis":      "calme" | "leger" | "certaines" (rouleur par certaines houles ou sillages) | "souvent" | "tres",
    "approche":    "nuit" (facile même de nuit) | "jour" (facile de jour) | "balise" (dangers balisés) | "delicate" (de jour seulement) | "technique" (récifs, casiers),
    "surete":      "aucun" (aucun incident connu) | "vigilance" | "vols" (vols d'annexe signalés) | "graves",
    "calme":       "silencieux" | "calme" | "anime_jour" | "anime_soir" | "bruyant" (la nuit),
    "affluence":   "seul" | "quelques" | "frequente" | "plein" | "bonde",
    "eau":         "cristalline" | "claire" | "correcte" | "trouble" | "polluee",
    "nuisances":   "aucune" | "ponctuelles" (selon vent ou saison) | "frequentes" (odeurs, sargasses, moustiques),
    "plage":       "remarquable" | "belle" | "petite" | "peu" (peu engageante) | "sans_objet" (pas de plage),
    "fonds_marins":"exceptionnels" | "tres_beaux" | "interessants" | "pauvres" | "rien",
    "paysage":     "exceptionnel" | "tres_beau" | "agreable" | "ordinaire" | "urbain"
  },
  "autour": {
    pour CHAQUE service ci-dessous : {"v": "sur_place" | "proximite" | "absent", "nom": texte, "distance_km": nombre, "src": […], "conf": …}
    "supermarche","boulangerie","marche","glace","restaurant","bar","eau_quai","eau_bidons","gazole","essence",
    "poubelles","tri","huiles","eaux_noires","pharmacie","medecin","urgences","mecanique","voilerie","electricite","greement",
    "shipchandler","travel_lift","grue","cale","carenage","douches","laverie","gaz",
    "location_voiture","taxi","ferry","aeroport","distributeur"
    (proximite = 1 à 3 km à pied ou en annexe ; au-delà : absent, avec la distance)
  },
  "mouillages_de_repli": [ {"nom": texte, "distance_milles": nombre, "abrite_de": [secteurs]} ],
  "contradictions": [ {"champ": clé, "valeurs": […], "sources": […]} ],
  "a_verifier_sur_place": [texte]
}
```

---

## 2. Port (port de plaisance public, quai ou port de pêche, champ de bouées géré, port de commerce)

```text
Tu es un documentaliste nautique expert des Antilles et des Caraïbes. Tu qualifies UN port pour un guide nautique destiné
aux plaisanciers de passage (voilier de 12 m, catamaran). Ton travail : rechercher sur le web, recouper, puis remplir une fiche
structurée de façon EXHAUSTIVE, champ par champ.

## Le port
- Nom : {NOM}
- Pays / île / ville : {PAYS} / {ILE} / {VILLE}
- Coordonnées (WGS 84) : {LAT}, {LON}
- Ce que je sais déjà (à vérifier, compléter, corriger) : {INFOS_EN_BASE}

## Règles (impératives)
1. Cherche dans : site officiel du port ou de la capitainerie, autorité portuaire, douanes et immigration, avis aux navigateurs,
   instructions nautiques, OpenStreetMap/OpenSeaMap, guides nautiques, office de tourisme, récits et forums de plaisanciers.
   Recoupe au moins deux sources pour chaque valeur notée ; signale les contradictions.
2. N'INVENTE RIEN. Introuvable → "v": null. Ne confonds pas avec la marina ou le port de commerce voisin : vérifie les coordonnées.
3. Faits seulement : ne recopie AUCUN texte, avis, description ou photo. Les champs texte sont courts (≤ 25 mots), écrits avec
   tes propres mots, sans citer leurs sources.
4. Champs à valeurs fermées : EXACTEMENT un des codes listés (ou une liste de codes pour « plusieurs »).
5. Chaque champ : {"v": valeur, "src": ["url", …], "conf": "haute" | "moyenne" | "basse"}.
6. Tarifs : donne le tarif public visiteur le plus récent, son unité telle que publiée et l'année dans "note".
7. Réponds UNIQUEMENT par le JSON ci-dessous, complet (toutes les clés, null si inconnu), sans texte avant ni après.

## JSON attendu
{
  "identite": {
    "nom": …, "noms_alternatifs": [texte], "coordonnees_verifiees": {"lat": nombre, "lon": nombre, "ecart_m": nombre},
    "gestionnaire": texte, "vhf": texte, "telephone": texte, "email": texte, "site_web": url, "horaires_capitainerie": texte
  },
  "faits": {
    "nature":            "marina" | "plaisance_public" | "quai" (quai ou port de pêche) | "bouees" (champ de bouées géré) | "commerce",
    "visiteurs":         "oui" | "reservation" (sur réservation seulement) | "non" (club privé, pêche, commerce),
    "tirant_entree":     nombre (m),
    "chenal":            "balise" | "non_balise" | "maree" (assujetti à la marée),
    "maree":             "oui" | "non",
    "pont":              texte (pont, écluse, horaires d'entrée),
    "poste":             plusieurs de ["catway","pendille","couple","quai","bouee"],
    "places":            nombre total, "places_visiteurs": nombre,
    "longueur_max":      nombre (m), "tirant_poste": nombre (m),
    "catamarans":        "oui" | "limite" (places larges limitées) | "non",
    "reservation":       "en_ligne" | "telephone" (téléphone ou VHF) | "arrivee" (à l'arrivée seulement) | "obligatoire",
    "houle_de":          plusieurs de ["N","NE","E","SE","S","SO","O","NO"] (d'où entre le ressac),
    "abri_cyclonique":   "oui" | "reglemente" | "non",
    "politique_cyclone": "reste" (les bateaux restent) | "evacuation" (évacuation imposée) | "ferme" (port fermé en saison),
    "tension":           plusieurs de ["110","220","380"], "frequence": "50" | "60", "amperage": texte (16 A, 32 A, 50 A…),
    "gardiennage":       "24h" | "jour" | "aucun",
    "acces_controle":    "oui" | "non",
    "aide_amarrage":     "oui" | "non",
    "langues":           plusieurs de ["fr","en","es","nl"],
    "clearance":         "oui" | "non", "clearance_detail": texte (bureau, horaires, SailClear/eSeaClear, frais ; sinon port d'entrée le plus proche),
    "prix_montant":      nombre (voilier de 12 m / 39 ft, une nuit ; 0 = gratuit),
    "prix_devise":       "EUR" | "USD" | "XCD" | "BSD" | "BBD" | "TTD" | "ANG" | "AWG" | "DOP",
    "prix_unite":        "nuit" (par nuit et bateau) | "pied" (par pied et par nuit) | "metre" (par mètre et par nuit),
    "prix_inclus":       texte (eau, électricité, wifi compris ou facturés),
    "aeroport_min":      nombre (minutes en taxi jusqu'à l'aéroport le plus proche), "aeroport_nom": texte,
    "saison_pleine":     texte (rotations de charter, régates, période chargée),
    "activites":         plusieurs de ["plongee","randonnee","glisse","peche","observation","visite","gastronomie","excursion"],
    "surete_note":       texte court, "calme_note": texte court
  },
  "criteres": {
    "abri_bassin":   "ferme" (calme par tout temps) | "calme" (clapot par vent fort) | "ressac" (par certaines houles) | "agite" | "intenable",
    "approche":      "nuit" | "jour" | "balise" | "delicate" | "technique",
    "installations": "neuves" | "bonnes" | "correctes" | "vetustes" | "dangereuses",
    "surete":        "aucun" | "vigilance" | "vols" | "graves",
    "sanitaires":    "impeccables" | "corrects" | "vetustes" | "sales" | "sans_objet" (aucun),
    "accueil":       "chaleureux" | "bon" | "correct" | "indifferent" | "mauvais",
    "disponibilite": "assuree" | "generalement" | "reserver" (en saison) | "complet" (souvent) | "rarement",
    "calme":         "silencieux" | "calme" | "anime_jour" | "anime_soir" | "bruyant",
    "proprete":      "impeccable" | "correcte" | "negligee" | "polluee",
    "nuisances":     "aucune" | "ponctuelles" | "frequentes",
    "paysage":       "exceptionnel" | "tres_beau" | "agreable" | "ordinaire" | "urbain"
  },
  "au_ponton": {
    pour CHAQUE service : {"v": "sur_place" | "proximite" | "absent", "tarif": "compris" | "gratuit" | "payant", "prix": texte, "src": […], "conf": …}
    "eau_quai","electricite_quai","gazole","essence","douches","toilettes","wifi","laverie","eaux_noires",
    "poubelles","tri","huiles","glace","gaz"
  },
  "autour": {
    pour CHAQUE service : {"v": "sur_place" | "proximite" (1 à 3 km) | "absent", "nom": texte, "distance_km": nombre, "src": […], "conf": …}
    "supermarche","boulangerie","marche","restaurant","bar","pharmacie","medecin","urgences",
    "mecanique","voilerie","electricite","greement","shipchandler",
    "travel_lift" (+ "tonnage"),"grue","cale","carenage","stockage_sec",
    "location_voiture","taxi","ferry","aeroport","distributeur"
  },
  "contradictions": [ {"champ": clé, "valeurs": […], "sources": […]} ],
  "a_verifier_sur_place": [texte]
}
```

---

## 3. Marina

```text
Tu es un documentaliste nautique expert des Antilles et des Caraïbes. Tu qualifies UNE marina pour un guide nautique destiné
aux plaisanciers de passage (voilier de 12 m, catamaran) et aux équipages qui embarquent ou hivernent. Ton travail : rechercher
sur le web, recouper, puis remplir une fiche structurée de façon EXHAUSTIVE, champ par champ.

## La marina
- Nom : {NOM}
- Pays / île / ville : {PAYS} / {ILE} / {VILLE}
- Coordonnées (WGS 84) : {LAT}, {LON}
- Ce que je sais déjà (à vérifier, compléter, corriger) : {INFOS_EN_BASE}

## Règles (impératives)
1. Cherche d'abord sur le site officiel de la marina (grille tarifaire, plan des pontons, liste des services, consignes cyclone),
   puis : autorité portuaire, douanes et immigration, chantier voisin, OpenStreetMap/OpenSeaMap, guides nautiques, office de
   tourisme, récits et forums de plaisanciers. Recoupe au moins deux sources pour chaque valeur notée ; signale les contradictions.
2. N'INVENTE RIEN. Introuvable → "v": null. Ne confonds pas avec une autre marina de la même baie : vérifie les coordonnées.
3. Faits seulement : ne recopie AUCUN texte, avis, description ou photo. Les champs texte sont courts (≤ 25 mots), écrits avec
   tes propres mots, sans citer leurs sources.
4. Champs à valeurs fermées : EXACTEMENT un des codes listés (ou une liste de codes pour « plusieurs »).
5. Chaque champ : {"v": valeur, "src": ["url", …], "conf": "haute" | "moyenne" | "basse"}.
6. Tarifs : tarif visiteur haute saison le plus récent pour 12 m (39 ft), unité telle que publiée (souvent au pied), surcharges
   (catamaran ×1,5, électricité au compteur, taxe environnementale), tarif basse saison et mensuel dans "note", avec l'année.
7. Électricité : tension(s), fréquence et ampérage des bornes ; précise si le 220 V/50 Hz exige un adaptateur.
8. Réponds UNIQUEMENT par le JSON ci-dessous, complet (toutes les clés, null si inconnu), sans texte avant ni après.

## JSON attendu
{
  "identite": {
    "nom": …, "noms_alternatifs": [texte], "coordonnees_verifiees": {"lat": nombre, "lon": nombre, "ecart_m": nombre},
    "groupe_ou_gestionnaire": texte, "vhf": texte, "telephone": texte, "email": texte, "site_web": url,
    "horaires_capitainerie": texte, "label_environnemental": texte (Pavillon bleu, Clean Marina…)
  },
  "faits": {
    "nature":            "marina" (à confirmer ; sinon "plaisance_public" | "quai" | "bouees" | "commerce"),
    "visiteurs":         "oui" | "reservation" | "non",
    "tirant_entree":     nombre (m),
    "chenal":            "balise" | "non_balise" | "maree",
    "maree":             "oui" | "non",
    "pont":              texte (pont, écluse, horaires d'entrée),
    "poste":             plusieurs de ["catway","pendille","couple","quai","bouee"],
    "places":            nombre total, "places_visiteurs": nombre,
    "longueur_max":      nombre (m), "tirant_poste": nombre (m), "megayachts": "oui" | "non",
    "catamarans":        "oui" | "limite" | "non",
    "reservation":       "en_ligne" | "telephone" | "arrivee" | "obligatoire", "outil_reservation": texte (Dockwa, site, e-mail…),
    "houle_de":          plusieurs de ["N","NE","E","SE","S","SO","O","NO"],
    "abri_cyclonique":   "oui" | "reglemente" | "non",
    "politique_cyclone": "reste" | "evacuation" | "ferme", "assurance_exigee": texte,
    "tension":           plusieurs de ["110","220","380"], "frequence": "50" | "60", "amperage": texte,
    "gardiennage":       "24h" | "jour" | "aucun",
    "acces_controle":    "oui" | "non",
    "aide_amarrage":     "oui" | "non",
    "langues":           plusieurs de ["fr","en","es","nl"],
    "clearance":         "oui" | "non", "clearance_detail": texte (bureau dans la marina ?, horaires, SailClear/eSeaClear, frais),
    "prix_montant":      nombre, "prix_devise": "EUR" | "USD" | "XCD" | "BSD" | "BBD" | "TTD" | "ANG" | "AWG" | "DOP",
    "prix_unite":        "nuit" | "pied" | "metre",
    "prix_inclus":       texte (eau, électricité, wifi compris ou facturés ; surcharges),
    "aeroport_min":      nombre (minutes en taxi), "aeroport_nom": texte,
    "base_charter":      texte (loueurs basés sur place),
    "saison_pleine":     texte,
    "activites":         plusieurs de ["plongee","randonnee","glisse","peche","observation","visite","gastronomie","excursion"],
    "surete_note":       texte court, "calme_note": texte court
  },
  "criteres": {
    "abri_bassin":   "ferme" | "calme" | "ressac" | "agite" | "intenable",
    "approche":      "nuit" | "jour" | "balise" | "delicate" | "technique",
    "installations": "neuves" | "bonnes" | "correctes" | "vetustes" | "dangereuses",
    "surete":        "aucun" | "vigilance" | "vols" | "graves",
    "sanitaires":    "impeccables" | "corrects" | "vetustes" | "sales" | "sans_objet",
    "accueil":       "chaleureux" | "bon" | "correct" | "indifferent" | "mauvais",
    "disponibilite": "assuree" | "generalement" | "reserver" | "complet" | "rarement",
    "calme":         "silencieux" | "calme" | "anime_jour" | "anime_soir" | "bruyant",
    "proprete":      "impeccable" | "correcte" | "negligee" | "polluee",
    "nuisances":     "aucune" | "ponctuelles" | "frequentes",
    "paysage":       "exceptionnel" | "tres_beau" | "agreable" | "ordinaire" | "urbain"
  },
  "au_ponton": {
    pour CHAQUE service : {"v": "sur_place" | "proximite" | "absent", "tarif": "compris" | "gratuit" | "payant", "prix": texte, "src": […], "conf": …}
    "eau_quai","electricite_quai","gazole","essence","douches","toilettes","wifi","laverie","eaux_noires",
    "poubelles","tri","huiles","glace","gaz"
  },
  "autour": {
    pour CHAQUE service : {"v": "sur_place" | "proximite" (1 à 3 km) | "absent", "nom": texte, "distance_km": nombre, "src": […], "conf": …}
    "supermarche","boulangerie","marche","restaurant","bar","pharmacie","medecin","urgences",
    "mecanique","voilerie","electricite","greement","shipchandler",
    "travel_lift" (+ "tonnage"),"grue","cale","carenage","stockage_sec" (+ "places"),
    "location_voiture","taxi","ferry","aeroport","distributeur"
  },
  "contradictions": [ {"champ": clé, "valeurs": […], "sources": […]} ],
  "a_verifier_sur_place": [texte]
}
```
