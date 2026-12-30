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
place, puis 12 points par nuit qu'on y passe et 10 pour chaque coin nouveau (escale à plus de 1,5 mille des précédentes ; 5 et 3
avant D090, 03/12/2026) : le programme y passe le plus de nuits possible et en fait le tour, le reste n'est que la route pour
y aller et en revenir (Le Marin en quatorze nuits : Bequia, Mustique, Tobago Cays, Mayreau, Palm Island, Petit-Saint-Vincent ou
Union, Canouan). Elle entraîne ses zones liées (les Tobago Cays avec les Grenadines)
et donne le sens de la marche à la place du rayon de demi-tour. Hors de portée, le programme sort quand même avec l'alerte
« souhait non atteint » et dit ce qu'il faudrait (`piste`, fondateur, 26/11) : plus de nuits (`nuitsMin`), sinon un équipage
expert, sinon la navigation de nuit avec ses nuits en mer à l'aller et au retour, chaque piste essayée par un vrai calcul, avec les destinations déjà atteintes
(quatre calculs au plus pour les nuits, partagés entre les destinations manquées ; au-delà, un minimum « au moins ») ;
avec la distance par la mer (`milles`), la page dit pourquoi et relance la demande adaptée d'un geste (§8). Atteinte de justesse
(moins d'une nuit sur quatre sur place), il le dit aussi (« souhait effleuré ») et propose d'allonger. Sous le champ, la page liste les îles à portée du départ
et de la durée saisis (`destinations()`), avec les nuits qu'il faut au moins.
Libellés des destinations (`libelles()`, `trouver()` dans le moteur, testés) : un libellé ne désigne qu'une zone. Deux zones
du même nom : même pays, chacune dit son genre (« Grenade (pays) », « Grenade (île) ») ; pays différents, chacune dit son pays
(« Grenadines (Saint-Vincent-et-les-Grenadines) », « Grenadines (Grenade) ») ; mêmes escales, un seul libellé (« Anguilla »).
Saisi seul, « Grenadines » désigne la zone qui a le plus d'escales, celles de Saint-Vincent. Avant cette règle, le libellé nu
allait aux Grenadines de la Grenade : hors de portée en sept nuits, le programme retombait sur le tour de la Martinique.
Qui choisit « Grenadines » veut les Grenadines (fondateur, 03/12/2026, D090) : « Saint-Vincent-et-les-Grenadines » vaut l'archipel
(`vaut` d'`itineraire_donnees.py`, absent de la liste, saisi il rend les Grenadines), et « Grenadines (Grenade) » entraîne celles
de Saint-Vincent et les Tobago Cays (`LIEES`) : en dix nuits depuis Le Marin, Carriacou est hors de portée, pas les Grenadines.

**Mode expert (dévoilement progressif, un écran de plus)** :
| Champ | Valeurs | Effet |
|---|---|---|
| Bateau | MVP : type (voilier, catamaran, moteur déplacement, moteur rapide), longueur, tirant d'eau, tirant d'air facultatif ; liste de modèles plus tard | vitesse de plan (§2), filtres durs profondeur / longueur / ponts |
| Loué ou à soi | plus de champ (fondateur, 27/11, D070) : bateau loué supposé | embarquement à 17 h (nuit à bord au port, premier appareillage à 10 h après la mise en main), retour à 10 h ; heures modifiables |
| Style (D071) | Découverte & farniente / Escales & terroir / Cap & traversées / Équilibré (défaut) | remplace niveau, équipage, style et rythme (moteur : équipage confirmé) ; chaque style porte son rythme (`REGLES.rythme` : 8-18, 15-28, 25-50, 15-25 milles ; repos 1/3, 1/4, 0, 1/5) et ses points d'escale (`REGLES.styles` : abri, roulis, eau, plage, débarquement pour farniente, port −1 ; commerces et ports pour terroir ; refuge sûr, crique isolée −0,5 pour cap) |
| Mouillages difficiles (D071) | case « J'exclus les mouillages difficiles d'accès », décochée | filtre dur : approche délicate ou technique, souvent rouleur, débarquement difficile (`REGLES.difficile`, notes ≤ 3) |
| Nuit | case « Navigation de nuit autorisée », décochée (D071) | cochée : `nuit = utile` (une étape de nuit quand elle fait gagner une journée, arrivée de jour) et traversées de plusieurs jours ; en location, le contrat du loueur doit l'autoriser |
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
Bateau à moteur (D070) : milles d'une étape de jour, fourchette du rythme et portée × V_moteur / 6,5 (trawler 74 nm, vedette 129,
rapide 150 au plus, `REGLES.etapeMax`, autonomie) ; les heures du niveau restent.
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
   jusque dans le calcul de portée. Le programme dit la distance. 89 bureaux en table, 216 escales desservies, dont 39 pour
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
sortie des îles Vierges américaines, de Porto Rico et des Caïmans. Noonsite réserve ses pages de formalités à ses membres
payants : non consulté.

**Venezuela (26/11/2026).** Un seul bureau, Gran Roque (garde-côtes, immigration, autorité maritime, parc : 3 h, 60 à 180 USD,
séjour de 15 jours), d'après des récits d'équipages de 2018 à 2020 : fiabilité `pratique`, heures inconnues (le moteur suppose
9 h-12 h en semaine, donc une seule formalité par jour), aucune page officielle lue ne dit que Gran Roque est un port d'entrée.
`formalites-pays.csv` gagne la colonne `securite` : pays que les conseils officiels aux voyageurs déconseillent (fiches mises à
jour le 18/11/2026, lues le 26/11 : Los Roques en vigilance renforcée, le reste du pays déconseillé, piraterie autour de Margarita, des Testigos et de
Sucre ; le texte public ne porte ni date ni source). Le programme qui y dort (`deconseilles`) ou dont une étape passe à
moins de 50 milles d'une de ses escales (`longes` : Bonaire, Aruba) porte l'alerte `zone_deconseillee` ; la page la dit en
tête, comme pour la destination demandée et pour la traversée d'une piste.

**Hors des Antilles (D116, 15/12/2026).** 27 pays de plus dans `formalites-pays.csv`, 100 bureaux dans `clearance.csv`, 7
formulaires en ligne, tous lus sur des sites officiels (douanes, capitaineries, gouvernements ; Noonsite est payant).
France, Espagne, Italie et Portugal partagent le `territoire` « UE » : pas de clearance entre eux pour un bateau européen. Le Royaume-Uni
et l'Irlande sont chacun un territoire, sans entrée directe obligatoire (déclaration en ligne). La Réunion et Mayotte sont
des territoires à part, comme les îles françaises des Antilles. Un pays sans ligne recevrait des valeurs prudentes « à
confirmer » (`itineraire_donnees.formalites`) ; un pays sans bureau en table (Espagne, Italie, Portugal, Royaume-Uni) voit
chaque port compter pour port d'entrée, bureau supposé ouvert de 9 h à 12 h en semaine, 2 h de démarches (`DUREE_INCONNUE`),
fiabilité `non_verifie`. Doutes à lever : ports d'entrée espagnols, italiens et portugais ; Port des Galets à La Réunion
(pas une escale du site : on n'y entre pas) ; page de l'Australian Border Force illisible ; délai de sortie de
48 h en Nouvelle-Calédonie ; piraterie de Milne Bay (Papouasie) sans alerte en attendant le fondateur ; à Hawaï, un équipier
sous visa se présente en personne. Saisons cycloniques par zone (`CYCLONES`) : Cap-Vert et Açores de juin à novembre ;
sud-ouest de l'océan Indien et Pacifique sud de novembre à avril ; Sri Lanka et Maldives d'avril à juin et d'octobre à
décembre ; Hawaï de juin à novembre ; aucune en Méditerranée, en Manche, sur les côtes atlantiques d'Europe et du Maroc.
Fuseaux régionaux (`FUSEAUX_ZONES`) : Australie (Perth, Darwin, Sydney, Hobart), Papouasie indonésienne, Hawaï, Canaries,
Açores, Madère. Hors des Antilles, le moteur n'ajoute ni le courant d'ouest ni l'accélération des canaux (propres à
l'alizé des Antilles), et un port sans table d'avitaillement compte comme point d'eau.

### 5.3 Navigation de nuit
- Loueur sans dérogation : interdite du coucher au lever (Moorings, Sunsail, loueurs locaux via assurance) ; le programme ne
  propose jamais d'étape dont l'arrivée dépasse la limite du §4.
- Expert propriétaire, ou dérogation : étape de nuit proposée seulement si elle fait gagner une journée (distance 60-130 nm,
  ex. Le Marin → Bequia 90 nm), départ entre 15 h et 17 h pour arriver au lever du jour, jamais d'arrivée entre nuit noire et
  lever ; mouillage d'arrivée à approche « facile » (note 8 ou plus) ou port, toujours de jour ; jamais contre une nuit
  imposée. Elle est badgée « nuit en mer » et suivie d'une journée de repos.
- « Je veux une nuit en mer » : la place dès que le programme compte ≥ 5 nuits, de préférence au portant ou au travers.
- **Skipper professionnel** (`demande.skipper`, fondateur, 26/11) : niveau expert et nuit permise, bateau loué compris.
- **Traversée de plusieurs jours** (fondateur, 26/11 : Le Marin → Los Roques, 372 milles en ligne droite, fait en quinze
  jours aller et retour) : seulement vers une destination souhaitée dont le port d'entrée le plus proche est à plus de
  130 milles (`lointain`, jugé sur ce port et non sur la première escale), quand la nuit est permise et que le bateau n'est
  pas une vedette (autonomie) ; d'une étape de jour à 700 milles sans escale, tirée droit par les arêtes du large du graphe
  (§7). Départ à 8 h (10 h le lendemain de l'embarquement ; pour une seule nuit, réglé pour arriver avec le jour), sortie du
  pays avant d'appareiller, atterrissage de jour, soleil haut (lever + 2 h 30) devant un mouillage dont l'approche n'est pas
  notée facile, entrée à l'arrivée, nuit et repos sur place. Fiches : la journée de départ (`nuit_en_mer`, `nuitsEnMer`,
  `jArrivee`), une journée `en_mer` par jour entier au large, puis `repos` (`apresNuitEnMer`). Elle part du port de départ
  ou d'un port d'entrée proche ; le retour se fait de même, dès qu'une destination est vue, avec **un jour de marge** avant
  la restitution (fenêtre météo) ; **deux nuits au moins sur place** avant de repartir pour plusieurs jours ; quatre
  traversées au plus. Une destination lointaine sans autre escale à voir (Gran Roque ; Kralendijk et sa marina, même baie) :
  les jours de repos y sont acquis. La sortie ne se fait jamais pendant l'entrée du même jour (`finEntree`), et une entrée
  remise au dernier matin doit finir avant l'heure de restitution. Relu le 26/11 par un jury de cinq lectures (code, moteur,
  impression, textes, skipper) : Los Roques en quinze nuits = trois nuits de mer, cinq nuits sur place, quatre nuits de mer.
  Limite connue : une destination entre une étape de jour et 130 milles (îles Vierges depuis Saint-Martin, 77 milles) reste
  hors de portée, la nuit en mer simple ne servant qu'une fois par croisière.

### 5.4 Règles de composition d'un programme
1. Première étape ≤ 3 h (prise en main), sauf s'il faut déjà faire route vers une destination souhaitée. À bord après 15 h sur
   un bateau loué (le cas courant : 17 h ; c'est aussi l'heure par défaut, 9 h sur son propre bateau) : nuit à bord au port,
   journée « Embarquement » (avitaillement, liste de départ), premier appareillage à 10 h le lendemain, après la mise en main,
   et ce jour-là 5 h 15 de mer au plus, même en route vers une destination.
2. Dernière nuit à ≤ 2 h du port de retour (4 h quand la restitution est l'après-midi) ; arrivée une heure avant l'heure de
   restitution (défaut 10 h), le temps du plein et de l'état des lieux. Une famille passe le dernier soir au mouillage voisin
   de la base (Sainte-Anne pour Le Marin), pas à la base ni dans sa baie : 4 points de moins sinon (`dernierSoir`, D068).
3. Une « grande étape » (> 25 nm) par tranche de 7 jours pour détente/équilibré, deux pour intense, pas deux de suite : au-delà
   elle coûte 4 points, sans être interdite ; en route vers une destination souhaitée ou sur le retour, elle ne coûte rien.
4. Jours sans navigation selon le rythme, à intervalles réguliers, après une grande étape ou sur un lieu noté ≥ 7, pas avant
   le troisième jour ; avec une destination souhaitée, sur place et non en chemin ; en aller simple, pas avant la première
   grande étape. Sans destination, la seconde moitié d'une boucle revient : chaque mille qui éloigne du retour y coûte trois
   fois (0,36 point), sans plafond, ce qui supprime les rebonds vers le large.
5. Variété : pas deux nuits consécutives sur des lieux de même profil (deux bourgs, deux mouillages sauvages) hors jour de
   repos ; alterner nature et terre selon le style.
6. Avitaillement : table `avitaillement.csv` (34 ports, 259 lignes : supermarché, épicerie, marché, boulangerie, eau, carburant,
   glace, gaz, laverie, livraison à bord, drive, vendeurs en barque, « rien », et le conseil du port). Elle vaut pour l'escale du port
   et ses voisines à moins de 1,5 mille ; hors de la baie du port (règle `MEME_BAIE` du §5.2.8), une voisine n'en garde que les
   vivres, pas l'eau ni le carburant (Friendship Bay n'a pas la barge d'Admiralty Bay). Vivres (0 à 2), eau, carburant : un
   service « non vérifié » s'affiche « à confirmer » et ne compte pas, même pour un simple dépannage ; le conseil du port ne dit
   rien de plus que la table (« à confirmer depuis l'ouragan Beryl » à Clifton et à Petite Martinique). Un port connu par son
   seul nom ne compte pas comme commerces. Sans table : note `avitaillement` du mouillage, services du port. Des commerces tous les 3 jours (famille)
   ou 4 (autres), de l'eau tous les 7 jours : au-delà, 2 points par nuit. Le programme dit « dernières courses avant N nuits »,
   « dernier point d'eau » et les nuits sur les réserves du bord ; les nuits en mer comptent (douze nuits séparent deux pleins
   vers Los Roques en quinze nuits, avec l'alerte `eau_a_prevoir`). Aucun lien affilié (D041).
7. Filtres durs par lieu : `statut` interdit ; `tirant_max` et `profondeur` < tirant d'eau + 0,5 m ; `longueur_max` < longueur ;
   nuit = « mouillage de jour » exclu pour la nuit, comme sur sa fiche, sauf dans un pays « fermé » (aucun port d'entrée où
   dormir, parce que le seul roulis les classe « de jour » : la Dominique, Anguilla) : là, un équipage ni junior ni en famille
   dort au port d'entrée (Portsmouth, Road Bay) et dans les autres mouillages que le seul roulis classe « de jour » (Mahaut,
   Dublanc ; pas Roseau, que le guide dit de jour, ni une réserve à bouées de jour comme Champagne Beach), avec 1,5 point de
   moins et une phrase dans la journée — sans eux, le retour de la Dominique ne tient pas dans la journée ; hors du port
   d'entrée, une seule de ces nuits par programme, celle qu'il faut pour rentrer ; escale connue de la seule carte OSM (chantier,
   shipchandler, terminal de paquebots, bouée sans nom) exclue pour la nuit, qu'elle ait une page ou non ; mouillage réglementé
   sans note ni avis sur la nuit exclu (baie de Pompierre) ; escale sans avis sur la nuit (port de commerce ou de pêche sans
   note ni service, même avec un bureau de douane ; mouillage sans avis de nuit, même noté : La Cherry ; sauf une escale des
   programmes réels, Canouan) notée 2 au plus, sans
   points de séjour : on y passe s'il le faut (à 4,5, Grand'Rivière ou le port de Basse-Terre servaient de nuit sans nécessité) ;
   junior : `approche` ∈ {nuit, jour, balise} (délicate et technique exclues, D067 ; le roulis, affaire de confort et non d'expérience, n'exclut pas : il pèse
   dans la note, fondateur 26/11) ; famille :
   usage Famille non exclu. La raison d'exclusion est consultable (« tirant d'eau 2,10 m > 1,80 m disponible »).
