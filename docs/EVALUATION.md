# Évaluer et classer mouillages et ports (D028, proposé)

But : classer les escales et répondre à « famille, 1,80 m de tirant d'eau, snorkeling, calme, petit budget → où aller ? ».
Point de départ : le brief du fondateur (matrice de critères, préférences de croisière) et les 14 critères déjà en place
(`site/attributs_mouillage.py`, D016/D024/D025). Les exemples d'avis fournis viennent d'une communauté concurrente : ils servent
à fixer le vocabulaire des critères, jamais comme donnée (CLAUDE.md §6).

## 1. Principes
1. **Un Portolea score global et un score par critère** (décision du fondateur, 24/11, qui remplace la règle D016 « pas de note
   globale ») : la fiche affiche une note sur 10 avec son libellé, puis le détail par critère en barres, comme La Fourchette ou
   TripAdvisor. Les défauts rédhibitoires restent visibles au-dessus du score (badges Interdit, Jour seulement, Débarquement
   difficile…) et un mouillage interdit affiche « Interdit » à la place de la note. Les scores par usage (§4) servent le générateur
   d'itinéraire, pas l'affichage principal.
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
Revue et détaillée le 25/11 dans `docs/REFERENTIEL-PORT.md` (D052, à valider) ; le tableau ci-dessous est l'esquisse d'origine.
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
| Général (défaut des listes) | interdit | abri 15, tenue 12, accès 8 (sécurité 35) ; calme 20 ; terre 20, services 5 ; fonds 10, paysage 5 ; prix 5 |
| Escale technique et avitaillement | interdit | services 40, terre 25, abri 20, accès 15 |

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
| Bateau | tirant d'eau (m), longueur (m) | filtres durs sur tirant_max, profondeur, longueur_max ; `maree` (mouillage assujetti à la marée, à la place de « catamaran », 24/11) avertit, sans exclure |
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

## 8. Mise en œuvre (étapes 1 à 3 faites le 24/11 : champs, `site/evaluation.py`, bloc sur la fiche ; usages Sport et Avitaillement attendent les listes de services et d'activités)
1. Schéma : sept champs mouillage (`statut`, `tenue`, `arrivee_nuit`, `nuisances`, `eau`, `fonds_marins`, `paysage`) dans `CHAMPS`,
   extraction par mots-clés des guides (`statut` remplace `reglemente` ; « interdit » détecté), CSV et formulaire 8004 ; tests.
2. `site/evaluation.py` : barème, filtres et poids en tables ; scores par usage, indice de confiance, raisons ; tests sur trois cas
   types (anse interdite, anse de midi aux casiers, baie abritée au ponton).
3. Fiche : ligne « Adapté à / Déconseillé pour » et badges ; pages de zone : tri par usage ; tests de site.
4. Fondateur : relecture des nouveaux champs sur les 133 mouillages de Martinique en priorité (localhost:8004).
5. Ports : champs manquants (§3) dans `services-ports.csv`, puis usages de port.
6. Phase communauté : curseurs dans le formulaire d'avis ; phase 2 : préférences d'équipage liées à « Itinéraire ».

## 9. Score initial : collecte unique au lancement (décision du fondateur)
Le site n'a pas encore de membres : le fondateur veut un score dès l'ouverture, tiré de toutes les données disponibles, avis des
autres communautés compris, et n'afficher que des notes par critère, jamais les avis. **La collecte a lieu une seule fois, avant le
lancement** ; ensuite aucun rafraîchissement : les notes évoluent par les avis des membres (§10) et les signaux calculés.
Risque signalé et accepté par le fondateur le 24/11 (CLAUDE.md §6 amendé) : CGU des sites concernés (Navily, Noforeignland,
Navionics, Active Captain, Google Maps, forums), droit d'auteur sur les textes, droit sui generis des bases de données ; ce qui
peut rattacher une collecte à Portolea : un compte utilisé pour lire les avis, l'adresse IP, le rythme des requêtes, et après coup
la ressemblance statistique des notes (les éditeurs de bases y glissent parfois des entrées pièges). Règles de collecte :
- On stocke, par avis, seulement les **valeurs de critères extraites** (clé → niveau), l'identifiant de source, la date de visite
  et la note d'origine ; jamais le texte, le pseudo ni la photo. Les textes ne transitent qu'en mémoire pendant l'extraction.
