# Référentiel d'un mouillage (D029, codé le 24/11 : `site/referentiel.py`, `site/evaluation.py`)

Notes de chaque valeur, règles des critères calculés et calcul du Portolea score : `docs/ALGORITHME-SCORE.md`.

But : une seule façon de décrire un mouillage, prête pour la base de données, **sans jamais saisir deux fois la même information**.
Deux familles :
- **Faits** : ce qui se constate (fond, profondeur, secteurs, montant, services autour). Pas d'étoiles.
- **Critères notés** : une **valeur** dans une liste fermée ; chaque valeur porte 0 à 5 **étoiles de mer**. La fiche affiche
  « Tenue : Correcte ★★★☆☆ ».

Règle de saisie unique : quand un critère se déduit d'un fait, **on saisit le fait et le critère se calcule**. Le fondateur ne
touche au critère calculé que si le calcul se trompe (forcer une valeur), ce qui reste l'exception.

## 1. Faits (on les saisit, ou OSM et les guides les remplissent)

| Bloc | Champ | Valeurs |
|---|---|---|
| Identité | Nom, noms alternatifs | texte |
| | Pays, île, région | lien vers la zone |
| | Zone de mouillage | un ou plusieurs polygones (D026) |
| | Repères | ponton d'annexe, épave, danger… (D026) |
| Amarrage | Modes | ancre, bouée, quai, aussière à terre (plusieurs) |
| | Bouées | nombre, gestionnaire, réservation, longueur ou tonnage maximal |
| | Capacité | 1 à 3 bateaux, une dizaine, grand plan d'eau |
| Fond | Nature | sable, vase, herbier, corail, roche, gravier, galets, dalle (plusieurs) |
| | Profondeur | minimum et maximum (m) |
| Bateau | Tirant d'eau maximal, longueur maximale | m |
| | Marée ou courant | oui, non |
| Exposition | Secteurs abrités du vent | N, NE, E, SE, S, SO, O, NO |
| | Houle venant de | mêmes secteurs (précise d'où vient le roulis, pour la météo) |
| | Vent irrégulier | rafales, vents catabatiques ou évitage la nuit : oui, non (fait baisser l'Abri du vent d'un cran) |
| | Saison défavorable | mois |
| | Abri cyclonique | trou à cyclone reconnu, réglementé en cas d'alerte (arrêté), à quitter |
| Règles | Statut | autorisé, bouées obligatoires, restreint, interdit |
| | Détail | texte, période, lien vers l'arrêté |
| Douane | Clearance sur place | oui, non |
| | Bureau le plus proche | lien vers la fiche du port d'entrée, distance en milles |
| | Démarches | horaires, déclaration en ligne (SailClear, eSeaClear), frais : repris de la fiche du port d'entrée, pas ressaisis |
| Prix | Montant | somme, devise, unité (nuit, bateau, mètre), qui encaisse ; « gratuit » |
| Débarquement | Trajet en annexe | court (< 200 m), moyen, long ou exposé au clapot ; débarque au sec ou mouillé |
| Contacts | VHF, téléphone | texte |
| Activités | Ce qu'on peut faire à partir du mouillage | plongée bouteille, randonnée, glisse (kite, surf, paddle, kayak), pêche, nature (oiseaux, tortues, mangrove), **culture et patrimoine** (musées, forts, distilleries, habitations, églises), marchés et gastronomie, excursions (tour de l'île, location) |

Snorkeling et plage ne sont plus des activités : ils sont notés par les critères Fonds marins et Plage (sinon double saisie).

### Autour : services à terre, par catégorie
Chaque service : **sur place**, **à proximité** (distance) ou **absent**, avec un nom si connu. Rempli d'abord par OSM et les guides.

| Catégorie | Services |
|---|---|
| Avitaillement | supermarché ou épicerie, boulangerie, marché, glace |
| Restauration | restaurant, bar ou snack |
| Eau | plein d'eau au quai, eau en bidons |
| Carburant | gazole, essence (au quai ou station à terre) |
| Déchets | poubelles, tri, huiles usagées, pompage des eaux noires |
| Santé | pharmacie, médecin, urgences ou hôpital |
| Réparation | mécanique, voilerie, électricité et électronique, gréement |
| Accastillage | shipchandler |
| Sortie de l'eau | travel-lift (tonnage), grue, cale de halage, aire de carénage |
| Confort | douches, laverie, recharge de gaz |
| Transport et argent | location de voitures, taxi ou bus, ferry, aéroport, distributeur |

## 2. Critères notés

### On les saisit (rien ne permet de les calculer)
| Groupe | Critère | Valeurs, de ★5 à ★1 ou 0 |
|---|---|---|
| Sécurité | Houle et roulis | Plan d'eau calme, Léger roulis, Rouleur par certaines houles ou sillages (navettes, ferries, jet-skis), Souvent rouleur, Très rouleur |
| | Approche | Facile même de nuit, Facile de jour, Dangers balisés, Délicate de jour seulement, Technique |
| | Sûreté | Aucun incident connu, Vigilance habituelle, Vols d'annexe signalés, Incidents graves |
| Confort | Calme | Silencieux, Calme, Animé en journée, Animé le soir, Bruyant la nuit |
| | Affluence | Souvent seul, Quelques bateaux, Fréquenté, Souvent plein, Bondé |
| | Qualité de l'eau | Cristalline, Claire, Correcte, Trouble, Polluée |
| | Nuisances | Aucune, Ponctuelles selon le vent ou la saison, Fréquentes |
| À terre | Plage | Remarquable, Belle, Petite, Peu engageante, Sans objet |
| Nature | Fonds marins | Exceptionnels, Très beaux, Intéressants, Pauvres, Rien à voir |
| | Paysage | Exceptionnel, Très beau, Agréable, Ordinaire, Urbain ou industriel |

