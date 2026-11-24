# Évaluer et classer mouillages et ports (D028, proposé)

But : classer les escales et répondre à « famille, 1,80 m de tirant d'eau, snorkeling, calme, petit budget → où aller ? ».
Point de départ : le brief du fondateur (matrice de critères, préférences de croisière) et les 14 critères déjà en place
(`site/attributs_mouillage.py`, D016/D024/D025). Les exemples d'avis fournis viennent d'une communauté concurrente : ils servent
à fixer le vocabulaire des critères, jamais comme donnée (CLAUDE.md §6).

## 1. Principes
1. **Pas de note unique affichée** (D016 confirmée) : un 78/100 cache un mouillage interdit ou une tenue douteuse. On affiche des
   **scores par usage** (« Nuit sûre 4/5, Famille 2/5… »), des badges, et une raison en clair pour chaque score bas.
2. **Critères éliminatoires avant pondération** : interdit → exclu de tout classement ; sécurité « risque » → exclu de Nuit et Famille ;
   nuit = non → exclu de Nuit ; accès délicat ou approche de nuit déconseillée → exclu pour un équipage débutant ; tirant d'eau
   insuffisant → exclu pour ce bateau.
3. **Trois niveaux par critère, pas cinq** : les guides et le web ne permettent pas une échelle 1–5 fiable. Niveau bon = 100,
   moyen = 50, mauvais = 0, inconnu = ignoré (le critère sort de la moyenne et baisse un **indice de confiance** affiché). Les avis
   des membres (1–5) se ramènent sur la même échelle et pèsent de plus en plus avec leur nombre.
4. **Tout en code** : barème, poids et filtres sont une table ; aucun appel LLM pour noter. Le LLM n'intervient qu'en relecture
   d'un avis libre pour en tirer les critères (classification), si le formulaire structuré ne suffit pas.
5. **Un score est daté et sourcé** (guide, web, fondateur, avis) comme tout attribut ; provenance interne seulement.

## 2. Grille mouillage
Légende source : G guides, W web ouvert (OSM/OpenSeaMap/EMODnet), F fondateur, A avis membres, C calcul.

