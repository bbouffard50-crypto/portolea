# Générateur d'itinéraire (D040, validé par le fondateur le 25/11/2026)

But : « dates, port de départ, Go » donne un programme jour par jour crédible pour un équipage et un bateau donnés, sur les
escales Portolea ; le mode expert affine (bateau, niveau, style, rythme, nuit). Tout est déterministe (CLAUDE.md §3.5) : tables
et règles ci-dessous, aucun LLM pour planifier ; le LLM ne sert qu'au texte d'ambiance d'une journée, mis en cache.
Rappel permanent : un programme n'est pas une route de navigation (CLAUDE.md §8) ; durées et heures sont des ordres de grandeur.
Sources : recherche web du 25/11/2026 (loueurs, ARC, guides, douanes, ponts) ; détail en fin de document.

## 0. Accès : compte obligatoire (décision du fondateur, 25/11/2026)
- Créer un itinéraire demande d'être **membre connecté** (D038 : Google, Facebook, Microsoft ou LinkedIn, sans mot de passe),
  inscription finalisée (CGU et confidentialité acceptées). Sans cela, aucun calcul n'est lancé.
- La page `/fr/itineraires/nouveau/` reste visible par tous (présentation, exemple de programme, formulaire) pour le
  référencement et pour donner envie. Le bouton « Créer mon itinéraire » ouvre, pour un visiteur, le panneau de connexion.
- Les champs déjà saisis sont gardés dans le navigateur (`sessionStorage`) pendant la connexion. Le retour du fournisseur, puis
  l'étape « Finaliser votre inscription » s'il s'agit d'un nouveau membre, ramènent sur la page avec les champs remplis, et le
  calcul part aussitôt. Le formulaire départ/arrivée de l'accueil (D020) suit le même chemin.
