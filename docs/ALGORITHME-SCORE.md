# Algorithme du Portolea score (D029, codé le 24/11 : `site/evaluation.py`)

Complète `docs/REFERENTIEL-MOUILLAGE.md` : pour chaque critère, **valeur → note sur 10**, et pour les critères calculés, la règle
qui choisit la valeur. Puis la note de chaque groupe, le Portolea score du lieu, les garde-fous et les usages. Tout est déterministe
(tables et règles), aucun appel LLM.

Conventions :
- Chaque valeur a une **note de 0 à 10**. Les **étoiles de mer** affichées = note ÷ 2, arrondie à la demi-étoile (8 → ★★★★☆).
- « Sans objet » et « Non renseigné » n'ont pas de note : le critère sort de la moyenne, les poids des autres se répartissent.
- Lecture d'une note de critère (barème du fondateur) : **8–10 favorable, 6–7 correct, 4–5 incertain, 2–3 déconseillé, 0–1 dangereux**.
- Deux notions distinctes (barème du fondateur, point 4) : la note d'un critère mesure une qualité **du lieu** (le fond retient-il
  une ancre ?) ; la sécurité du moment (vent annoncé, matériel, longueur de chaîne) relève de la météo de la fiche, pas du score.

## 1. Critères calculés à partir des faits

### Tenue (Sécurité)
**Étape 1 — note du fond** (barème du fondateur ; corail ajouté pour les Antilles) :

| Nature du fond | Note | Valeur affichée |
|---|---|---|
| Sable fin, sable compact, sable (non précisé) | 10 | Excellente |
| Vase compacte | 9 | Excellente |
| Sable vaseux | 8 | Bonne |
| Vase (non précisée) | 7 | Bonne |
| Vase molle | 5 | Correcte |
| Gravier | 4 | Incertaine |
| Galets | 3 | Incertaine |
| Herbier | 2 | Mauvaise (et souvent protégé) |
| Corail, roche | 1 | Mauvaise (corail protégé, à éviter) |
| Dalle rocheuse | 0 | Dangereuse |

**Étape 2 — fonds mêlés** : on vise la meilleure tache, mais on risque de tomber à côté.
Note = meilleur fond − 1 par fond présent noté 3 ou moins (au plus − 3), jamais sous le pire fond.
Ex. sable + herbier → 10 − 1 = 9 ; sable + herbier + roche → 8 ; vase + roche → 6.

**Étape 3 — corrections par l'expérience** (guides, fondateur, avis) :
- dérapages signalés → **plafond 3** ;
- « bonne tenue » confirmée → **plancher 8** ;
- profondeur de mouillage au-delà de 15 m → − 1 (la chaîne manque souvent).

**Valeur** : 9–10 Excellente, 7–8 Bonne, 5–6 Correcte, 3–4 Incertaine, 1–2 Mauvaise, 0 Dangereuse.

### Abri du vent (Sécurité)
Chaque secteur abrité vaut sa part du vent de l'année aux Antilles (alizés dominants). Poids indicatifs, à recalculer par zone
avec les données de vent ERA5 (Copernicus, libres) :

| Secteur | E | NE | SE | N | S | NO | SO | O |
|---|---|---|---|---|---|---|---|---|
| Poids | 35 | 25 | 20 | 7 | 5 | 3 | 3 | 2 |

Note = somme des poids des secteurs abrités ÷ 10. Vent irrégulier (rafales, catabatiques, évitage) → − 2.

| Note | Valeur |
|---|---|
| 9–10 (au moins 7 secteurs) | Abri tous temps |
| 7,5–8,9 | Bien abrité des alizés (NE + E + SE = 8) |
| 5–7,4 | Abri partiel |
| 2,5–4,9 | Peu abrité |
| 0–2,4 | Exposé |

### Débarquement (À terre)
1. Un repère « ponton d'annexe » existe → **Ponton d'annexe, 10**.
2. Sinon, Plage notée Petite ou mieux **et** Houle à Léger roulis ou mieux → **Plage facile, 8**.
3. Sinon, valeur saisie : Quai ou plage avec ressac 5, Difficile 3, Impossible 0.
4. Trajet en annexe : moyen − 1, long ou exposé au clapot − 2 ; débarque mouillé − 1 (plancher 0).