8. Pause déjeuner : si l'étape du jour est < 3 h et qu'un lieu noté ≥ 7 en « Pause déjeuner » est à < 30 min de la route,
   il devient une halte de 2 h (snorkeling) : le programme a alors matin / après-midi.
9. Niveau de l'itinéraire affiché en en-tête, comme Sunsail : niveau 1 (eaux abritées, étapes ≤ 15 nm, vent 10-20),
   2 (un canal, étapes ≤ 30 nm), 3 (plusieurs canaux ou > 30 nm ou nuit) ; calculé, jamais saisi.
10. Escales classiques : `escales-classiques.csv` dit dans combien de programmes publics du secteur chaque escale sert de nuit
    (22 programmes depuis le 27/11, avec 12knots et GlobeSailor donnés par le fondateur : Bequia 21, Tobago Cays 20, Soufrière et
    les Pitons 16 dont l'anse des Pitons 12, Salt Whistle Bay 15, Mustique 12, Sainte-Anne 12, Rodney Bay 11, Union 8, Cumberland
    Bay 7, Tyrrel Bay 3) ; une nuit donnée en liste (« Bequia, Mustique,
    Canouan… ») ou au choix (« Cumberland ou Wallilabou ») ne compte pour aucune ; un mouillage que les programmes nomment à
    part a son propre compte, jamais nommé il sort de la table (Anse Chastanet, Saline Bay). Jusqu'à 2 points de plus, en
    proportion, et dans une destination souhaitée 5 de plus à la première nuit (`classiqueVoeu`, 3 avant le 27/11 : en dix nuits
    de janvier depuis Le Marin, une troisième nuit à Bequia passait avant les Tobago Cays ; elles y sont depuis, au prix d'une
    nuit à Kingstown pour la sortie de clearance).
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
avec une destination souhaitée ; un état par escale, destinations faites et sortie de clearance en poche). Sans destination,
une seconde recherche de 24 états garde aussi un second chemin par escale quand il n'a pas fait les mêmes escales (il en garde
de bonnes pour la suite) ; son programme est retenu s'il vaut au moins un point de plus que le programme et les variantes de la
première ; sa coupe garde aussi jusqu'à 8 états par pays, car une branche partie à l'étranger paie tôt ses clearances et ses
ports d'entrée (sans ce quota, Le Marin à 12 nuits restait en Martinique). Sans elle, une croisière plus longue restait parfois
au pays quand une plus courte en sortait (Le Marin à 10 et 11 nuits, Nelson's Dockyard de 8 à 10 nuits, selon l'état des
fiches). Avant que le score ne compte frontières et près, elle
trouvait, au-delà de 13 nuits, des points que les skippers jugeaient mal placés (Tobago Cays laissées pour Canouan, crochets
par la Grenade) ; depuis, ils la préfèrent à toutes les durées (18 programmes sur 31, 6 contre). Une passe « une nuit à la
fois » sur le programme montré a été essayée et écartée : plus de points, mais moins de nuits aux Tobago Cays et plus de nuits
au port. Depuis chaque état,
toutes les escales à portée du niveau : filtres de nuit (§5.4.7), étape horodatée (départ,
ponts, durée, formalités, arrivée avant la limite du §4), ou jour sans navigation, ou nuit en mer. Points d'une journée =
note de l'escale pour le style (Portolea score ; usage Famille ; activités pour « sport » ; commerces et ports pour
« culture » ; 5 sans note, 5,5 pour un port ; ramenée vers 5 en proportion quand moins des trois quarts de ses critères
sont connus, `connue` ; ± 0,25 par point de paysage au-dessus ou au-dessous de 6, `paysage` ; + 2 × part des vingt programmes réels qui y dorment, une seule fois : pas à un
retour) − 5 si déjà visitée, ou si une escale faite est à moins de 1,2 mille (même baie : Admiralty Bay, lagon de Simpson Bay,
English Harbour et Falmouth ; sauf le premier jour, et la dernière nuit au mouillage voisin de la base) − 1 par journée de
plus de 8 heures (trois font un programme tendu) − 0,5 à chaque frontière passée (sortie et entrée), 3 de plus le matin du retour (`frontiereRetour` : la
clearance avant de rendre le bateau) − 3 pour un crochet
(une seule nuit dans un pays, puis retour au pays d'avant : deux clearances pour une nuit) − 5 au troisième séjour dans un
même pays (l'aller et le retour en font deux, retour du dernier matin compris ; au-delà, deux clearances de plus) − 0,6 par
heure de mer au près ou en louvoyage ; une seconde nuit sur place vaut + 5 × la part des programmes réels qui y passent deux
nuits (`deux_nuits` d'`escales-classiques.csv` : Bequia 7 sur 20, Tobago Cays 4, Rodney Bay 2 ; à la part des escales,
Bequia prenait quatre nuits et plus dans 44 croisières sur 327, aucune dans les programmes réels) − écart au rythme (0,15 à 0,2 point par mille hors de la
fourchette) ± sens de la marche (0,12 point par mille : on s'éloigne la première moitié d'une boucle, jusqu'au rayon de
35 % des milles de la croisière, on revient ensuite, trois fois plus cher dans le mauvais sens) − 2 points par nuit de trop sans
commerces au-delà de 3 ou 4, à chaque nuit (2, 4, 6…), de même au-delà de 7 nuits sans eau. Frontières, près et coins
phares calés sur 327 croisières le 26/11/2026, jugées par des skippers : plus chers (2 points la frontière, 0,8 l'heure au
près), ils faisaient hésiter le moteur à sortir du pays (Antigua seule de 14 à 21 nuits) ou le laissaient au port (Montserrat,
Little Bay cinq nuits). **Retour garanti** :
avant la recherche, un calcul à rebours dit de quelles escales le retour reste possible avec d jours (étapes d'un jour,
bureaux de clearance aux changements de territoire, sortie déjà faite ou non) ; les autres sont écartées. Le même calcul donne
les nuits qu'il faut au moins pour une destination (`nuitsMin`, `destinations()`) : une borne basse, sans les heures des
bureaux ni la durée du jour (la page dit « de justesse » quand elle approche la durée saisie). Sans programme : même recherche
sans la limite des grandes étapes (alerte « programme tendu »), puis faisceau quatre fois plus large ; une destination
toujours manquée (ou aucun programme) : le programme sans elle, qui dit les nuits qu'il faudrait, **essayées pour de bon**
(la même croisière allongée d'une à trois nuits) ; s'il y dort quand même en chemin, elle est atteinte. Hors de portée même
avec plus de nuits : `piste` refait le compte avec un équipage expert, puis avec la navigation de nuit (`programme(…,
{besoin})`), et vérifie de même la première durée qui l'atteint. Les programmes finis sont rangés par destinations atteintes
avant le score, et le faisceau garde six états par jeu de destinations faites (`faisceauFaits`). Puis message d'erreur
qui dit si le retour est hors de portée pour ce niveau. Sans programme du tout, `pisteRetour` essaie la navigation de nuit avec les mêmes nuits, puis deux et quatre nuits de plus (trois calculs au plus), et la page propose le premier qui tient d'un geste (D070). Variantes : la recherche relancée deux fois en évitant les escales déjà
proposées, gardées seulement si elles atteignent les mêmes destinations. `alternatives(demande, programme, jour)` : les autres
escales pour une nuit, chacune recalculée jusqu'au retour avant d'être proposée ; `demande.imposes` : escale imposée une nuit,
jours suivants recalculés. Pause déjeuner, niveau 1 à 3 et alertes (saison cyclonique, vents de Noël, programme
tendu, escales peu documentées) calculés à la fin.

## 7. Données à créer (toutes des tables, jamais du texte libre)
- `bateaux.csv` : plus tard (≈ 80 modèles courants en location, faits de constructeurs) ; au MVP, la table de vitesses du §2 suffit.
- Graphe de navigation `site/contenu/passages.json` (298 Ko, `etl/portes_passage.py`, 111 s) : 4 359 nœuds, 11 407 arêtes avec
  leur part exposée à la mer du large et leur part déventée (0 à 10), et le nœud d'accès de chacune des 740 escales
  (mouillages, ports, chantiers, repères des guides où l'on mouille). À relancer quand le guide gagne des escales : en
  attendant, une escale nouvelle est rattachée au nœud le plus proche. Corrections à la main :
  `data/raw/passages/corrections.csv` (action `porte` ou `mur`, lat, lon, lat2, lon2), à créer au premier cas faux.
  `--cotes` écrit `site/contenu/cotes.json` : 542 contours de terre près des escales, pour les planches de la page (52 Ko servis).
  **Cinq bassins (D116)** : `--bassin mediterranee|atlantique|ocean-indien|pacifique` écrit `passages-<bassin>.json` sur
  l'emprise du fond de carte du bassin (2 à 4 minutes chacun, 19 à 43 Ko) ; `itineraire_donnees.graphe_monde()` les met
  bout à bout avec les Antilles. Le Pacifique garde des longitudes continues de 110 à 215 (Fidji, Tonga, Samoa de part et
  d'autre de 180°) ; `soleil()` les ramène dans −180..180. Deux portes à la main dans `corrections.csv` (pointe de la
  Revellata, baie d'Andratx). Sans accès à moins de 3 milles : Brisbane, Sydney, Vale de Cavaleiros ; Hawaï reste à part du Pacifique.
  `--cotes` couvre tous les bassins (1 189 contours, 141 Ko servis).
  **Arêtes du large** (26/11, `au_large`) : au-delà du dernier palier (130 milles) et jusqu'à 700 milles, entre les sorties
  vers le large des lieux (une par case d'un quart de degré) et la porte la plus aiguë de chaque degré, quand la ligne droite
  ne touche aucune terre ; ajoutées après les raccords, elles ne peuvent que raccourcir (vérifié sur les 546 121 paires de
  lieux : aucune distance plus longue ; sous 130 milles, des écarts de 0,06 mille au plus, autour de Privateer Bay, escale
  ajoutée le même jour). Sans elles, une route de plusieurs jours
  suivait les îles de 130 en 130 milles : Le Marin → Gran Roque, 456 milles par Los Testigos, La Blanquilla et La Orchila ;
  379 avec elles (1 175 arêtes du large).
- `data/raw/passages/` : `ponts.csv` et `acces-ponts.csv` (§5.1), `clearance.csv` et `formalites-pays.csv` (§5.2),
  `avitaillement.csv` et `escales-classiques.csv` (§5.4), `climatologie-vent.csv` (§3) ; source et date de vérification dans
  chaque ligne, usage interne. `avitaillement.csv` (fondateur, 26/11) : types `livraison` (courses apportées au bateau ou au
  quai) et `drive` (commandées en ligne, retirées au magasin) dans 23 des 34 ports, avec ce qu'il faut en savoir (`note`, publique :
  délai, minimum, lieu de remise) et l'adresse où commander (`site`, le site du service lui-même, servie sans « https:// »
  comme la page du crédit d'une photo ; lien simple, sans affiliation, D041).
- Deux JSON servis (`site/itineraire_donnees.py`) : `itineraire.json` (moteur, 589 Ko, 131 Ko compressé) et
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
- **Une** (refaite le 29/12, D147) : la feuille avec le titre et le formulaire en tête du premier écran. Ordinateur : les
  idées de croisière en cartes photo à sa droite (un toucher remplit le formulaire et lance la demande), les quatre atouts
  dessous sur toute la largeur ; la photo de une n'y est ni montrée ni téléchargée. Six idées en vue, le monde entier d'un
  coup d'œil (`EN_VUE`, choisies à la main, une par bassin au moins, chacune avec la photo d'une escale de son programme) ;
  les autres dans le volet replié de leur bassin, sans redite. Téléphone : la photo choisie à la main en bandeau, la feuille, les idées, les
  atouts. Programme affiché : la une se retire, la couverture porte la demande.
- **En tête** (fondateur, 26/11 : « je demande Los Roques, on me répond Martinique et Sainte-Lucie ») : une destination
  manquée a son panneau avant la couverture (annoncé, et qui reçoit le focus) : distance de la traversée, raison (nuits,
  niveau au-dessus, navigation de nuit ; ou escale « de jour », pays sans port d'entrée connu, vedette sans autonomie),
  boutons qui relancent la demande adaptée (`data-adapter` : nuits, skipper, confirmé ou expert, nuit), réserve de sécurité,
  zone déconseillée de la destination et des eaux longées ; un sourire quand il faudrait tenir plus que la vitesse du bateau
  jour et nuit (maxi-trimaran au-delà de 14 nœuds, fusée au-delà de 45). Puis les réserves du programme (`reservesDe`) :
  pays déconseillé où l'on dort ou que l'on longe, traversées sans escale, heures de moteur d'un retour au vent, saison
  cyclonique ; en location, l'accord écrit du loueur est dit nécessaire, skipper ou non.
- **Couverture** : une à trois vues du voyage (destinations souhaitées et escales classiques d'abord), titre (« Cap sur les
  Grenadines »), dates, la demande (`demandeDite` : ce que le titre et les dates ne disent pas, « Catamaran 13 m, avec
  skipper professionnel », puis les pastilles Style, Vitesse et « Modifier ma demande », seul endroit où la changer ; sur le
  papier, une ligne de texte), quatre chiffres (milles, heures de mer, escales, îles), « Enregistrer / Envoyer », « Imprimer
  ou PDF » et GPX (à côté du titre à l'ordinateur, sous les chiffres au téléphone ; redits en bas de page), souhaits atteints
  (avec « Passer à N nuits »), ruban des pays avec pavillons et nuits (et les nuits en mer), niveau, nuits en mer, départs à
  l'aube. Plus de barre de demande au-dessus du programme (29/12 : elle redisait départ, nuits et destination).
- **Frise** des jours (type, escale, barre longue comme les milles du jour, tampon aux formalités, panier aux courses) :
  collée en haut de l'écran pendant la lecture des journées seulement (29/12 ; sous la couverture, elle doublait le coup
  d'œil). **Planche du voyage** (côtes, toutes les étapes, jours et îles nommés) dessinée aux dimensions de son cadre ; la
  **carte** interactive la remplace d'office dès 1 100 px (collante, elle suit la lecture, « Dérouler le voyage ») et à la
  demande en dessous (bouton « Carte interactive » : ni bibliothèque ni fond de carte chargés au téléphone sans le vouloir).
  Une seule carte, gardée d'un programme à l'autre. Mention « tracé indicatif ». **Le bateau** de la demande y figure, vu de
  dessus (catamaran, monocoque ou moteur), l'étrave dans le sens de la route : il se pose à l'escale du jour montré, et
  « Dérouler le voyage » lui fait parcourir chaque étape (durée selon les milles ; sans animation : un jour toutes les deux
  secondes) ; les jours déjà faits passent en trait plein.
- **Le voyage en un coup d'œil** : sous les onglets des variantes (programme conseillé, puis une ou deux variantes dites par
  leurs escales propres), une ligne par journée, un intertitre par pays avec son pavillon. **Avant de partir** :
  formalités du voyage (passages au bureau, règles par pays, rappel « à vérifier auprès des autorités »), avitaillement (plein
  du départ, commerces en route, nuits sur les réserves), vent de la saison et alertes.
- **Une journée** : la vue (photos créditées de l'escale en galerie quand il y en a plusieurs, les suivantes chargées au
  premier geste ; photo d'une voisine à moins de 2 milles dite comme telle ; sinon planche : côtes, route du jour, noms des
  îles), puis la feuille : date, escale, île et pays, trois chiffres (distance, temps de mer, arrivée),
  chapitre de l'île à la première nuit (pavillon, accroche, nuits sur place), liste d'embarquement, **clearance du jour**
  (fondateur, 26/11 : où elle se fait, quand, en combien de temps, ce qu'il faut savoir ; bloc au magenta réglementaire,
  tampon sur la frise le jour où l'on va au bureau, y compris pour une sortie faite la veille ; un bureau aux heures
  inconnues n'est pas dit fermé : « présentez-vous dès l'arrivée »), **fil de la journée** heure par heure (clearance à sa place, celle d'hier
  à finir, celle de demain à préparer, ponts, pause déjeuner, coucher du soleil), à faire sur place (activités, vie à terre, à voir, atouts de nature, agenda du mois), avitaillement (ce qu'on
  trouve, le conseil du port, « dernières courses avant N nuits », commerces repliés), le mouillage ou le port (résumé,
  amarrage, fond, prix, VHF, « Top mouillage », lien vers la fiche), vidéos (lecteur au clic), calcul replié, « Changer d'escale ».
- **Traversée** : la journée de départ (« Cap sur Gran Roque », route entière, arrivée « le jour 5 »), une journée par jour
  au large (parcouru le soir, reste, bateau posé sur la route), puis l'**atterrissage** (« Arrivée à Gran Roque »), où se
  disent l'heure d'arrivée et l'entrée dans le pays ; « Changer d'escale » n'y est pas proposé (il rejouerait la route).
- **Avitaillement livré** : « Courses sur commande » dans « Avant de partir » (service, délai, ce qu'il faut savoir,
  lien « Voir le site »), rappel à l'embarquement, une ligne par service dans les commerces de chaque port.
- Variantes (onglets au-dessus du coup d'œil), rythme en un geste (Détente, Équilibré, Intense), réglage des vitesses, GPX
  des étapes (pas une route).
- **Papier et PDF** (fondateur, 26/11 : « pas de bonne qualité, soucis de pagination ») : la feuille `print` fait un livret.
  Avant : chaque journée tenue d'un seul tenant (demi-pages vides, titres et photos seuls en bas de page) et, dans Chrome,
  tout le document réduit aux deux tiers dès qu'une journée avait une galerie (les crédits des photos suivantes, rangés hors
  de la page, l'élargissaient) : 19 pages illisibles pour 7 nuits. Après : 19 pages à l'échelle 1. Colonnes et grilles
  deviennent des blocs qui se suivent, les `gap` des marges ; un bloc, une ligne de liste, une photo ne se coupent pas ; la
  photo d'un jour garde son titre sous elle et un titre de rubrique sa suite (boîte qui descend sous eux : `break-after` ne
  tient ni dans Chrome entre une image et une feuille, ni dans Safari) ; la carte du voyage (planche) remplace la carte
  interactive ; fonds teintés gardés ; commerces d'un port dits une fois, calcul des étapes replié, journées en mer en clair ;
  ni vignettes de vidéo ni photos cachées chargées pour imprimer. Essayé dans Chrome et dans WebKit (Safari, iPhone).
  Les réserves du programme (zone déconseillée, traversées) suivent aussi l'itinéraire envoyé (`reserves` de la copie
  publique, page de partage D048).
- Poids et accessibilité : les deux JSON (230 Ko compressés) partent au premier geste ou au temps mort qui suit le
  chargement de la page, jamais en économie de données ; un programme calculé s'annonce en une phrase (`role="status"`) ;
  les fiches s'ouvrent dans un nouvel onglet, le programme reste ouvert ; mouvement réduit respecté ; la nuit en mer
  et les journées au large passent en thème Nuit ; le focus suit la vue après un recalcul ; contrôles de 48 px
  (`--cible-tactile`).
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

## 11. Avis des membres et recalage (D065, schéma validé par le fondateur le 26/11/2026)
- **Page** : à la fin du programme, « Votre avis sur ce programme » (`blocAvis` de `itineraire-page.js`) : cinq étoiles de mer,
  puis, facultatifs, huit raisons à cocher, les jours concernés (J1 · escale…) et un mot de 500 caractères. Envoi par l'API REST
  de Supabase dans `itineraire_retours` (`db/migrations/012_retours_itineraires.sql`). Un visiteur est invité à se connecter
  (saisie gardée, calcul relancé au retour) ; sans Supabase (site de test) le bloc le dit. Après l'envoi, « Merci » ; un autre
  programme (escale changée, variante, rythme) se note à nouveau. Jamais imprimé.
- **Ce qui part** : la note, les raisons, les jours, le mot, la demande, un résumé du programme (par jour : départ, arrivée,
  escale de nuit, milles, heures, formalités) et les gestes de la session : escales changées par « Autres escales possibles »
  (jour, avant, après), variante choisie, rythme de départ s'il a changé, itinéraire enregistré ou envoyé. Rien d'autre sur le membre.
- **Raisons et réglage visé** (codes identiques dans la page et dans `etl/retours_itineraires.py`, `RAISONS`) :
  `etapes_longues` → `REGLES.niveau`, `rythme.*.nm`, `grande`, `traversee` ; `etapes_courtes` → `rythme.*.nm`, `saut`, `etapeMin` ;
  `escale_decevante` → critères de la fiche, `inconnue`, `sansAvis`, `paysage` ; `escale_manquante` → `escales-classiques.csv`,
  `classique`, `classiqueVoeu` ; `trop_sur_place` → `classiqueRepos`, `repos`, `sejour`, `deja` ; `pas_assez_sur_place` →
  `rythme.*.repos`, `repos`, `sejour` ; `formalites` → `clearance.csv`, `formalites-pays.csv`, `frontiere`, `crochet`,
  `frontiereRetour` ; `horaires` → `depart`, `departTot`, `margeNuit`, `priseEnMain`, `margeRetour`.
- **Lecture** : `python3 etl/retours_itineraires.py [--depuis AAAA-MM-JJ]` (clé `PORTOLEA_SUPABASE_SERVICE` dans `.env`, posée par
  le fondateur) écrit `data/review/retours-itineraires.csv` : une ligne par port de départ, tranche de durée, niveau, escale et
  échange d'escale ; retours, membres, note moyenne, notes de 1 ou 2, raisons comptées (pour une escale : seulement celles des
  retours qui ont coché son jour), jours signalés, fois remplacée et par quoi, milles et heures médians des étapes signalées
  trop longues, `piste` (réglage de la raison la plus citée), `fiable` (5 retours de 3 membres au moins). Le détail par retour,
  avec les commentaires, va dans `data/review/retours-itineraires-detail.csv`, hors Git. `--fichier` lit des retours d'essai.
- **Recalage** : un constat ne change rien tout seul. Le fondateur lit le CSV (et les commentaires), décide ; le réglage est
  modifié dans `REGLES` ou dans une table `data/raw/passages/*.csv`, rejoué sur les demandes gardées des retours mal notés, daté
  ici et dans `docs/DECISIONS.md`. Le passage suivant se lit avec `--depuis` la date du recalage.

## 12. Croisières de référence et formulaire en six étapes (D147, 29/12/2026, validé par le fondateur le 30/12)
- **Pourquoi** : au Marin, le fondateur n'a pas retrouvé les programmes des croisières à la cabine (Catlante 8 et 11 jours,
  Kazaden) : ils appareillent le soir de l'embarquement avec un skipper professionnel et dorment en mer vers Bequia, ce que le
  profil « location sans skipper » interdisait ; la case « nuit » ne jouait pas le premier soir ; la dernière nuit tombait en
  rade du Marin, Sainte-Anne étant bloquée par une entrée « le lendemain » (bureau aux heures inconnues).
- **Table** `data/raw/passages/croisieres-reference.csv` (une ligne par programme public : `id, operateur, url, genre, depart,
  retour, nuits, skipper (pro|non), nuit_en_mer, escales` (clés du moteur, `MER`, `?`), `escales_texte, bassin, releve_le,
  notes` ; lignes `ecarte-<site>` pour les sources refusées). `site/passages.croisieres_reference()` la lit, `itineraire_donnees`
  la passe au moteur (`D.refs`, escales hors du guide → `null`, `id` remplacé par un code neutre, `passages.code_reference` :
  l'identifiant de la ligne porte le nom de l'opérateur et les données du moteur sont publiques). Contrôle :
  `site/tests/test_croisieres_reference.py`.
  Les programmes ne sont jamais nommés sur le site (§10) ; seules les escales comptent.
- **Moteur** (`itineraire.js`) : `demande.barre` ∈ `pro | debutant | cotier | large` fixe skipper, niveau, nuit en mer et
  équipage (`BARRE`). La réponse est consommée à l'entrée de `programme()` (`barre: null`) : les essais dérivés d'une
  demande (pistes « navigation de nuit » ou « skipper professionnel ») changent ces champs un à un ; sans cela Los Roques
  restait hors de portée sans le geste « Autoriser la navigation de nuit » (corrigé le 29/12). La référence retenue : même départ et retour (ou même baie), nuits à ± 1, même cadre (skipper pro ou
  non), destinations souhaitées couvertes ; entre plusieurs, la même durée d'abord, puis la plus représentative (ses nuits
  se retrouvent le plus, au même rang, chez les autres de sa durée), puis le plus d'escales connues (30/12 : avec vingt
  programmes, le seul des sept de sept nuits à dormir à quai le premier soir était suivi parce qu'il nomme toutes ses
  escales, 3 nuits communes sur 7). Elle guide le faisceau
  (`REGLES.reference` : 10 points la nuit à l'escale de la référence, 5 dans la même baie, l'état qui la suit est toujours
  gardé). Skipper pro : appareillage dans l'heure le soir de l'embarquement (étape ≥ 25 nm, atterrissage au jour, sortie
  faite dans la journée), nuit qui ne compte pas comme « branche en mer » dans le faisceau. Pays où l'on déclare en ligne
  (`entree_directe = non` dans `formalites-pays.csv`, `D.formalites[p].ed = 0`) : la dernière nuit, l'entrée se vise au port
  de retour le matin de la restitution (`quand: 'retour'`) : Sainte-Anne redevient la dernière nuit. Le programme porte
  `reference: { id, nuits, suivies, ecarts: [{ j, lieu, mer, notre, code, detail }] }`, codes `nuit` (elle dort en mer),
  `inconnue` (escale hors du guide), `ferme` (refus de nuit, detail), `jour` (nous dormons en mer), `heures`, `houle`,
  `evenement` (la journée vaut par un événement, `fiche.fete`), `choix`. Pas encore de raison « sargasses » ni « météo du
  moment » : le moteur n'a que les moyennes de saison (§5).