- Le profil préremplit le bateau (type, longueur, tirant d'eau) et les préférences (niveau, équipage, style, rythme) ; ce que
  le membre change dans le générateur peut être enregistré dans son profil (case « garder pour mes prochains itinéraires »).
- Chaque programme calculé est enregistré dans « Mes itinéraires », privé par défaut (COMMUNAUTE.md), modifiable et
  supprimable ; il disparaît avec le compte (`supprimer_mon_compte()`).
- Limite : le calcul tournant dans le navigateur, les données qu'il lit (lieux, portes, ponts) sont publiques sur le site
  statique. Le compte filtre l'usage, il ne protège pas les données. Le fondateur l'accepte (25/11/2026) : pas de Worker de
  protection ; à revoir si une copie de la base est constatée.

## 1. Ce que l'utilisateur saisit
**Mode rapide (4 champs, fondateur, 25/11)** : port de départ, port de retour (par défaut le même), **ce que l'on souhaite
visiter** (une ou plusieurs destinations : escale, île, archipel ou pays), durée (dates de début et de fin, ou seulement un
nombre de nuits). Défauts : catamaran 42 pieds de location, tirant d'eau 1,30 m, équipage « confirmé »,
style « mix », rythme « équilibré », pas de navigation de nuit, à bord à 17 h le premier jour (9 h sur son propre bateau),
bateau rendu le dernier jour avant 10 h.
Une destination souhaitée (`visiter`) vaut 30 points d'approche, gagnés à mesure qu'on s'en approche et acquis par une nuit sur
place, puis 5 points par nuit qu'on y passe et 3 pour chaque coin nouveau (escale à plus de 1,5 mille des précédentes) : le
programme y reste et en fait le tour, au lieu d'y toucher. Elle entraîne ses zones liées (les Tobago Cays avec les Grenadines)
et donne le sens de la marche à la place du rayon de demi-tour. Hors de portée, le programme sort quand même avec l'alerte
« souhait non atteint » et dit combien de nuits il faudrait (`nuitsMin`) ; atteinte de justesse (moins d'une nuit sur quatre sur
place), il le dit aussi (« souhait effleuré ») et propose d'allonger. Sous le champ, la page liste les îles à portée du départ
et de la durée saisis (`destinations()`), avec les nuits qu'il faut au moins.
Libellés des destinations (`libelles()`, `trouver()` dans le moteur, testés) : un libellé ne désigne qu'une zone. Deux zones
du même nom : même pays, chacune dit son genre (« Grenade (pays) », « Grenade (île) ») ; pays différents, chacune dit son pays
(« Grenadines (Saint-Vincent-et-les-Grenadines) », « Grenadines (Grenade) ») ; mêmes escales, un seul libellé (« Anguilla »).
Saisi seul, « Grenadines » désigne la zone qui a le plus d'escales, celles de Saint-Vincent. Avant cette règle, le libellé nu
allait aux Grenadines de la Grenade : hors de portée en sept nuits, le programme retombait sur le tour de la Martinique.

**Mode expert (dévoilement progressif, un écran de plus)** :
| Champ | Valeurs | Effet |
|---|---|---|
| Bateau | MVP : type (voilier, catamaran, moteur déplacement, moteur rapide), longueur, tirant d'eau, tirant d'air facultatif ; liste de modèles plus tard | vitesse de plan (§2), filtres durs profondeur / longueur / ponts |
| Loué ou à soi | loueur / propriétaire | loueur : nuit interdite, mouillé 1 h avant le coucher, embarquement à 17 h (nuit à bord au port, premier appareillage à 10 h après la mise en main), retour à 10 h |
| Niveau | junior / confirmé / expert | junior : approche « facile », pas de houle, étapes ≤ 20 nm et ≤ 4 h ; confirmé : ≤ 60 nm et 10 h 30, soit toutes les traversées de jour entre deux îles (Pitons → Bequia, 54 nm) ; expert : ≤ 75 nm et 11 h 30, nuit possible |
| Équipage | famille jeunes enfants / famille / adultes / marins | usage dominant (EVALUATION §4) : Famille, Général, Snorkeling, Sauvage |
| Style | famille / sport / culture / mix | pondère les usages ; culture favorise bourgs, histoire, marchés ; sport favorise activités, rando, kite |
| Rythme | détente / équilibré / intense | nm par jour visés : 8-15 / 15-25 / 25-40 ; jours sans navigation : 1 sur 3 / 1 sur 5 / 0 |
| Nuit | non / oui si utile / je veux une nuit en mer | §5.3 ; « oui » seulement pour expert propriétaire, ou loueur avec dérogation (case à cocher « mon loueur l'autorise ») |
| Retour | même port (boucle) ou autre port (aller simple) | fixe le dernier jour ; une demande sans retour revient au départ |
| À bord le premier jour | heure | avant 15 h : on appareille le jour même (étape courte) ; après, sur un bateau loué : nuit au port, départ le lendemain à 10 h |
| Avitaillement | (pas de champ au MVP) | table des ports (§5.4.6) : plein du départ, commerces, eau et carburant en route, nuits sans rien |
| Budget | libre / modéré / serré | serré : exclut bouées et marinas chères sauf obligation (parcs) |

Les préférences vivent dans le profil membre (EVALUATION §6, même objet) ; voir §0.

## 2. Modèle de vitesse (vitesse de plan en nœuds, sur l'eau)
Base = vitesses réellement constatées sur passage (médianes ARC 2016-2025, moteur compris), pas la vitesse de coque théorique.
| Bateau | Longueur | V_plan voile | V_moteur |
|---|---|---|---|
| Voilier mono | < 32 pi | 4,5 | 5 |
| | 32-37 | 5,0 | 5,5 |
| | 38-45 | 5,5 | 6 |
| | 46-52 | 6,0 | 6,5 |
| | > 52 | 6,5 | 7 |
| Catamaran croisière | 38-42 | 5,5 | 6,5 |
| | 43-47 | 6,0 | 7 |
| | 48-55 | 6,5 | 7,5 |
| Catamaran performance (Outremer, Catana…) | | +1,0 | |
| Moteur déplacement (trawler) | | — | 8 |
| Moteur semi-planant | | — | 14 |
| Moteur planant / hors-bord | | — | 22 (12 en canal, mer formée) |
Saisie libre sans modèle : V_plan = 0,75 × 2,43 × √LWL(m) avec LWL ≈ 0,92 × longueur hors tout ; cata +0,5.

**Allure** (angle entre le cap orthodromique de l'étape et le vent prévu) : coefficient sur V_plan et facteur de distance.
| Allure | Angle au vent | Coef. vitesse | Facteur distance |
|---|---|---|---|
| Près serré impossible | < 45° mono, < 55° cata | louvoyage : 0,75 | 1,4 mono, 1,7 cata (1/cos) |
| Près bon plein | 45-60° | 0,85 | 1,05 |
| Travers | 60-110° | 1,00 | 1,0 |
| Largue | 110-150° | 1,00 | 1,0 |
| Vent arrière | > 150° | 0,85 | 1,05 (tirer des bords de largue) |
Passage au moteur (V_moteur, facteur 1,0) : par petit temps ou dans le dévent, quand le vent ne porte plus le bateau aux
trois quarts de sa vitesse de plan (4 nd pour 5,5 nd de plan) ; et au près ou en louvoyant, quand la voile avance de moins que
ce seuil **vers le but** (à vitesse sur l'eau, un catamaran qui louvoie mettait 16 h 30 de Grenade à Carriacou, 31 milles
que les loueurs comptent 6 h ; au moteur face à la mer, 6 h 45). Le seuil suit la vitesse de plan, pour qu'un bateau réglé plus
rapide ne devienne pas plus lent sous le vent des îles ; l'équipage peut le fixer en nœuds (0 : toujours à la voile, le facteur
de louvoyage joue). Un bateau à moteur ignore l'allure mais prend un facteur 0,8 face à la mer (angle < 60°) dans les canaux.

**Canaux entre les îles** (part d'une arête du graphe exposée à la mer du large, §6) : **décision du fondateur du 25/11/2026,
« plus réalistes, 6,5 nœuds »**. À la voile, la vitesse de plan y est multipliée par 6,5 / 5,5 : l'alizé est renforcé dans les
canaux, le catamaran de référence (5,5 nd de plan) y marche à 6,5 nd, les autres bateaux en proportion (monocoque de 10 m :
5,9 nd). L'ancien coefficient de mer de 0,9 disparaît à la voile ; au moteur face à la mer, le facteur 0,8 reste. Courant
portant ouest : −0,5 nd si l'on remonte vers l'est, +0,5 vers l'ouest. Résultat : Le Marin → Rodney Bay en 5 h (4 à 5 h
chez les loueurs), Saint-Vincent → Pitons en 8 h 30, et Bequia à portée de jour depuis Le Marin en 14 nuits. Sous le vent
d'une île et à l'abri, la vitesse de plan ne change pas. Vent > 25 nd prévu : second temps, avec la prévision.

**Durée d'étape** = (distance × facteur distance) / (V_plan × coefficients) × 1,15 (marge) + 0,5 h (appareillage, mouillage) ;
minimum 1 h ; arrondie au quart d'heure. Les loueurs tablent sur 7 nd sans marge ; nous gardons la marge de 15 % et les manœuvres.

**Calcul affiché et modifiable** (décision du fondateur) : chaque étape montre son calcul en clair (« 22 nm, au près par alizé
d'E 18 nd : 22 × 1,4 = 31 nm à 5,5 × 0,75 = 4,1 nd, + 15 % + 30 min = 8 h 15 »). Un réglage « Mon bateau va plus vite / moins
vite » permet de changer la vitesse de plan (voile et moteur), la marge (0 à 30 %) et le seuil de bascule moteur ; tout le
programme se recalcule. Pour un voilier, le sens du vent par rapport à la route de chaque étape (allure) est toujours pris en
compte : la même étape n'a pas la même durée à l'aller et au retour.

## 3. Vent et saison
- Sans prévision (départ à plus de 7 jours) : vent moyen du mois dans la case de 2° de l'étape (`climatologie-vent.csv`,
  moyennes ICOADS 1971-2000 de la NOAA, 172 cases de mer) : en Martinique 77° et 15,6 nd en janvier, 90° et 12,1 nd en
  octobre ; à Miami 60° et 14 nd l'hiver, 106° et 10 nd l'été. C'est une moyenne : le programme annonce « alizé d'est-nord-est,
  15 nd en moyenne, souvent 20 à 25 » de décembre à avril.
- Avec prévision (départ dans les 7 jours) : **second temps** (décision du fondateur, 25/11) : quand la donnée fraîche sera
  là, le vent prévu remplacera la moyenne du mois et la page dira « d'après la prévision du … ». D'ici là, tout programme
  porte `meteo.source = saison` et la page annonce « vent moyen de la saison ».
- Dates facultatives (fondateur, 25/11) : sans date, la demande donne le nombre de nuits et, si elle veut, le mois (par défaut
  le mois en cours) ; le moteur prend un samedi de ce mois pour la saison, le soleil et les jours d'ouverture des bureaux, et le
  programme s'affiche en « jour 1, jour 2… » (`datesSupposees`).
- Saison cyclonique (1er juin-30 nov., cœur mi-août-mi-oct.) : bandeau d'alerte, abris cycloniques (attribut `abri_cyclonique`)
  signalés sur le programme, aucune exclusion.
- Houle de nord (nov.-mars) : un mouillage dont `houle_de` contient le nord ou le nord-ouest perd un point et la journée le
  dit (« il roule quand elle rentre ») ; il n'est plus exclu : l'exclusion ôtait Admiralty Bay, donc l'entrée aux Grenadines.
- Christmas winds (mi-déc.-fin janv.) : rythme junior et famille abaissé d'un cran, canaux > 25 nm évités pour junior.

## 4. Heures de jour
- Lever et coucher du soleil calculés par formule (position, date) : aux Antilles 17 h 30 (nov.) à 18 h 40 (juin), nuit noire
  25 min après ; Bahamas et Floride plus variables.
- **Heure limite d'arrivée** = coucher − 60 min (loueur, confirmé) ; − 90 min (junior, famille, mouillage à approche
  « balisée » ou à bouées) ; coucher − 0 pour expert sur un mouillage à approche « facile, même de nuit ».
- **Départ au plus tôt** = lever + 30 min ; par défaut 8 h 30 (petit-déjeuner, annexe) ; une étape de plus de 5 h part à 7 h ;
  une traversée de plus de 8 h part au lever du soleil et le dit (les équipages lèvent l'ancre à 6 h 20 pour Pitons → Bequia).
- Mouillages où l'arrivée de nuit est interdite ou déraisonnable : Tobago Cays et tout lagon récifal, Petite-Terre (départ
  avant la nuit), Jolly Harbour (fermé après 18 h), tout lieu `approche` = délicate ou technique. Ils imposent la limite − 90 min.
- Journée type : départ → étape → arrivée ≤ limite ; si l'arrivée dépasse, l'étape est raccourcie (escale intermédiaire) ou
  avancée (départ plus tôt), jamais tolérée.

## 5. Contraintes de passage
### 5.1 Ponts et passages à horaires (table `data/raw/passages/ponts.csv`, vérifiée à date)
| Passage | Horaires | Tirant d'air fermé | État |
|---|---|---|---|
| Simpson Bay (SXM, VHF 12) | sortie 8 h 30, 10 h 30, 16 h ; entrée 9 h 30, 11 h 30, 14 h, 17 h | 2,4 m | ouvert |
| Causeway (SXM, VHF 12) | 8 h, 10 h, 16 h 30 | 6,2 m | ouvert |
| Sandy Ground (Marigot, VHF 16) | 8 h 30 et 17 h, deux sens, lun.-sam. | 3 m | incertain : en panne du 19/01 au 19/02/2026, état actuel non attesté |
| Rivière Salée (Gabarre + Alliance, Guadeloupe) | — | — | fermé : les ponts ne se lèvent plus depuis 2013, contourner par le sud |

Les ponts de Floride ne sont pas en table : aucune escale Portolea n'est derrière un pont mobile (Miami se rejoint par Government
Cut ou Biscayne Channel). `acces-ponts.csv` dit quelles escales sont derrière quels ponts : Simpson Bay Marina, Lagoon Marina
et Port de Plaisance, la rade intérieure du lagon, Portofino Marina et St. Maarten Ship Yard par Simpson Bay ; Marina Royale
par Sandy Ground, sinon Simpson Bay puis le Causeway. Un pont « incertain » n'est jamais compté. La carte de routage ne trace
que l'accès direct : `data/raw/passages/corrections.csv` ferme le lagon au nord (Sandy Ground) et à l'ouest, faux passages de
la trame de 0,18 mille ; on n'entre au lagon que par le pont de Simpson Bay, et Marigot → Simpson Bay fait le tour de l'île
(9 milles). Tant que Sandy Ground est incertain, Marina Royale n'est pas proposée (le détour par le lagon n'est pas tracé).
Règle : une étape qui franchit un passage prend la prochaine ouverture après l'heure d'arrivée prévue au pont (+ 15 min
d'attente), le programme l'affiche comme sous-étape (« 10 h 30 pont de Simpson Bay »). Passage fermé → itinéraire alternatif.
Tirant d'air du bateau > hauteur fermée et pas d'ouverture compatible → passage exclu.

### 5.2 Formalités (tables `clearance.csv` et `formalites-pays.csv`, vérifiées le 25/11/2026)
Règles du moteur, toutes lues dans les tables :
1. **Changement de territoire** (colonne `territoire`) : l'escale d'arrivée est un point de clearance du pays d'arrivée
   (88 points en table, 85 rattachés à une escale, 50 avec leurs heures), atteint pendant ses heures ; le programme réserve `duree_h`
   (1 h aux Antilles françaises, 1 h 30 ailleurs, 2 h à Cuba, en République dominicaine, en Jamaïque et à Trinité).
2. **Sortie** (`sortie` = oui, ou vide : inconnu, traité comme oui) : la dernière escale avant de quitter le pays est un
   point de clearance, pendant ses heures, et le départ suit dans le délai noté (24 h en général, Sainte-Lucie comprise,
   4 h à Trinité). `sortie` = non : Bahamas, États-Unis.
3. **Court séjour** (`groupee_h`) : entrée et sortie faites en une fois à l'arrivée si le séjour ne dépasse pas 24 h à
   Sainte-Lucie et à Anguilla, 72 h à Montserrat, 14 jours en Dominique ; la règle 2 saute alors. Sainte-Lucie : les 72 h
   souvent citées ne sont confirmées par aucune page lue, et un journal de bord de 2026 lit 24 h pour un bateau de location ;
   la table retient 24 h, la note dit de demander au bureau.
4. **À l'intérieur d'un pays** (`interne`) : `port` = formalité à chaque changement de port (Trinité-et-Tobago, Cuba,
   République dominicaine, Jamaïque), comptée 1 h à chaque escale ; `permis` = un permis pris à l'entrée (Sainte-Lucie,
   Dominique, Antigua, Montserrat, Nevis, Anguilla, Barbade, Curaçao), rappelé dans le programme, sans escale de plus.