### Avitaillement (À terre)
D'après la liste « Autour » ; « sur place » = moins de 1 km du débarquement, « à proximité » = 1 à 3 km.

| Règle (la première qui s'applique) | Valeur | Note |
|---|---|---|
| Supermarché + boulangerie + restaurant sur place | Bourg complet | 10 |
| Supermarché ou épicerie sur place | Commerces de base | 8 |
| Restaurant ou snack sur place, sans commerce | Restaurant ou snack | 5 |
| Commerce ou restaurant seulement à proximité | Dépannage | 3 |
| Rien à moins de 3 km | Sans objet | — |

### Services nautiques (À terre)
| Règle | Valeur | Note |
|---|---|---|
| Eau + carburant + (réparation ou sortie de l'eau) + accastillage, sur place ou à proximité | Complets | 10 |
| Eau + carburant | Essentiels | 8 |
| Eau, carburant ou pompage des eaux noires (l'un des trois) | Partiels | 5 |
| Seulement réparation ou accastillage à proximité | Dépannage | 3 |
| Aucun | Sans objet | — |

### Prix
Montant ramené en euros par nuit pour un voilier de 12 m (taux fixes mis à jour une fois par mois ; seuils à valider) :

| Montant | Valeur | Note |
|---|---|---|
| Gratuit | Gratuit | 10 |
| Jusqu'à 10 € | Modique | 8 |
| 10 à 25 € | Moyen | 6 |
| 25 à 50 € | Cher | 3 |
| Plus de 50 € | Très cher | 1 |

## 2. Critères saisis : valeur → note

| Critère | 10 | 8 | 5 à 6 | 3 | 0 à 2 |
|---|---|---|---|---|---|
| Houle et roulis | Plan d'eau calme | Léger roulis | Rouleur par certaines houles ou sillages (5) | Souvent rouleur | Très rouleur (1) |
| Approche | Facile même de nuit | Facile de jour | Dangers balisés (6) | Délicate, de jour seulement | Technique (1) |
| Sûreté | Aucun incident connu | Vigilance habituelle (7) | — | Vols d'annexe signalés | Incidents graves (0) |
| Calme | Silencieux | Calme | Animé en journée (6), Animé le soir (4) | — | Bruyant la nuit (1) |
| Affluence | Souvent seul | Quelques bateaux | Fréquenté (6) | Souvent plein | Bondé (1) |
| Qualité de l'eau | Cristalline | Claire | Correcte (6) | Trouble | Polluée (0) |
| Nuisances | Aucune | — | Ponctuelles (6) | — | Fréquentes (2) |
| Plage | Remarquable | Belle | Petite (6) | Peu engageante | Sans objet (—) |
| Fonds marins | Exceptionnels | Très beaux | Intéressants (6) | Pauvres | Rien à voir (1) |
| Paysage | Exceptionnel | Très beau | Agréable (6), Ordinaire (4) | — | Urbain ou industriel (2) |

Les guides et le web **proposent** une valeur par mots déclencheurs (« rouleur », « casiers », « sono », « cristalline »…) ;
le fondateur la confirme ou la change.

## 3. Plusieurs sources pour un même critère
- Une valeur du **fondateur** prime toujours.
- Sinon, les sources (guides, web, avis collectés au lancement) donnent chacune une note ; la note retenue est leur **moyenne
  pondérée** (guide 1, web 1, avis tiers 0,5 chacun plafonnés à 3) ; la valeur affichée est celle dont la note est la plus proche.
- Après le lancement, les avis des membres s'ajoutent par la moyenne bayésienne de `docs/EVALUATION.md` §10.

## 4. Note de chaque groupe
Moyenne pondérée des critères notés du groupe :

| Groupe | Critères et poids |
|---|---|
| Sécurité | Abri du vent 25, Houle et roulis 25, Tenue 25, Approche 15, Sûreté 10 |
| Confort | Calme 30, Affluence 25, Qualité de l'eau 25, Nuisances 20 |
| À terre | Débarquement 35, Plage 25, Avitaillement 25, Services nautiques 15 |
| Nature | Fonds marins 55, Paysage 45 |
| Prix | Prix 100 |

## 5. Portolea score du lieu
**Score = Sécurité × 35 % + Confort × 20 % + À terre × 20 % + Nature × 15 % + Prix × 10 %**, groupes non notés retirés et poids
répartis. Une décimale.

Conditions et garde-fous, appliqués dans cet ordre :
1. **Statut interdit** → pas de score, « Mouillage interdit » à la place.
2. **Pas assez de données** : moins de deux critères de Sécurité notés, ou moins de 25 % des poids connus (40 % jusqu'au 25/11) → « Pas encore de note ».
3. **Plafonds de sécurité** (« un beau lieu où l'on dérape n'est pas un bon mouillage ») :
   Tenue ≤ 2 ou Houle ≤ 1 → score plafonné à 5 ; Sûreté = 0 → plafonné à 4 ; Approche ≤ 1 → plafonné à 6.
4. **Confiance** : part des poids connus ≥ 75 % élevée, ≥ 50 % moyenne, sinon « note estimée ».

| Score | Libellé |
|---|---|
| 9 à 10 | Excellent |
| 8 à 8,9 | Très bon |
| 7 à 7,9 | Bon |
| 5 à 6,9 | Correct |
| moins de 5 | Mitigé |

**Abri cyclonique** et **statut restreint** ne changent pas le score : ce sont des pastilles, affichées avant la note.

## 6. Nuit (synthèse, sans note)
- **Nuit agréable** : Abri du vent, Houle et Tenue ≥ 8, Calme ≥ 6.
- **Mouillage de jour** : Houle ≤ 3, Tenue ≤ 3, ou statut qui interdit la nuit.
- **Nuit possible par temps calme** : tous les autres cas. Le fondateur peut forcer la valeur.

## 7. Scores par usage (générateur d'itinéraire)
Même calcul, autres poids, sur les critères ; exclusion = l'usage n'est pas proposé, avec sa raison.

| Usage | Exclu si | Poids |
|---|---|---|
| Nuit sûre | Nuit = Mouillage de jour, Sûreté = 0 | Tenue 30, Houle 25, Abri 25, Calme 10, Approche 10 |
| Pause déjeuner | — | Fonds marins 25, Plage 25, Paysage 20, Qualité de l'eau 15, Approche 15 |
| Famille, jeunes enfants | Houle ≤ 3, Débarquement ≤ 3, Sûreté ≤ 3 | Débarquement 20, Plage 20, Houle 20, Qualité de l'eau 15, Calme 10, Avitaillement 15 |
| Snorkeling et nature | — | Fonds marins 45, Qualité de l'eau 25, Paysage 20, Affluence 10 |
| Escale technique | — | Services nautiques 45, Avitaillement 20, Débarquement 20, Abri 15 |
| Sauvage | — | Affluence 35, Calme 30, Paysage 25, Nuisances 10 |
| Débutant (filtre) | Approche ≤ 3, Houle ≤ 3, Tenue ≤ 4 | — |

Un usage n'est affiché « Adapté à » qu'à partir de 7, et seulement si la moitié de ses poids est connue.

## 8. Exemple : Cul-de-Sac du Marin
Faits : vase, abrité de tous les secteurs sauf SO et O, ponton d'annexe, services complets, gratuit à l'ancre.
- Tenue : vase non précisée 7 → **Bonne**. Abri : 35+25+20+7+5+3 = 95 → 9,5, pas de vent irrégulier → **Abri tous temps**.
- Houle (saisie) : Plan d'eau calme 10. Approche : Facile de jour 8 (balisé, hauts-fonds). Sûreté : Vigilance habituelle 7.
- Sécurité = (9,5×25 + 10×25 + 7×25 + 8×15 + 7×10) ÷ 100 = **8,5**.
- Confort : Animé en journée 6, Souvent plein 3, Trouble 3, Nuisances ponctuelles (moustiques) 6 → **4,5**.
- À terre : Ponton 10, Plage sans objet, Bourg complet 10, Services complets 10 → **10**.
- Nature : Fonds pauvres 3, Paysage agréable 6 → **4,35**. Prix : gratuit **10**.
- **Score = 8,5×0,35 + 4,5×0,20 + 10×0,20 + 4,35×0,15 + 10×0,10 = 7,5 « Bon »**.
- Usages : Escale technique 9,9 et Nuit sûre 8,4, adaptés ; Snorkeling 3,6, non. Le lieu n'est plus « déconseillé » :
  il est bon pour ce qu'il est.