| Bloc | Critère (clé) | Valeurs | État | Source |
|---|---|---|---|---|
| Sécurité | Statut réglementaire (`statut`) **nouveau** | autorise / bouees_obligatoires / restreint / interdit | remplace le oui/non de `reglemente` | G W F |
| | Tenue de l'ancre (`tenue`) **nouveau** | bonne / moyenne / mediocre | `fond` donne la nature, pas la tenue | G F A |
| | Abri du vent (`abri_de`) | secteurs N…NO | existe (rose d'abri) | G F C |
| | Houle (`houle`, `houle_de`) | abrite / variable / rouleur | existe | G F A C |
| | Accès (`acces`) | facile / delicat | existe ; détail (casiers, cayes, hauts-fonds) dans le texte | G W F |
| | Arrivée de nuit (`arrivee_nuit`) **nouveau** | possible / deconseillee | `nuit` dit « on peut y dormir », pas « on peut y entrer de nuit » | G F A |
| | Sécurité des personnes et du bord (`securite`) | sur / vigilance / risque | existe | G F A |
| | Profondeur, tirant max, longueur max, catamaran | nombres, oui/non | existent | G W F |
| Confort | Nuit possible (`nuit`) | oui / non | existe | G F |
| | Ambiance (`ambiance`) | calme / anime / bruyant | existe | G F A |
| | Affluence (`affluence`, `_periode`) | faible / moyenne / forte | existe | G F A |
| | Nuisances (`nuisances`) **nouveau** | aucune / odeurs / pollution | station d'épuration, hydrocarbures, déchets | G F A |
| | Clarté de l'eau (`eau`) **nouveau** | claire / trouble | « visibilité 8 m », « eau pas très claire » | F A |
| Terre | Ponton d'annexe / débarquement (`annexe`, `ponton`) | oui / non ; point | existent | G W F |
| | Plage accessible (`plage`) | oui / non | existe | G W F |
| | Commerces et avitaillement | liste « À terre » | existe comme liste ; devient un niveau : rien / dépannage / complet | W F |
| | Services nautiques (eau, carburant, chantier) | liste « Services » | existe comme liste ; niveau : aucun / partiel / complet | G W F |
| Expérience | Activités (`activites`) | clés catalogue | existe | G W F |
| | Qualité snorkeling / fonds (`fonds_marins`) **nouveau** | pauvre / correct / remarquable | `activites` dit « on peut », pas « ça vaut le coup » | F A |
| | Paysage (`paysage`) **nouveau** | ordinaire / beau / exceptionnel | subjectif : fondateur et avis seulement | F A |
| Coût | Prix (`prix`, `prix_detail`) | gratuit / payant | existe ; payant se décline faible / élevé par `prix_detail` | G F |

Sept champs nouveaux, tous à trois valeurs au plus, dans le même CSV de relecture (`attributs-mouillages.csv`) et le même
formulaire 8004 ; les listes Services et À terre sont converties en niveau par un simple comptage (0 / 1-2 / 3+ catégories).

## 3. Grille port et marina
| Bloc | Critère | Valeurs | Source |
|---|---|---|---|
| Accès | Chenal et balisage, tirant d'eau à l'entrée, arrivée de nuit, VHF/assistance | facile / delicat ; m ; possible / deconseillee | G W F |
| Place | Places visiteurs, longueur max, catamarans, réservation | oui / non ; m ; oui / non ; en ligne / VHF / aucune | G F |
| Abri | Ressac dans le bassin, abri par secteur | calme / ressac ; secteurs | G F A |
| Services | Eau, électricité (50/60 Hz, ampérage), carburant, douches/toilettes, wifi, laverie, pompage, levage, chantier | présent / absent, gratuit / payant | G W F (`services-ports.csv`) |
| Formalités | Clearance sur place, horaires, douane à distance | oui / non ; texte | G F |
| Sécurité | Gardiennage, incidents, éclairage | sur / vigilance / risque | G F A |
| Terre | Commerces, restaurants, transports, aéroport | rien / dépannage / complet | W F |
| Ambiance | Bruit (route, bars, port de commerce), propreté du bassin | calme / anime / bruyant ; propre / sale | G F A |
| Coût | Tarif nuitée indicatif (classe du bateau 12 m), ce qu'il inclut | € ; texte | G F |

Existent déjà : services (essence, gazole, eau, douches, toilettes, tarif), contacts et horaires, documents officiels, plan et
balisage OpenSeaMap. Manquent : électricité, wifi, laverie, levage, places visiteurs, réservation, ressac, tarif nuitée.

## 4. Scores par usage
Chaque usage = filtres éliminatoires + poids par critère (somme 100). Les critères inconnus sortent de la moyenne ; sous 60 %
de critères renseignés, le score s'affiche « indicatif ».

| Usage | Exclut si | Poids principaux |
|---|---|---|
| Nuit sûre | interdit, nuit = non, securite = risque, tenue = mediocre | tenue 25, houle 25, abri du vent 15, ambiance 10, affluence 10, securite 15 |
| Pause déjeuner | interdit | fonds_marins 25, plage 20, paysage 20, acces 15, eau 10, affluence 10 |
| Famille, jeunes enfants | interdit, houle = rouleur, annexe = non, securite ≠ sur | plage 20, annexe 15, houle 15, ambiance 10, commerces 15, nuisances 10, eau 15 |
| Snorkeling et nature | interdit | fonds_marins 40, eau 25, affluence 15, paysage 20 |
| Sport et randonnée | interdit | activites 40, paysage 20, acces 10, services nautiques 10, commerces 20 |
| Avitaillement et services | — | services nautiques 35, commerces 35, annexe 15, prix 15 |
| Sauvage | interdit | affluence 30, ambiance 25, paysage 25, nuisances 20 |
| Général (défaut des listes) | interdit | sécurité 35, confort 20, terre 20, expérience 15, coût 10 (moyenne de chaque bloc) |

Ports : mêmes mécanismes avec les usages Escale technique (services, levage), Escale de nuit (abri, sécurité, accès de nuit),
Base de départ (transports, avitaillement, réservation) et Petit budget.

## 5. Affichage et classement
- Fiche : sous « En bref », une ligne « Adapté à » (usages ≥ 70) et « Déconseillé pour » (usages exclus ou < 40) avec la raison
  (« Déconseillé la nuit : tenue médiocre, casiers »). Badges existants gardés (Nuit possible, Jour seulement, Zone réglementée,
  Ponton d'annexe, Débarquement difficile) ; nouveaux : Interdit, Rouleur, Très abrité, Snorkeling, Famille, Gratuit, Peu fréquenté,
  Souvent plein, Approche technique, Arrivée de nuit déconseillée.
- Pages d'île, de pays et hubs : tri par le score Général, ou par l'usage choisi dans un sélecteur ; l'indice de confiance départage.
- Catégories, en mots plutôt qu'en chiffres : Recommandé (≥ 85), Très bon (70–84), Possible sous conditions (55–69, la condition
  est nommée : houle, horaire, bateau), Déconseillé pour cet usage (< 55), Interdit (hors classement, fiche conservée avec l'avertissement).

## 6. Préférences d'équipage (idée 2)
Un formulaire court, sans compte, mémorisé dans le navigateur, puis dans le profil membre (phase 2, avec « Itinéraire ») :

| Préférence | Valeurs | Effet |
|---|---|---|
| Niveau | debutant / confirme / expert | debutant : exclut acces = delicat, houle = rouleur, arrivee_nuit = deconseillee ; confirme : exclut rouleur la nuit |
| Équipage | famille jeunes enfants / famille / adultes / équipage marin | choisit l'usage par défaut (Famille, Général, Sauvage…) |
| Bateau | tirant d'eau (m), longueur (m), monocoque / catamaran | filtres durs sur tirant_max, profondeur, longueur_max, multicoque |
| Activités | sportive / mixte / culturelle / snorkeling / gastronomie | pondère les usages Sport, Général, Visite, Snorkeling, Avitaillement |
| Priorités | tranquillité / budget / confort de nuit | tranquillité +15 sur affluence et ambiance ; budget : exclut payant élevé ; nuit : usage Nuit sûre obligatoire |

Le score final d'un lieu pour un équipage = score de l'usage dominant, après filtres durs ; la liste indique la raison d'exclusion
(« tirant d'eau 2,10 m > 1,80 m disponible ») au lieu de masquer le lieu sans explication.

## 7. Avis des membres : structurés d'abord
Pour que le classement vive sans LLM, le formulaire d'avis (COMMUNAUTE.md) demande, en plus de la note 1–5 et du texte : conditions
(vent, force, houle), puis six curseurs facultatifs à trois positions : tenue, houle ressentie, calme, affluence, débarquement,
fonds marins. Chaque réponse alimente le critère correspondant (source A, pondérée par le nombre d'avis et leur fraîcheur, 24 mois).
Le texte libre n'est analysé qu'en repli, par mots déclencheurs (rouleur, dérapé, herbier, casiers, interdit, sono, bondé,
boulangerie, visibilité…) puis petit modèle pour les cas ambigus, en lot, sortie JSON contrainte au barème ci-dessus.

## 8. Mise en œuvre proposée (dans l'ordre)
1. Schéma : sept champs mouillage (`statut`, `tenue`, `arrivee_nuit`, `nuisances`, `eau`, `fonds_marins`, `paysage`) dans `CHAMPS`,
   extraction par mots-clés des guides (`statut` remplace `reglemente` ; « interdit » détecté), CSV et formulaire 8004 ; tests.
2. `site/evaluation.py` : barème, filtres et poids en tables ; scores par usage, indice de confiance, raisons ; tests sur trois cas
   types (anse interdite, anse de midi aux casiers, baie abritée au ponton).
3. Fiche : ligne « Adapté à / Déconseillé pour » et badges ; pages de zone : tri par usage ; tests de site.
4. Fondateur : relecture des nouveaux champs sur les 133 mouillages de Martinique en priorité (localhost:8004).
5. Ports : champs manquants (§3) dans `services-ports.csv`, puis usages de port.
6. Phase communauté : curseurs dans le formulaire d'avis ; phase 2 : préférences d'équipage liées à « Itinéraire ».

## 9. Score initial sans avis de membres
Objectif du fondateur : afficher un score dès l'ouverture, avant tout avis Nootic, sans afficher d'avis.
Les avis des communautés concurrentes (Navily, Noforeignland, Navionics, Active Captain, Google Maps, forums) sont exclus comme
source, même agrégés et jamais affichés : CGU qui interdisent la collecte, droit d'auteur sur les textes, et surtout **droit sui generis
des bases de données** (extraction et réutilisation d'une partie substantielle, même transformée en score) ; la provenance interne
devrait de plus enregistrer une source illicite (§6 de CLAUDE.md). Ce que le web permet légalement :
- **Faits des guides et du fondateur** (sources G, F) : déjà 14 critères sur 133 mouillages ; les 20 ans de navigation du fondateur
  valent une première vague d'avis, à saisir par les mêmes six curseurs que les membres (§7), poids fort.
- **Signaux calculés** (source C), en code, pour chaque critère sans donnée humaine :
  houle → orientation et ouverture de la baie sur l'océan (trait de côte OSM, fetch par secteur), houle moyenne par secteur
  (NOAA WaveWatch III, déjà interrogé par `etl/meteo.py`) ; abri du vent → relief autour du mouillage (Copernicus DEM GLO-30, libre) ;
  ambiance → distance aux routes, bars, terminaux de ferry, aéroports, zones industrielles (OSM) ; affluence → bouées cartographiées,
  bases de charter, hôtels et population à 2 km (OSM, Wikidata) ; fonds marins → récifs et herbiers (Allen Coral Atlas, CC BY 4.0 ;
  OSM `natural=reef`), aires marines protégées (D027) ; eau → turbidité et chlorophylle (Copernicus Marine, libre) ; nuisances →
  stations d'épuration, ports de commerce, émissaires (OSM) ; tenue → nature du fond (OSM `seabed_surface`, guides).
- **Textes libres** (Wikivoyage CC BY-SA, blogs de navigateurs) : faits seulement, jamais l'avis ni le texte ; robots.txt et CGU lus
  avant ; en cas de doute, source écartée.
Un score issu de C seul s'affiche « estimé », avec son indice de confiance ; la fiche dit « d'après la configuration de la baie et
les cartes », jamais « d'après des avis ».

## 10. Pondération par les avis Nootic (second temps)
Score affiché = moyenne bayésienne : `(n0 × score_initial + Σ notes des avis) / (n0 + n)`, avec n0 = 5 (poids de la base initiale :
cinq avis la contrebalancent), avis plus vieux que 24 mois à demi-poids, avis d'un « contributeur de confiance » à poids 1,5, note
d'un curseur rattachée à son critère (un avis « très rouleur » ne baisse que Houle, donc Nuit sûre et Famille, pas Snorkeling).
Les filtres éliminatoires ne se négocient pas par les avis : un mouillage interdit reste hors classement quelle que soit sa note.