- Extraction par mots déclencheurs d'abord (rouleur, dérapé, herbier, casiers, interdit, sono, bondé, boulangerie, visibilité…),
  petit modèle en lot pour les cas ambigus, sortie JSON contrainte au barème ; aucune phrase recopiée sur le site.
- Débit faible, robots.txt respecté, une seule passe ; valeurs extraites dans `data/raw/avis/` (hors Git), pages sources non conservées.
- Provenance interne par critère : `source = avis_tiers:<site>`, nombre d'avis, date ; la fiche publique dit seulement
  « Portolea score, d'après n sources ».
Familles de sources de la collecte unique, du moins exposé au plus exposé (le fondateur demande de chercher partout, pas
seulement chez Navily : la diversité réduit l'argument « partie substantielle d'une base », pas les CGU propres à chaque site) :

| Famille | Exemples | Accès | Valeur pour les Antilles | Risque |
|---|---|---|---|---|
| Données ouvertes à texte | OpenSeaMap (notes de port, ODbL), Wikivoyage (CC BY-SA), notes OSM | libre, API | faible : peu de mouillages décrits | aucun |
| Blogs de navigateurs | WordPress, Blogger, SailBlogs, Over-Blog, Canalblog, sites perso de tours du monde | pages publiques ; découverte par Common Crawl (corpus ouvert, index par URL) ou moteur de recherche | forte : récits datés, fond, tenue, houle, ambiance, en FR et EN | faible : textes protégés, faits libres ; pas de base de données |
| Vidéos | YouTube (descriptions, commentaires) via l'API déjà configurée | API, quota | moyenne : « rouleur », « bouées », « resto » dans les commentaires | faible (CGU de l'API : ne pas republier) |
| Forums | Hisse et Oh (FR), Cruisers Forum, Sailing Anarchy, forums Voile & Moteur, Reddit r/sailing | pages publiques, CGU variables | moyenne : discussions par mouillage, souvent anciennes | moyen : CGU, base de données du forum |
| Communautés d'avis | Navily, Noforeignland, Navionics, Active Captain, Noonsite (commentaires), Google Maps (marinas) | compte souvent requis | forte : avis structurés, récents, nombreux | élevé : CGU, droit des bases de données |
| Guides pilotes commerciaux | Doyle, Imray, Guides du plaisancier | papier/PDF | forte | exclu : droit d'auteur pur, pas d'avis |