- **Page** (refaite le 29/12 après l'essai du fondateur : trop de questions d'un bloc, libellés obscurs) : la case « nuit »,
  skipper, niveau, équipage et rythme disparaissent. Six étapes courtes, une seule ouverte, dans l'ordre départ, dates,
  destination, bateau, skipper, style (`_etape`, `data-etape`, classes `i-jalon`) : le voyage d'abord, ce qui change peu
  ensuite. Une étape passée se replie en une ligne (sa réponse) avec un crayon ; un seul pied (message d'erreur,
  « Continuer » puis « Créer mon itinéraire ») que le script déplace dans l'étape ouverte (`ouvrirEtape`, `continuer`).
  Choix en cartes à picto (`_choix`). *Quel bateau* : catamaran, monocoque, bateau à moteur (et sa vitesse), longueur en
  pieds et mètres, tirant d'eau estimé d'après coque et longueur (`TIRANTS`, recalculé à chaque changement, corrigeable),
  « peut s'échouer » ; on ne demande pas si le bateau est loué (`d.loue = true`, décision du 27/11). Membre d'une entreprise
  (30/12, essai du fondateur sur dev) : le menu « Bateau de la flotte » de `itineraire-envoi.js` se pose en tête de cette étape
  (événement `portolea:flotte`), sur le bateau gardé, sinon le premier ; sa fiche répond pour la coque, la longueur et le tirant
  d'eau, ces questions se cachent (`suivreFlotte`) et ce que la fiche n'a pas se demande, la longueur depuis la tranche par
  défaut ; « Autre bateau » rend les questions. Le calcul lit la longueur exacte de la fiche (`bateauLu`) : parti avant
  l'arrivée de la flotte, il est refait quand elle arrive. Une demande qui attendait le retour de la connexion garde le bateau
  décrit (`flotteArrive`). L'appareil ne garde que le choix fait dans le menu : un bateau décrit à la main sans la liste sous
  les yeux (hors session, flotte pas encore validée) vaut pour la demande en cours (`bateauSaisi`, `'decrit'`).
  *Qui est le skipper* :
  un professionnel (`pro`) ou « moi ou un équipier » (`cotier` ; `large` seulement après le geste « Autoriser la navigation de nuit »
  du programme, `nuitEnMer`). *Quel style* : les quatre styles D071, une ligne chacun. Les heures sont sous « Préciser les
  heures » dans l'étape des dates, « J'exclus les mouillages difficiles » dans celle du style. Bateau, skipper et style sont
  gardés sur l'appareil (`localStorage` `portolea.itineraire.profil`, `v: 2` ; pas de colonne en base) : au retour, seules
  départ, dates et destination s'ouvrent. Mesure : `itineraire_etape` (`etape`) à chaque étape passée.
  Le moteur rend toujours `programme.reference` (nuits suivies, écarts codés) ; la page ne l'affiche plus (fondateur, 29/12 :
  trop long, mal placé, « personne ne va le lire »).