5. **Heures inconnues** (`horaires` vide) : le point compte comme ouvert de 9 h à 12 h en semaine seulement, et le programme
   dit « heures à confirmer par téléphone ». **Fiabilité** (`fiabilite`) : `officiel` (site d'une autorité), `pratique` (port,
   guide, équipages), `non_verifie` (source non lue) ; les deux dernières ajoutent « à confirmer » dans le programme.
6. **Préavis** (`preavis_h`, `declaration`) : rappel la veille (SailClear, eSeaClear, Click2Clear, démarches simplifiées,
   CBP ROAM) ; obligatoire 24 h avant à Montserrat et aux Turks-et-Caïcos.
7. Coûts (`frais`) dits avec la formalité d'entrée, jamais comme critère de choix.
8. **Bureau voisin** : pour **sortir** du pays, une escale du même pays à moins de 1,5 mille d'un bureau en profite (annexe
   ou à pied). Pour **entrer**, il faut aller droit au port d'entrée (`entree_directe` = oui, tous les pays sauf les îles
   françaises, les États-Unis, Porto Rico et les îles Vierges américaines, où l'on déclare en ligne puis on mouille) : l'escale
   du bureau, ou une escale de sa baie (à 0,35 mille ; ou à 0,75 mille à vol d'oiseau et 1,3 mille par la mer, `MEME_BAIE` dans
   `site/itineraire_donnees.py`), ou une escale nommée par la table (colonne `aussi` : Falmouth Harbour pour English Harbour,
   Lower Bay pour Port Elizabeth, la rade de Simpson Bay). Colonne `sens` = sortie : bureau de sortie seulement (Prickly Bay ;
   on entre en Grenade à St George's ou à Tyrrel Bay). Le moteur porte la règle (`en` = 0 dans `clearance`, `entrable()`)
   jusque dans le calcul de portée. Le programme dit la distance. 88 bureaux en table, 215 escales desservies, dont 39 pour
   la sortie seulement (Cumberland Bay, Ashton, Mount Hartman Bay, Carlisle Bay…). Castries ajouté le 25/11 (port d'entrée
   de la page officielle de Sainte-Lucie, heures générales de la douane).
9. **Sortie faite d'avance** (`depart_sous_h`) : faite à un bureau, elle reste valable 24 h (4 h à Trinité) : le programme peut
   la placer la veille ou le matin, puis passer une dernière nuit dans une anse, même à bureau (souvent fermé sous le vent de
   Saint-Vincent), avant la traversée (« déjà faite » le lendemain). Elle ne se montre que si elle sert un jour suivant ; sinon
   la journée reprend sa jumelle calculée sans elle (départ à l'heure).
10. **Heures du bureau pour la sortie** : au port de départ, entre l'embarquement et l'appareillage (sinon l'appareillage
    attend la fin de la formalité) ; la veille, pas plus tôt que la validité ne le permet ; jamais pendant l'entrée du même
    jour (le bureau est pris). Nuit en mer : sortie le jour du départ, finie avant d'appareiller.
11. **Dernier jour** : une entrée dans le pays du port de retour ne se remet pas au lendemain de la croisière ; quand le
    bureau d'entrée est celui du port de retour (nuit au mouillage voisin), on rentre d'abord, la formalité se fait au port.

**Îles françaises.** Un seul texte, l'arrêté du 5 août 2024 du préfet de la Martinique, pour les quatre territoires : clearance
pour tout navire, quel que soit son pavillon, qui vient d'un port étranger, d'un espace maritime étranger ou de la haute mer,
ou qui y part. Il ne cite pas le trajet d'une île française à l'autre. Mais ce trajet traverse des eaux étrangères ou la haute
mer, le formulaire de la douane propose « Antilles françaises » comme escale précédente, et les équipages font la clearance à
chaque île. La table compte donc **Martinique, Guadeloupe, Saint-Martin et Saint-Barthélemy comme quatre territoires**
(fiabilité `pratique`). Aucune formalité à l'intérieur d'une île et de ses dépendances (Guadeloupe, Les Saintes, Marie-Galante,
La Désirade). Gustavia exige en plus la déclaration de son port. Seule une réponse écrite de la douane
(sgi-antilles-guyane@douane.finances.gouv.fr) lèverait le doute : si elle dit non, donner le même `territoire` aux pays concernés.

Non trouvé : heures de Clifton (non vérifiées), de Wallilabou, de Port Zante et de Charlestown, week-end des îles Vierges
britanniques, heures de la plupart des ports d'entrée des Bahamas, de Cuba et de la République dominicaine ; clearance de
sortie des îles Vierges américaines, de Porto Rico et des Caïmans ; Venezuela (aucune source lue). Noonsite réserve ses pages
de formalités à ses membres payants : non consulté.

### 5.3 Navigation de nuit
- Loueur sans dérogation : interdite du coucher au lever (Moorings, Sunsail, loueurs locaux via assurance) ; le programme ne
  propose jamais d'étape dont l'arrivée dépasse la limite du §4.
- Expert propriétaire, ou dérogation : étape de nuit proposée seulement si elle fait gagner une journée (distance 60-130 nm,
  ex. Le Marin → Bequia 90 nm), départ entre 15 h et 17 h pour arriver au lever du jour, jamais d'arrivée entre nuit noire et
  lever ; mouillage d'arrivée à approche « facile » (note 8 ou plus) ou port, toujours de jour ; jamais contre une nuit
  imposée. Elle est badgée « nuit en mer » et suivie d'une journée de repos.
- « Je veux une nuit en mer » : la place dès que le programme compte ≥ 5 nuits, de préférence au portant ou au travers.

### 5.4 Règles de composition d'un programme
1. Première étape ≤ 3 h (prise en main), sauf s'il faut déjà faire route vers une destination souhaitée. À bord après 15 h sur
   un bateau loué (le cas courant : 17 h ; c'est aussi l'heure par défaut, 9 h sur son propre bateau) : nuit à bord au port,
   journée « Embarquement » (avitaillement, liste de départ), premier appareillage à 10 h le lendemain, après la mise en main,
   et ce jour-là 5 h 15 de mer au plus, même en route vers une destination.
2. Dernière nuit à ≤ 2 h du port de retour (4 h quand la restitution est l'après-midi) ; arrivée une heure avant l'heure de
   restitution (défaut 10 h), le temps du plein et de l'état des lieux.
3. Une « grande étape » (> 25 nm) par tranche de 7 jours pour détente/équilibré, deux pour intense, pas deux de suite : au-delà
   elle coûte 4 points, sans être interdite ; en route vers une destination souhaitée ou sur le retour, elle ne coûte rien.
4. Jours sans navigation selon le rythme, à intervalles réguliers, après une grande étape ou sur un lieu noté ≥ 7, pas avant
   le troisième jour ; avec une destination souhaitée, sur place et non en chemin ; en aller simple, pas avant la première
   grande étape. Sans destination, la seconde moitié d'une boucle revient : chaque mille qui éloigne du retour y coûte trois
   fois (0,36 point), sans plafond, ce qui supprime les rebonds vers le large.
5. Variété : pas deux nuits consécutives sur des lieux de même profil (deux bourgs, deux mouillages sauvages) hors jour de
   repos ; alterner nature et terre selon le style.
6. Avitaillement : table `avitaillement.csv` (34 ports, 215 lignes : supermarché, épicerie, marché, boulangerie, eau, carburant,
   glace, gaz, laverie, livraison à bord, vendeurs en barque, « rien », et le conseil du port). Elle vaut pour l'escale du port
   et ses voisines à moins de 1,5 mille ; hors de la baie du port (règle `MEME_BAIE` du §5.2.8), une voisine n'en garde que les
   vivres, pas l'eau ni le carburant (Friendship Bay n'a pas la barge d'Admiralty Bay). Vivres (0 à 2), eau, carburant : un
   service « non vérifié » s'affiche « à confirmer » et ne compte pas, même pour un simple dépannage ; le conseil du port ne dit
   rien de plus que la table (« à confirmer depuis l'ouragan Beryl » à Clifton et à Petite Martinique). Un port connu par son
   seul nom ne compte pas comme commerces. Sans table : note `avitaillement` du mouillage, services du port. Des commerces tous les 3 jours (famille)
   ou 4 (autres), de l'eau tous les 7 jours : au-delà, 2 points par nuit. Le programme dit « dernières courses avant N nuits »,
   « dernier point d'eau » et les nuits sur les réserves du bord. Aucun lien affilié (D041).
7. Filtres durs par lieu : `statut` interdit ; `tirant_max` et `profondeur` < tirant d'eau + 0,5 m ; `longueur_max` < longueur ;
   nuit = « mouillage de jour » exclu pour la nuit, comme sur sa fiche, sauf au port d'entrée d'un pays « fermé » (aucun autre
   port d'entrée où dormir, parce que le seul roulis les classe « de jour » : Portsmouth en Dominique, Road Bay à Anguilla), pour
   un équipage ni junior ni en famille, avec 1,5 point de moins et une phrase dans la journée ; mouillage réglementé sans note
   ni avis sur la nuit exclu (baie de Pompierre) ; escale sans avis (port de commerce, baie sans note, port sans service connu)
   notée 4,5 au plus, sans points de séjour ; junior : `approche` ∈ {nuit, jour} seulement, `roulis` ∈ {calme, léger} ; famille :
   usage Famille non exclu. La raison d'exclusion est consultable (« tirant d'eau 2,10 m > 1,80 m disponible »).
8. Pause déjeuner : si l'étape du jour est < 3 h et qu'un lieu noté ≥ 7 en « Pause déjeuner » est à < 30 min de la route,
   il devient une halte de 2 h (snorkeling) : le programme a alors matin / après-midi.
9. Niveau de l'itinéraire affiché en en-tête, comme Sunsail : niveau 1 (eaux abritées, étapes ≤ 15 nm, vent 10-20),
   2 (un canal, étapes ≤ 30 nm), 3 (plusieurs canaux ou > 30 nm ou nuit) ; calculé, jamais saisi.
10. Escales classiques : `escales-classiques.csv` dit dans combien de programmes publics du secteur chaque escale sert de nuit
    (Bequia 19 sur 20, Tobago Cays 18, Soufrière et les Pitons 15 dont l'anse des Pitons 11, Salt Whistle Bay 14, Mustique 11,
    Sainte-Anne 11, Rodney Bay 10, Union 8, Cumberland Bay 6, Tyrrel Bay 3) ; une nuit donnée en liste (« Bequia, Mustique,
    Canouan… ») ou au choix (« Cumberland ou Wallilabou ») ne compte pour aucune ; un mouillage que les programmes nomment à
    part a son propre compte, jamais nommé il sort de la table (Anse Chastanet, Saline Bay). Jusqu'à 2 points de plus, en
    proportion, et dans une destination souhaitée 3 de plus à la première nuit (les Tobago Cays dès 9 nuits depuis Le Marin).
    Sans note Portolea, une escale prend la note de son usage « nuit », 5 sinon ; un chantier n'est jamais une escale de croisière.
11. **Une étape a sa page sur le site** (fondateur, 25/11/2026 : « tu ajoutes des étapes qui n'existent pas dans le site, ex :
    Young Island ; tu ne dois pas faire ça ») : le moteur ne reçoit que les escales qui ont une fiche publiée ; un repère ou un
    chantier sans fiche n'est jamais proposé. Les Tobago Cays, Palm Island et Petit-Saint-Vincent, passés en fiches le 25/11,
    redeviennent des étapes ; Young Island attend sa page.

## 6. Algorithme
Distance entre deux escales = plus court chemin dans le graphe de navigation : la côte OSM (zoom 7 partout, zoom 11 autour
des escales) est tramée en cases de 0,18 mille ; les « portes » sont les angles saillants des côtes repoussés de 0,6 mille au
large ; deux points sont reliés quand la ligne droite ne touche aucune case de terre. Le graphe publié ne garde que les arêtes
d'un plus court chemin entre deux escales : les distances entre escales restent exactes. Limites : récifs, hauts-fonds et
tirant d'eau ignorés ; les routes passent à 0,6 mille des pointes (deux anses voisines paraissent 1 à 2 milles plus loin) ;
Grand Cayman, à plus de 130 milles de toute escale, n'est relié à rien. L'exposition d'une arête (part du trajet sans terre
à moins de 10 milles au vent) remplace le type « canal » ou « côte » du §2 : coefficient de mer et courant s'appliquent à
la part exposée, le dévent à la part abritée. Cap et longueur de chaque segment donnent allure et durée (§2) avec le vent du
jour (§3).

**Sous le vent** (fondateur, 25/11/2026 : « aux Antilles, sauf pour aller sur une île au vent, on ne navigue jamais à l'est des
îles, on passe toujours à l'ouest ») : la route d'une étape n'est pas la plus courte mais la moins chère, un mille exposé à la
mer du large comptant 1,5 fois (`REGLES.auVent`). Les distances affichées restent les milles réels de la route choisie. Mesuré
sur les 10 242 étapes de jour possibles du sud des Antilles : aucune ne longe la côte au vent de Saint-Vincent, de Sainte-Lucie,
de la Martinique, de la Dominique ou de la Grenade sans aller vers une escale de ce côté (604 avant) ; une traversée vers une
escale au vent reste directe (les Saintes → Saint-François, 30 milles). Test : `test_routes_sous_le_vent`.

**Trois eaux par arête** (ajout du 25/11, à l'essai des premiers programmes) : exposée à la mer du large (coefficient de mer et courant du §2) ;
déventée, sous le vent d'une terre large de 3 milles au moins sur 10 milles au vent (vent × 0,5, donc moteur le plus souvent) ;
abritée de la mer mais dans le vent, derrière un îlot ou un récif (mer plate, vent entier : les Grenadines se font à la voile).

**Construction** (`itineraire.js`, `programme(demande)`) : recherche en faisceau, jour par jour (12 états gardés par jour, 36
avec une destination souhaitée ; un état par escale, destinations faites et sortie de clearance en poche). Depuis chaque état,
toutes les escales à portée du niveau : filtres de nuit (§5.4.7), étape horodatée (départ,
ponts, durée, formalités, arrivée avant la limite du §4), ou jour sans navigation, ou nuit en mer. Points d'une journée =
note de l'escale pour le style (Portolea score ; usage Famille ; activités pour « sport » ; commerces et ports pour
« culture » ; 5 sans note, 5,5 pour un port) − 5 si déjà visitée − écart au rythme (0,15 à 0,2 point par mille hors de la
fourchette) ± sens de la marche (0,12 point par mille : on s'éloigne la première moitié d'une boucle, jusqu'au rayon de
35 % des milles de la croisière, on revient ensuite, trois fois plus cher dans le mauvais sens) − 2 points par nuit de trop sans
commerces au-delà de 3 ou 4, à chaque nuit (2, 4, 6…), de même au-delà de 7 nuits sans eau. **Retour garanti** :
avant la recherche, un calcul à rebours dit de quelles escales le retour reste possible avec d jours (étapes d'un jour,
bureaux de clearance aux changements de territoire, sortie déjà faite ou non) ; les autres sont écartées. Le même calcul donne
les nuits qu'il faut au moins pour une destination (`nuitsMin`, `destinations()`) : une borne basse, sans les heures des
bureaux ni la durée du jour (la page dit « de justesse » quand elle approche la durée saisie). Sans programme : même recherche
sans la limite des grandes étapes (alerte « programme tendu »), puis faisceau quatre fois plus large ; une destination
toujours manquée (ou aucun programme) : le programme sans elle, qui dit les nuits qu'il faudrait, **essayées pour de bon**
(la même croisière allongée d'une à trois nuits) ; s'il y dort quand même en chemin, elle est atteinte. Puis message d'erreur
qui dit si le retour est hors de portée pour ce niveau. Variantes : la recherche relancée deux fois en évitant les escales déjà
proposées, gardées seulement si elles atteignent les mêmes destinations. `alternatives(demande, programme, jour)` : les autres
escales pour une nuit, chacune recalculée jusqu'au retour avant d'être proposée ; `demande.imposes` : escale imposée une nuit,
jours suivants recalculés. Pause déjeuner, niveau 1 à 3 et alertes (saison cyclonique, vents de Noël, programme
tendu, escales peu documentées) calculés à la fin.

## 7. Données à créer (toutes des tables, jamais du texte libre)
- `bateaux.csv` : plus tard (≈ 80 modèles courants en location, faits de constructeurs) ; au MVP, la table de vitesses du §2 suffit.
- Graphe de navigation `site/contenu/passages.json` (266 Ko, `etl/portes_passage.py`, 100 s) : 4 108 nœuds, 9 719 arêtes avec
  leur part exposée à la mer du large et leur part déventée (0 à 10), et le nœud d'accès de chacune des 740 escales
  (mouillages, ports, chantiers, repères des guides où l'on mouille). À relancer quand le guide gagne des escales : en
  attendant, une escale nouvelle est rattachée au nœud le plus proche. Corrections à la main :
  `data/raw/passages/corrections.csv` (action `porte` ou `mur`, lat, lon, lat2, lon2), à créer au premier cas faux.
  `--cotes` écrit `site/contenu/cotes.json` : 542 contours de terre près des escales, pour les planches de la page (52 Ko servis).
- `data/raw/passages/` : `ponts.csv` et `acces-ponts.csv` (§5.1), `clearance.csv` et `formalites-pays.csv` (§5.2),
  `avitaillement.csv` et `escales-classiques.csv` (§5.4), `climatologie-vent.csv` (§3) ; source et date de vérification dans
  chaque ligne, usage interne.
- Deux JSON servis (`site/itineraire_donnees.py`) : `itineraire.json` (moteur, 535 Ko, 119 Ko compressé) et
  `itineraire-fiches.json` (contenu des étapes, 449 Ko, 111 Ko compressé : nom court, photos créditées, vidéos, accroche, vie à
  terre, activités, à voir, services, critères de nature, rang, avitaillement des ports, accroche et monnaie des îles).
  `site/contenu/itineraire-couvertures.json` : les photos qui montrent l'escale. Le 25/11, les 507 photos des fiches au bon
  cadre ont été jugées à l'œil, en deux lectures indépendantes (note 0 à 3 : 3 fait rêver, 2 montre l'escale, 1 lien faible,
  0 à écarter : animal, avion, portrait, intérieur, carte) ; une photo n'est gardée que si les deux lectures la notent 2 ou 3,
  la mieux notée d'abord (188 photos, 129 escales) ; liste vide : aucune ne la montre. Une escale absente de la table (fiche
  nouvelle) passe par le filtre du cadre et du titre ; faute de photo, la page dessine une planche de carte. Un test vérifie
  que la table ne garde aucune photo retirée de la fiche.
- Attributs de lieu déjà présents à exploiter : `profondeur`, `tirant_max`, `longueur_max`, `approche`, `roulis`, `houle_de`,
  `abri_de`, `clearance`, `avitaillement`, services, `activites`, `statut`, `saison`, `abri_cyclonique`, scores par usage.
- Lever/coucher du soleil : formule (NOAA) en code, pas de table.

## 8. Rendu (page `/fr/itineraires/nouveau/`, cible du bouton de l’accueil et du lien d’en-tête, D020 et D039)
Refait le 25/11/2026 après le rejet de la première page (« nulle », « très pauvre »). Trois maquettes concurrentes (carnet de
voyage, carte vivante, livre de bord) ; retenu : le livre de bord, la planche de carte et la table des journées du carnet, les
îles à portée de la carte vivante. Règles du système de design tenues : pas de dégradé, pas de texte sur une image (pastilles
opaques seulement), une feuille en `surface` qui mord sur la photo, magenta réglementaire pour la seule clearance.
- **Une** : photo plein cadre choisie à la main, feuille avec le titre et le formulaire, quatre idées de croisière en cartes
  photo (un toucher remplit le formulaire et lance le calcul). Programme affiché : la une se retire, la demande tient en une
  ligne (« Le Marin · 14 nuits · Grenadines · catamaran 12,8 m », « Modifier ma demande »).
- **Couverture** : une à trois vues du voyage (destinations souhaitées et escales classiques d'abord), titre (« Cap sur les
  Grenadines »), dates, quatre chiffres (milles, heures de mer, escales, îles), souhaits (avec « Passer à N nuits »), ruban des
  pays avec pavillons et nuits, niveau, bateau, rythme, départs à l'aube.
- **Frise** collante des jours (type, escale, barre longue comme les milles du jour, tampon aux formalités, panier aux
  courses). **Planche du voyage** (côtes, toutes les étapes, jours et îles nommés) dessinée aux dimensions de son cadre ; la
  **carte** interactive la remplace d'office dès 1 100 px (collante, elle suit la lecture, « Dérouler le voyage ») et à la
  demande en dessous (bouton « Carte interactive » : ni bibliothèque ni fond de carte chargés au téléphone sans le vouloir).
  Une seule carte, gardée d'un programme à l'autre. Mention « tracé indicatif ».
- **Le voyage en un coup d'œil** : une ligne par journée, un intertitre par pays avec son pavillon. **Avant de partir** :
  formalités du voyage (passages au bureau, règles par pays, rappel « à vérifier auprès des autorités »), avitaillement (plein
  du départ, commerces en route, nuits sur les réserves), vent de la saison et alertes.
- **Une journée** : la vue (photos créditées de l'escale en galerie quand il y en a plusieurs, les suivantes chargées au
  premier geste ; photo d'une voisine à moins de 2 milles dite comme telle ; sinon planche : côtes, route du jour, noms des
  îles), puis la feuille : date, escale, île et pays, trois chiffres (distance, temps de mer, arrivée),
  chapitre de l'île à la première nuit (pavillon, accroche, nuits sur place), liste d'embarquement, **fil de la journée** heure
  par heure (clearance à sa place, celle d'hier à finir, celle de demain à préparer, ponts, pause déjeuner, coucher du
  soleil), à faire sur place (activités, vie à terre, à voir, atouts de nature, agenda du mois), avitaillement (ce qu'on
  trouve, le conseil du port, « dernières courses avant N nuits », commerces repliés), le mouillage ou le port (résumé,
  amarrage, fond, prix, VHF, « Top mouillage », lien vers la fiche), vidéos (lecteur au clic), calcul replié, « Changer d'escale ».
- Variantes (trois façons de faire ce voyage), rythme en un geste (Détente, Équilibré, Intense), réglage des vitesses, GPX
  des étapes (pas une route), impression ou PDF par le navigateur (feuille `print`). Lien partagé et « Mes itinéraires » : à
  faire (D048 en dépend).
- Poids et accessibilité : les deux JSON (230 Ko compressés) partent au premier geste ou au temps mort qui suit le
  chargement de la page, jamais en économie de données ; un programme calculé s'annonce en une phrase (`role="status"`) ;
  les fiches s'ouvrent dans un nouvel onglet, le programme reste ouvert ; mouvement réduit respecté ; la nuit en mer passe
  en thème Nuit ; le focus suit la vue après un recalcul ; contrôles de 48 px (`--cible-tactile`) ; à l'impression, replis
  ouverts et photos chargées, commandes, vidéos et en-tête masqués.
- Carte : chaque repère reste en position absolue (MapLibre le place) ; une position relative le faisait dériver au zoom
  (vu par le fondateur le 25/11). Test : `test_reperes_de_carte`.
- Saisie et recalcul (revue du 25/11) : port de départ et de retour reconnus sans ambiguïté (« le marin » oui, « Marin » demande
  de choisir dans la liste) ; « les Grenadines », « aux Grenadines », « la Dominique » reconnus ; nuits entières de 1 à 30 ; un
  lien `?depart=/fr/…/` de l'accueil se résout ; « Pas encore de dates » part du mois en cours et la couverture dit que le
  programme est calculé pour un embarquement un samedi (les horaires des bureaux nomment alors le jour) ; un recalcul qui
  échoue (vitesses, rythme, nuits) garde le programme affiché et revient à la demande d'avant ; « Changer d'escale » ne propose
  que des escales que le recalcul accepte ; un souhait manqué propose les nuits vraiment nécessaires.
- Journées : « À terre » a son bloc, « À voir » ne garde que des lieux nommés (ni fait divers ni loueur) ; une escale sans table
  d'avitaillement dit « ni commerce ni eau connus » ; une entrée remise au lendemain dit pourquoi (« bureau fermé à l'heure
  d'arrivée ») ; une nuit au port d'entrée d'un pays fermé le dit (« nuit souvent rouleuse… »).
- Avertissement en pied de page (CLAUDE.md §8). Aucune source citée (D036) : crédits photo seuls, exigés par les licences.

## 9. Décisions du fondateur (25/11/2026)
1. Vitesses prudentes du §2, marge 15 % ; calcul affiché à chaque étape et modifiable par l'utilisateur ; allure selon le vent
   toujours prise en compte pour un voilier.
2. Louvoyage 1,4 mono / 1,7 cata ; moteur sous 4 nd de vitesse voile.
3. Arrivée au plus tard coucher − 60 min (confirmé, loueur), − 90 min (junior, famille, approche balisée) ; départ 8 h 30, 7 h
   au-delà de 5 h d'étape.
4. Navigation de nuit proposée aux experts propriétaires et aux loueurs avec dérogation déclarée, jamais aux autres.
5. Bateau au MVP : type, longueur, tirant d'eau (tirant d'air facultatif) ; liste de modèles ensuite.
6. Rythmes : détente 8-15 nm/jour, 1 jour sans navigation sur 3 ; équilibré 15-25 et 1 sur 5 ; intense 25-40 et aucun.
7. Portes de passage calculées depuis le trait de côte OSM, corrigées à la main.
8. Calcul dans le navigateur (JS, données JSON précalculées, site statique, hors ligne possible).
9. Toute la zone d'emblée (Miami → Venezuela) : là où les fiches sont pauvres, le programme le dit (« peu d'escales
   documentées ici ») plutôt que de l'inventer.
10. Usages Sport et Avitaillement complétés en parallèle ; le style « sport » s'appuie d'abord sur l'attribut `activites`.
11. Compte obligatoire pour créer un itinéraire, connexion à la demande sans perdre la saisie, programme enregistré dans
    « Mes itinéraires » (§0).
12. Retour du fondateur sur la première page (25/11) : « 15 jours du Marin vers les Grenadines donnent le tour de la
    Martinique », « étapes très pauvres », « mise en page nulle ». Corrigé (D049) et **à valider par lui** : confirmé jusqu'à
    60 nm de jour, embarquement à 17 h en location, escales classiques, table d'avitaillement, eau tous les 7 jours, page refaite.

## 9 bis. Ordre de construction proposé
1. **Fait (25/11/2026)** : `etl/portes_passage.py` (trait de côte OSM → graphe de navigation `site/contenu/passages.json`),
   `etl/climatologie_vent.py`, tables de `data/raw/passages/` lues par `site/passages.py` ; 28 tests, dont sept trajets
   connus retrouvés à moins de 15 % (Le Marin → Rodney Bay 24,8 nm, Pointe-à-Pitre → Terre-de-Haut 22,3 nm).
2. **Fait (25/11/2026)** : `site/assets/itineraire.js` (calcul seul, 610 lignes) et `site/itineraire_donnees.py` (un JSON de
   230 Ko : escales, graphe, ponts, clearance, formalités, vent) ; 16 tests par node sur les données réelles
   (`site/tests/test_itineraire.py`). Un programme de 7 nuits sort en 0,1 à 0,4 s. Reste hors du moteur : prévision GFS à
   moins de 7 jours (§3) et vent de plus de 25 nd, jours fériés des bureaux, budget, escales « à passer par ».
3. **Fait (25/11/2026)** : page `/fr/itineraires/nouveau/` (`site/page_itineraire.py`, `site/assets/itineraire-page.js`,
   `itineraire.css`, branchée dans `build.py` et le plan du site) : formulaire à quatre champs puis « Préciser le bateau et
   l'équipage », accès membre à la demande (saisie gardée, calcul relancé au retour ; sans configuration Supabase, calcul
   ouvert et bandeau « site de test »), en-tête du programme, carte du tracé, frise des jours avec « Dérouler », une carte par
   journée avec son calcul, formalités et ponts, « Autres escales possibles » (échange et recalcul de la suite), variantes,
   réglage des vitesses et de la marge, export GPX des étapes. Arrivée depuis l'accueil (`?depart=&arrivee=&mois=`) et depuis
   une fiche (`?arrivee=/fr/…/` : destination à visiter). 7 tests de page. Vérifié à l'écran sur ordinateur et téléphone, en
   démonstration ; le retour d'une vraie connexion reste à essayer par le fondateur.
4. **Fait (25/11/2026, non commité, à valider)** : moteur calé sur vingt programmes réels Martinique-Grenadines (§5.4, §10) :
   14 nuits du Marin donnent 8 nuits aux Grenadines (256 nm), 9 nuits en donnent 3, 7 nuits une seule, et le programme le dit ;
   table d'avitaillement, escales classiques, contenu des étapes, page refaite (§8). 34 tests d'itinéraire, 18 du graphe.
5. Reste à faire : enregistrer le programme dans « Mes itinéraires » (table `itineraires` à créer : schéma à valider), lien
   partagé, profil qui garde les préférences, traduction de la page, prévision à moins de 7 jours. Données à compléter par le
   fondateur : photos des escales phares sans image (Tobago Cays, Soufrière, Rodney Bay, Cumberland Bay), coordonnées de
   Chateaubelair, Pigeon Island, Anse la Raye et Vieux Fort, notes des mouillages qui n'en ont pas, bureaux de clearance de
   Mustique et de Canouan ; anse des Pitons et Grande Anse d'Arlet sont classées « de jour » : le programme n'y dort pas.

## 10. Sources (recherche du 25/11/2026, pour les tables ; jamais citées sur le site)
Vitesses : keelindex.com (médianes ARC), improvesailing.com (tables à 5/6/7 nd Antilles), yachtingworld.com (angles cata),
mby.com et itboat.com (moteur). Loueurs : moorings.com (conditions déc. 2025, itinéraires 7/14 j), sunsail.com (niveaux 1-3,
useful information), directours.com (Dream Yacht, 7 nd, nuit Marin → Bequia), 12knots.com (rendu jour par jour, difficulté).
Jour/nuit : donneesmondiales.com (coucher Fort-de-France). Ponts : yachtingstmaarten.com, thedailyherald.sx, govinfo.gov
(33 CFR 117.261, 2026), noonsite.com et rci.fm (Rivière Salée). Douanes : douane.gouv.fr (points agréés 15/12/2025),
stlucia.org, tourism.gov.vc, noonsite.com, bvinews.com. Saison : aoml.noaa.gov, cruisingworld.com, bwsailing.com,
tobagocays.org, guadeloupe-parcnational.fr. UX : savvy-navvy, getorca.com, predictwind.com, navily.com, wanderlog.com,
komoot.com, nngroup.com.
Calage du 25/11/2026 : vingt programmes publics Le Marin-Grenadines (loueurs, croisières à la cabine, deux journaux de bord
datés) pour les étapes, les heures de départ, les nuits sur place et la pratique de la clearance ; pages de marinas, de
loueurs et d'offices du tourisme pour l'avitaillement de 33 ports. Seuls des faits en sont tirés (noms d'escale comptés,
services, horaires) ; URL et détail dans les colonnes internes des tables.