Chaque fait extrait garde sa famille et son URL ; le poids d'un avis tiers (§11) est le même quelle que soit la famille, mais
le plafond de 3 par critère se remplit d'abord avec les familles les moins exposées. Couverture attendue : beaucoup de mentions
pour une vingtaine de mouillages connus (Anses-d'Arlet, Saint-Pierre, Tobago Cays, Bequia…), rien pour la majorité des 133 :
les signaux calculés et le fondateur restent la base du score.
Chaîne de collecte, en code : liste des 864 noms et alias → découverte des pages (Common Crawl, recherche) → fenêtre de phrases
autour de chaque nom → mots déclencheurs → valeurs de critères, date de la page, URL ; petit modèle en lot pour les phrases ambiguës ;
dédoublonnage par URL et par empreinte de phrase.

Sources complémentaires, sans risque : faits des guides et du fondateur (ses 20 ans valent une première vague d'avis par les
six curseurs du §7, poids fort) ; signaux calculés sur données ouvertes, en code : houle → ouverture de la baie (trait de côte OSM,
fetch par secteur) et moyennes NOAA WaveWatch III (`etl/meteo.py`) ; abri du vent → relief (Copernicus DEM GLO-30) ; ambiance →
distance aux routes, bars, ferries, aéroports (OSM) ; affluence → bouées, bases de charter, hôtels à 2 km (OSM, Wikidata) ;
fonds marins → Allen Coral Atlas (CC BY 4.0), `natural=reef`, aires protégées (D027) ; eau → turbidité Copernicus Marine ;
nuisances → stations d'épuration, ports de commerce (OSM) ; tenue → nature du fond. Wikivoyage (CC BY-SA) et blogs : faits seulement.

## 10. Pondération par les avis Portolea (après le lancement)
Le score initial (§9, §11) est figé au lancement. Score affiché = moyenne bayésienne : `(n0 × score_initial + Σ notes des avis) / (n0 + n)`,
avec n0 selon la source de la valeur (fondateur 10, guides/web/IA 5, calculée 3, vide 0 ; D072, `docs/AVIS.md` §10 : sécurité asymétrique, conditions, écarts à arbitrer), avis plus vieux que 24 mois à demi-poids, avis d'un « contributeur de confiance » à poids 1,5, note
d'un curseur rattachée à son critère (un avis « très rouleur » ne baisse que Houle, donc Nuit sûre et Famille, pas Snorkeling).
Les filtres éliminatoires ne se négocient pas par les avis : un mouillage interdit reste hors classement quelle que soit sa note.

## 11. Affichage du Portolea score sur la fiche
- **Bloc score** (colonne « En bref ») : note sur 10 à une décimale, libellé (Excellent ≥ 9, Très bon 8–8,9, Bon 7–7,9, Correct 5–6,9,
  Mitigé < 5 : jamais « déconseillé » en général, un lieu plein et animé comme Le Marin reste la bonne escale technique), « d'après n sources »,
  indice de confiance (élevée ≥ 6 critères connus, moyenne ≥ 4, estimée sinon) ; « Interdit » remplace la note quand `statut = interdit`.
- **Détail par critère** en barres 0–10, neuf critères (`site/evaluation.py`, table `CRITERES`) : Abri (houle + secteurs de la rose + sécurité),
  Tenue (champ, sinon déduite du fond selon le barème du fondateur : sable 10, vase 7 (compacte 9, molle 5 : les guides ne précisent pas),
  gravier 4, galets 3, herbier 2, corail ou roche 1, dalle 0 ; fonds mêlés : moyenne ; lecture : 8–10 favorable, 6–7 correct, 4–5 incertain,
  2–3 déconseillé, 0–1 dangereux ; la tenue du fond reste distincte de la sécurité globale, qui ajoute Abri et Accès dans l'usage Nuit sûre), Calme (ambiance +
  nuisances + affluence), Accès (approche + arrivée de nuit + statut), Débarquement et terre (annexe + plage + nombre de commerces et lieux
  connus), Services nautiques (nombre de services connus : 0, 1–2, 3 et plus), Fonds marins (snorkeling + clarté), Paysage, Prix.
  Un critère sans donnée : barre vide et « — » ; moins de deux critères connus : pas de note.
- **Notes du fondateur** : dans l'admin (colonne « En bref » → Modifier, ou localhost:8004), une note de 0 à 5 par critère
  (`note_<critère>` dans `attributs-mouillages.csv`) remplace le calcul de ce critère (le fondateur prime, comme pour tout attribut) ;
  la moyenne bayésienne des avis (§10) s'appliquera ensuite par-dessus.
- **Répartition des avis** (cinq bandes Excellent → Mauvais avec effectifs) : seulement quand il existe des avis Portolea ; les avis
  tiers n'y figurent pas, pour ne pas donner un chiffre dont on ne peut montrer l'origine.
- Note globale = moyenne des huit critères pondérée par l'usage Général (§4) ; note d'un critère = combinaison des sources
  (fondateur 3, avis Portolea 1 chacun, avis tiers 0,5 chacun plafonnés à 3 au total, signaux calculés 1, guides 1), puis
  pondération bayésienne du §10 quand les avis Portolea arrivent.
- Le générateur d'itinéraire (phase 2, « Itinéraire ») consomme les scores par usage et les filtres durs du §6, plus distances,
  angle du vent par bord et heures de jour : hors de ce document.
