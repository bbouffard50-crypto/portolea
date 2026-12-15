# Référentiel d'un port ou d'une marina (D052, validé par le fondateur le 25/11/2026 ; lot 1 codé : `site/referentiel.py` grilles `*_PORT`, `site/evaluation.py` `evaluer(a, genre="port")`, seed `valeurs_permises`)

Pendant de `docs/REFERENTIEL-MOUILLAGE.md` pour les 365 fiches de port (151 décrites par les guides, 214 venues d'OpenStreetMap, D047).
Mêmes principes (D029) : des **faits** qu'on saisit, des **critères notés** à valeurs fermées (chaque valeur vaut 0 à 10, étoiles de mer = note ÷ 2),
cinq critères **calculés** depuis les faits (avitaillement compris, repris du mouillage), saisie unique, tout en code, provenance en base seulement.
Point de départ : la grille esquissée dans `docs/EVALUATION.md` §3 (accès, place, abri, services, formalités, sécurité, terre, ambiance, coût),
revue ici critère par critère. Ce qui change par rapport aux mouillages : pas de tenue ni de fonds marins ; un port se juge sur
**son abri et ses places, ses services au ponton, son accueil, sa desserte et son prix**. Les clés communes aux deux grilles gardent
le même nom et les mêmes valeurs (approche, sûreté, calme, nuisances, paysage, avitaillement, prix) : un seul vocabulaire pour les avis.

## 1. Faits (saisis ; OSM, guides, site officiel et tables de l'itinéraire les pré-remplissent)
Légende source : G guides, W web ouvert (OSM : `power_supply`, `capacity`, `fee`, `water`, `sanitary_dump_station`, `internet_access`, `vhf` ;
site officiel : `services-officiels.csv`), I tables de l'itinéraire (`clearance.csv`, `avitaillement.csv`), F fondateur, A avis, C calcul.

| Bloc | Champ (clé) | Valeurs | Source |
|---|---|---|---|
| Nature | Type d'installation (`nature`) | marina, mouillage à l'ancre, sur bouée, sur bouée ou à l'ancre, port de plaisance public, quai/ponton, port de pêche, port de commerce (D115, commun aux mouillages) | W G F |
| | Accueil des visiteurs (`visiteurs`) | oui, sur réservation seulement, non (club privé, pêche, commerce) | G W F |
| Accès | Tirant d'eau à l'entrée (`tirant_entree`) | m | G W F |
| | Chenal (`chenal`) | balisé, non balisé, assujetti à la marée | G F |
| | Canal VHF (`vhf`) | texte (déjà lu par `contacts.py`) | G W |
| | Marée ou courant (`maree`) | oui, non (clé commune) | G F |
| | Pont, écluse, horaires d'entrée (`pont`) | texte | G F |
| Places | Type de poste (`poste`, plusieurs) | catway ou ponton flottant, pendilles (cul au quai), à couple, le long d'un quai, bouée du port | G W F |
| | Places au total (`places`), places visiteurs (`places_visiteurs`) | nombres (le guide donne le total) | G W F A |
| | Longueur maximale (`longueur_max`) | m (clé commune) | G W F |
| | Tirant d'eau aux postes (`tirant_poste`) | m | G F A |
| | Catamarans (`catamarans`) | acceptés, places larges limitées, refusés | G F |
| | Réservation (`reservation`) | en ligne, téléphone ou VHF, à l'arrivée seulement, obligatoire | G W F |
| Exposition | Houle venant de (`houle_de`) | secteurs N…NO (clé commune : d'où entre le ressac) | G F A |
| | Abri cyclonique (`abri_cyclonique`) | trou à cyclone, réglementé en cas d'alerte, à quitter (clé commune) | G F |
| | Consigne cyclonique (`politique_cyclone`) | les bateaux restent, évacuation imposée, port fermé en saison | G F |
| Électricité | Tension (`tension`, plusieurs) | 110 V, 220 V, 380 V | G W F A |
| | Fréquence (`frequence`) | 50 Hz, 60 Hz | G F A |
| | Ampérage (`amperage`) | texte (16 A, 32 A, 50 A…) | G F |
| Sûreté | Gardiennage (`gardiennage`) | 24 h, de jour, aucun | G F A |
| | Accès contrôlé aux pontons (`acces_controle`) | oui, non | G W F |
| Accueil | Aide à l'amarrage (`aide_amarrage`) | oui, non | G F A |
| | Langues parlées (`langues`, plusieurs) | français, anglais, espagnol, néerlandais | G F A |
| Douane | Clearance sur place (`clearance`, `clearance_detail`) | oui, non ; bureau le plus proche (clés communes, `clearance.csv` les remplit) | I G F |
| Prix | Montant (`prix_montant`), devise (`prix_devise`), **unité (`prix_unite`)** | nombre ; devise ; par nuit et bateau, par pied, par mètre | G W F A |
| | Ce qu'il comprend (`prix_inclus`) | texte : eau, électricité, wifi compris ou facturés | G F A |
| Terre | Aéroport (`aeroport_min`) | minutes en taxi | W F |
| | Période chargée (`saison_pleine`) | texte (rotations de charter le samedi, régates) | G F |
| Activités | `activites` | catalogue commun | G W F |
| Notes | `surete_note`, `calme_note` | texte court (clés communes) | F |

`prix_unite` est nouveau et nécessaire : les marinas américaines et anglophones facturent au pied et par nuit (1,5 à 3 $/ft) ;
le calcul ramène tout à **une nuit pour un voilier de 12 m (39 ft)**.

### Au ponton et autour : services, par catégorie
Même mécanisme que « Autour » d'un mouillage (`svc_<clé>` : sur place, à proximité 1 à 3 km, absent), **avec un tarif** pour la catégorie
« Au ponton » (`svc_<clé>_tarif` : compris, gratuit, payant). Les cinq services actuels (`services-ports.csv`) y entrent tels quels.

| Catégorie | Services | Nouveau |
|---|---|---|
| **Au ponton** (tarif) | eau au quai (`eau_quai`), électricité au quai (`electricite_quai`), gazole, essence, douches, toilettes, wifi, laverie, pompage des eaux noires (`eaux_noires`), poubelles, glace, recharge de gaz | électricité, toilettes, wifi |
| Avitaillement, Restauration, Santé, Réparation, Accastillage, Transport et argent | catégories et clés du référentiel mouillage, inchangées | — |
| Sortie de l'eau | travel-lift, grue, cale, aire de carénage, **stockage à sec** (`stockage_sec`) | stockage à sec |

## 2. Critères notés

### On les saisit (fondateur, guides, avis des membres)
| Groupe | Critère (clé) | Valeurs, de 10 à 0 |
|---|---|---|
| Abri et accès | Abri du bassin (`abri_bassin`) **nouveau** | Bassin fermé, calme par tout temps 10 · Calme, clapot par vent fort 8 · Ressac par certaines houles 5 · Souvent agité 3 · Intenable par houle de… 1 |
| | Approche (`approche`) commun | Facile même de nuit 10 · Facile de jour 8 · Dangers balisés 6 · Délicate, de jour seulement 3 · Technique 1 |
| | État des installations (`installations`) **nouveau** | Neuves ou excellentes 10 · Bon état 8 · Correctes 6 · Vétustes 3 · Dangereuses 0 |
| | Sûreté (`surete`) commun | Aucun incident connu 10 · Vigilance habituelle 7 · Vols signalés 3 · Incidents graves 0 |
| Services | Sanitaires (`sanitaires`) **nouveau** | Impeccables 10 · Corrects 7 · Vétustes 4 · Sales 1 · Aucun : sans objet (les services au ponton le comptent déjà) |
| Accueil et confort | Accueil (`accueil`) **nouveau** | Chaleureux, aide à l'amarrage 10 · Bon 8 · Correct 6 · Indifférent 3 · Mauvais 1 |
| | Disponibilité des places (`disponibilite`) **nouveau** | Place presque assurée 10 · Généralement de la place 8 · Réserver en saison 6 · Souvent complet 3 · Rarement de place 1 |
| | Calme (`calme`) commun | Silencieux 10 · Calme 8 · Animé en journée 6 · Animé le soir 4 · Bruyant la nuit 1 |
| | Propreté du bassin et des quais (`proprete`) **nouveau** | Impeccable 10 · Correcte 7 · Négligée 4 · Polluée (hydrocarbures, déchets) 1 |
| | Nuisances (`nuisances`) commun | Aucune 10 · Ponctuelles 6 · Fréquentes (odeurs, sargasses, moustiques) 2 |
| À terre et cadre | Paysage (`paysage`) commun | Exceptionnel 10 · Très beau 8 · Agréable 6 · Ordinaire 4 · Urbain ou industriel 2 |

Le type de poste est un fait ; son **état** est le critère (un ponton flottant neuf et une pendille vétuste ne se notent pas pareil).
Accueil, sanitaires et propreté viennent surtout du fondateur et des avis : les guides en parlent peu, OSM jamais.

### Ils se calculent (on saisit le fait d'origine ; le fondateur peut forcer)
| Groupe | Critère (clé) | Règle (la première qui s'applique) | Valeur, note |
|---|---|---|---|
| Services | Services au ponton (`services_ponton`) | eau + électricité + gazole + douches + wifi | Complets 10 |
| | | eau + électricité + (douches ou gazole) | Essentiels 8 |
| | | eau ou électricité | Partiels 5 |
| | | aucun des deux, mais un autre service au ponton | Minimaux 3 |
| | | tous renseignés absents | Aucun 1 |
| | Technique (`technique`) | levage (travel-lift ou grue) + mécanique + shipchandler, sur place ou à proximité | Complet 10 |
| | | levage, ou mécanique + shipchandler | Partiel 7 |
| | | un seul métier | Dépannage 4 |
| | | tout renseigné absent | Aucun 2 |
| À terre et cadre | Avitaillement (`avitaillement`) | règle du référentiel mouillage (bourg 10, base 8, restaurant 5, dépannage 3, sans objet) | commun |
| | Desserte (`desserte`) **nouveau** | aéroport ≤ 45 min + (taxi ou location de voitures) | Base de départ 10 |
| | | taxi ou bus + location de voitures | Bonne 8 |
| | | taxi, bus ou ferry seulement | Limitée 5 |
| | | tout renseigné absent | Isolé 2 |
| Prix | Prix (`prix`) | nuit pour 12 m en euros : 0 | Gratuit (quai public) 10 |
| | | ≤ 30 € | Modique 8 |
| | | 30 à 60 € | Moyen 6 |
| | | 60 à 100 € | Cher 3 |
| | | > 100 € | Très cher 1 |

Un port sans aucun service n'est pas « sans objet » comme une anse sauvage : c'est un port pauvre, et la note le dit (Aucun 1 ou 2).
Seuils de prix à valider par le fondateur ; au pied : montant × 39,4, au mètre : × 12, puis taux fixes de `referentiel.TAUX_EUR`.

## 3. Groupes, score et garde-fous
| Groupe | Poids | Critères et poids |
|---|---|---|
| Abri et accès | 30 | abri_bassin 35, approche 25, installations 25, surete 15 |
| Services | 25 | services_ponton 45, sanitaires 25, technique 30 |
| Accueil et confort | 20 | accueil 30, disponibilite 25, calme 20, proprete 15, nuisances 10 |
| À terre et cadre | 15 | avitaillement 40, desserte 35, paysage 25 |
| Prix | 10 | prix 100 |

Même moteur que les mouillages (`evaluation.py` : moyenne pondérée, critères inconnus retirés, confiance ≥ 75 % élevée, ≥ 50 % moyenne,
sinon estimée ; pas de note sous 25 % des poids ou sous deux critères d'Abri et accès). Libellés communs (Excellent ≥ 9 … Mitigé < 5).
- **Pas de visiteurs** (`visiteurs = non`) → pas de note, badge « Pas de place visiteurs » (l'équivalent de « Mouillage interdit »).
- **Plafonds** : abri_bassin ≤ 1 → 5 (« intenable par houle ») ; installations = 0 → 4 ; surete = 0 → 4 ; approche ≤ 1 → 6.
- **Pastilles** avant la note, sans effet sur le score : Port d'entrée (existe), Abri cyclonique, Chantier et levage, Stockage à sec, Pas de visiteurs.

## 4. Usages (générateur d'itinéraire, recherche)
| Usage | Exclu si | Poids |
|---|---|---|
| Escale d'une nuit | surete = 0 | abri_bassin 30, approche 25, disponibilite 20, prix 15, accueil 10 |
| Escale technique | technique ≤ 2 | technique 45, services_ponton 20, abri_bassin 20, avitaillement 15 |
| Base de départ (embarquement, grand plein) | — | desserte 30, avitaillement 25, services_ponton 20, accueil 15, disponibilite 10 |
| Saison cyclonique et hivernage | abri_cyclonique = à quitter | abri_bassin 30, technique 25, surete 25, installations 20 |
| Petit budget | prix ≤ 1 | prix 55, services_ponton 25, avitaillement 20 (sans le prix connu, l'usage ne s'affiche pas) |
| Famille | surete ≤ 3 | sanitaires 25, calme 20, surete 20, avitaillement 20, proprete 15 |

« Adapté à » dès 7 et la moitié des poids connus, comme pour les mouillages.

## 5. Impacts
### Base (Supabase)
- Aucune table nouvelle : `valeurs_permises` (004) reçoit les critères, faits et services nouveaux via `db/generer_valeurs.py`, à rejouer ;
  `avis.criteres` et `suggestions.contenu` acceptent les clés port par le même contrôle (`verifier_valeurs`).
- Le bloc `port` ad hoc des suggestions (`port_vhf`, `port_telephone`, `port_places`, `port_tirant_m`) devient des faits du référentiel
  (`vhf`, `places_visiteurs`, `tirant_poste`) ; le téléphone reste un contact.
- Le niveau 2 du volet d'avis (AVIS.md §3) s'ouvre aux ports : sept curseurs (abri du bassin, installations, accueil, sanitaires, propreté,
  calme, disponibilité) et les faits constatés (poste, tension, prix payé avec son unité).

### Données et admin
- `data/review/attributs-ports.csv` sur le modèle de `attributs-mouillages.csv` (colonnes `_auto` et fondateur, `relu`), écrit par
  `etl/attributs_ports.py` ; `services-ports.csv` **y est fondu** par script (oui → sur place, non → absent, ? → vide avec l'auto
  « à confirmer », tarifs gardés) puis supprimé ; `services_port.py` reste la source `_auto` des cinq services (guides, OSM, site officiel),
  complétée par les tags OSM des marinas et par `clearance.csv` et `avitaillement.csv`.
- `site/referentiel.py` porte les deux grilles (FAITS, CRITERES, GROUPES, AUTOUR par genre) ; `evaluation.evaluer(a, genre)` lit la grille
  du genre ; les clés communes gardent une seule définition.
- Relecture : le formulaire 8004 (`etl/attributs_mouillages.py`, widgets déjà génériques) sert les ports à son tour, et la fenêtre
  « En bref → Modifier » de l'admin ouvre ce formulaire pour un port au lieu des cinq listes de services.
- L'agent D033 (`etl/completer_ia.py`) s'étend aux ports dans un lot séparé (≈ 365 fiches, coût à chiffrer).

### Fiche
- Bloc Portolea score identique (note, libellé, confiance, groupes, critères, usages, « Donnez votre avis ») ; pictos d'un port :
  places visiteurs, longueur et tirant d'eau, électricité (110/220 V), eau, carburant, sanitaires, wifi, réservation ; pastilles du §3.
- Section « Amarrage » : faits des places et de l'accès ; « Services » : Au ponton (avec tarifs) puis Autour ; « À terre » : commerces,
  desserte, aéroport. Le bandeau actuel des cinq services disparaît au profit des pictos.
- Classement : les ports entrent dans `classement.py` avec leur propre liste et badge « Top port » (CLASSEMENT.md à amender) ; index de
  recherche : usages port (`g`), note (`q`).

## 6. Mise en œuvre proposée (après validation)
1. **Fait le 25/11** : grilles port dans `referentiel.py`, `evaluation.py` par genre, seed `valeurs_permises` ; tests sur trois ports types
   (Le Marin 7,9 « Bon », un quai de pêche sans service 5,1, un champ de bouées municipal 7,3). Le stockage à sec est un service (`svc_stockage_sec`),
   pas un fait en double ; les faits du lieu (contacts, VHF, sous-type OSM) viendront des tables existantes au lot 2.
2. **Fait le 25/11** : `site/attributs_port.py` (guides, OSM, site officiel, clearance et avitaillement, fondateur, pont vers le bandeau D013),
   `etl/attributs_ports.py` → `data/review/attributs-ports.csv` (365 ports, 200 colonnes, 363 pré-remplis : nature 352, VHF 70, clearance 62,
   places 48) ; `services-ports.csv` supprimé (le fondateur n'y avait rien saisi), `etl/services_ports.py` écrit les choix de l'admin dans le
   nouveau CSV. Fiche et admin inchangés en attendant les lots 3 et 4.
3. **Fait le 26/11** : `localhost:8004/ports` (même serveur que les mouillages, lien croisé ; `etl/attributs_ports.py` : faits par blocs, onze critères,
   cinq calculés forçables, Au ponton avec tarif, Autour, score du moment ; `/api/enregistrer-ports`) ; fenêtre « En bref » de l'admin : même
   formulaire pour un port, `/api/bref` enregistre selon le type du lieu. Vérifié à l'écran ; le bloc « Services » de la fiche lieu de l'admin reste
   en place (il écrit les mêmes colonnes) jusqu'au lot 4.
4. **Fait le 26/11** : fiche de port sur le référentiel (`page_lieu.attributs_du_port`) : bloc Portolea score (`genre = port`), pictos
   (installation, places, bateaux, eau, sanitaires, wifi, électricité, carburant, VHF, prix ; `attributs_port.pictos`) à la place du bandeau des
   cinq services, pastilles (visiteurs, cyclones, chantier, stockage à sec ; `pastilles`), faits en tête de « Le port » (`faits_fiche`), services
   « Au ponton » avec tarif et « Autour » (`bloc_autour_port`) ; volet d'avis niveau 2 sur la grille port (`criteres_port`, poste, tension,
   prix, services) ; classement « Top port » à part (`classement.calculer(…, "port")`, hub des ports) ; recherche : usages et note des ports.
5. Fondateur : relecture des 14 ports de Martinique puis des marinas phares (Rodney Bay, Port Louis, Jolly Harbour, Marigot).

## 7. Questions au fondateur (réponse du 25/11 : « Oui, lot 1 », la proposition s'applique telle quelle ; à rouvrir au besoin)
1. Poids des groupes (30 / 25 / 20 / 15 / 10) et seuils de prix pour 12 m (30, 60, 100 € la nuit) ?
2. Un port sans service ni chantier est-il noté bas (Aucun 1 et 2, proposé) ou hors moyenne comme un mouillage sauvage ?
3. Champs de bouées gérés (Boot Key Harbor, Dinner Key) : notés comme ports avec `poste = bouée`, ou requalifiés en mouillages ?
4. Classement et badge « Top port » par zone, comme les mouillages, ou seulement la note sur la fiche ?
5. Fusion de `services-ports.csv` dans `attributs-ports.csv` : d'accord pour supprimer l'ancien fichier une fois migré ?
6. Libellés des valeurs, lus tels quels par le marin (surtout Abri du bassin, Disponibilité, Accueil).