### Ils se calculent (on saisit le fait d'origine)
| Groupe | Critère | Calculé depuis | Valeurs |
|---|---|---|---|
| Sécurité | Abri du vent | secteurs abrités, vent irrégulier | Abri tous temps (≥ 7 secteurs), Bien abrité des alizés (NE, E, SE), Abri partiel, Peu abrité, Exposé ; un cran de moins si vent irrégulier |
| | Tenue | nature du fond, barème du 24/11 | Excellente, Bonne, Correcte, Incertaine, Mauvaise ; à forcer si l'expérience dément le fond (dérapages) |
| À terre | Débarquement | repère « ponton d'annexe », sinon plage | Ponton d'annexe, Plage facile, Quai ou plage avec ressac, Difficile, Impossible ; à saisir s'il n'y a ni ponton ni plage notée |
| | Avitaillement | Autour : avitaillement, restauration | Bourg complet, Commerces de base, Restaurant ou snack, Dépannage, Sans objet |
| | Services nautiques | Autour : eau, carburant, déchets, réparation, accastillage, sortie de l'eau | Complets, Essentiels, Partiels, Dépannage, Sans objet |
| Prix | Prix | montant, selon seuils par devise | Gratuit, Modique, Moyen, Cher, Très cher |

### Nuit : peut-on y dormir agréablement ?
Ni un fait réglementaire ni une saisie : une **synthèse calculée**, affichée en pastille, sans étoiles (elle ne compte pas deux fois
dans la note).
- **Nuit agréable** : Abri du vent, Houle et Tenue à ★4 ou plus, Calme à ★3 ou plus.
- **Nuit possible par temps calme** : les autres cas.
- **Mouillage de jour** : Houle ou Tenue à ★2 ou moins, ou statut qui interdit la nuit.
Le fondateur peut la forcer (ex. « Mouillage de jour » à cause des moustiques ou des rafales nocturnes).

### Mouillages de repli (calculé, rien à saisir)
Pour chaque secteur de houle ou de vent qui rend le mouillage inconfortable, les mouillages à moins de 10 milles abrités de ce
secteur : « Si la houle de nord rentre : Anse Mitan (4 milles) ». Sert aussi au générateur d'itinéraire.

### Traçabilité (en base, jamais sur la fiche)
Par champ : source, date de collecte, date de dernière vérification, relu. **Rien de cela ne s'affiche sur la fiche** (décision du
fondateur, 24/11) : la page Crédits porte les sources, leurs licences et la date de mise à jour des données par zone.

## 3. Ce que le fondateur saisit, en résumé
Faits : amarrage, fond, profondeur, capacité, tirant d'eau, marée, secteurs, vent irrégulier, abri cyclonique, statut, clearance,
trajet en annexe, montant, contacts, activités, repères ; Autour quand OSM et les guides manquent. Critères : dix valeurs (houle, approche, sûreté, calme, affluence, eau, nuisances,
plage, fonds marins, paysage). Tout le reste se calcule.

## 4. Affichage sur la fiche
- **Portolea score** sur 10 : moyenne pondérée des étoiles × 2 (usage Général, docs/EVALUATION.md §4) ; « Sans objet » ne compte pas.
- **Cinq groupes** en barres : Sécurité, Confort, À terre, Nature, Prix.
- **Détail dépliable** : chaque critère, sa valeur en clair, ses étoiles de mer.
- **Avant la note** : « Mouillage interdit » remplace le score ; la pastille Nuit ; « Trou à cyclone » ; « Clearance sur place » ou le port d'entrée le plus proche.
- **Pas de date de vérification** sur la fiche : elle reste en base et sur la page Crédits.

## 5. Champs actuels supprimés ou fondus
| Champ actuel | Devient |
|---|---|
| houle (abrité, variable, rouleur) | Houle et roulis |
| note Abri | Abri du vent, calculé |
| accès, arrivée de nuit, note Accès | Approche |
| zone réglementée, restriction | Statut et détail |
| tenue, note Tenue | Tenue, calculée depuis le fond |
| ponton d'annexe, plage, note Débarquement et terre | Débarquement (calculé) et Plage |
| ambiance, note Calme | Calme |
| clarté de l'eau | Qualité de l'eau |
| sécurité | Sûreté |
| prix, note Prix | Prix calculé depuis le montant |
| note Services nautiques | Services nautiques, calculé depuis Autour |
| nuit (oui, non) | Nuit, synthèse calculée |
| activités snorkeling, plage, visite | Fonds marins, Plage, Culture et patrimoine |
| catamaran | Marée ou courant (24/11) |
| les neuf notes 0–5 | supprimées |

Conversion des valeurs déjà saisies par script ; les cas ambigus restent « Non renseigné ».

## 6. Structure en base (Supabase, plus tard)
| Table | Rôle |
|---|---|
| `criteres` (cle, groupe, libellés, ordre, poids, calcule) | les critères, éditables sans toucher au code |
| `criteres_valeurs` (critere, valeur, libellés, etoiles, ordre) | valeurs et étoiles |
| `place_criteres` (place, critere, valeur, force, source, date, relu) | valeur saisie ou forcée ; une ligne par source (fondateur, avis…) |
| `place_attributes` (place, cle, valeur jsonb, source, date) | faits à une valeur |
| `place_listes` (place, liste, valeur, a_confirmer) | amarrage, fond, activités, secteurs |
| `place_services` (place, service, presence, distance, nom, source) | Autour |

## 7. Questions au fondateur
1. Cinq valeurs par critère, ou trois pour saisir plus vite ?
2. Seuils de prix par devise pour un voilier de 12 m.
3. Les libellés des valeurs, que l'utilisateur lira tels quels.