- **Compte après les questions** (fondateur, 29/12 au soir) : plus de mur à l'entrée. Sans session, « Créer mon itinéraire »
  (`soumettre` → `demanderCompte`) remplace le formulaire par le bloc de connexion : titre, demande en une ligne (`enBref`),
  boutons des fournisseurs, « Modifier ma demande ». La demande attend dans l'onglet (`portolea.itineraire` et `.lancer` en
  `sessionStorage`) ; au retour du fournisseur, « Calcul du programme… » tient la place du formulaire, puis le programme
  (membre) ou la fenêtre de bienvenue, qui relance le calcul (nouveau membre). Refus ou annulation : le bloc revient avec le
  message. Mesure : `itineraire_connexion_demandee` (désormais après les questions), `itineraire_connexion_refusee`.
- **Résultat allégé** (fondateur, 29/12 au soir) : voir §8 (la couverture seule porteuse de la demande et des réglages,
  actions à côté du titre, variantes en onglets, frise pendant la lecture) ; idées de croisière à côté du formulaire.
- **Tests** : `test_croisieres_de_reference_skipper_pro` (7 nuits → catlante-grenadines-8j, 10 → 11j, ≥ 5 et ≥ 8 nuits
  suivies, ≤ 2 écarts, nuit en mer le premier soir, Bequia, Tobago Cays, Sainte-Anne, entrée « retour ») ;
  `test_formulaire_rapide_et_expert` refait ; `test_demande_sur_la_couverture` ; `test_parcours_en_etapes` (tirant d'eau par coque, « Continuer » qui contrôle
  l'étape, profil gardé, mesure) ; `test_piste_de_nuit_avec_la_reponse_du_skipper` ; `test_parcours_compte` :
  `test_compte_apres_les_questions`, `test_aiguillage_vers_le_programme` (visiteur, membre, nouveau membre, session expirée,
  refus) ; `test_page_du_resultat_allegee`, `test_variantes_en_onglets`.
