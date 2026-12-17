# Pages de destination et « Préparer sa croisière » : proposition SEO (17/12/2026)

Demande du fondateur (17/12) : « Préparer ma croisière » ne parle que des Antilles. Faut-il une page par zone, voire par île ?
Validé par le fondateur le 17/12/2026 (D124, toutes les propositions ; page à cases : `data/review/pages-destination.html`).

## 1. L'existant
- `/fr/preparer-sa-croisiere/` (D060, adresse traduite D108) : un guide écrit pour les Antilles. On y trouve la saison, les zones à éviter, les formalités de 11 pays, les redevances et les monnaies. `page_zone.py` y lit les formalités des pays. Les quatre tuiles « Avant de partir » de l'accueil pointent vers ses ancres.
- **Les pages de pays et d'île traitent déjà la préparation.** Exemple : `/fr/grenade/` et `/fr/grenade/carriacou/` donnent les meilleurs spots, une carte d'identité (pavillon, monnaie, électricité), « Arriver par la mer » (clearance, port d'entrée, VHF), « Quand venir » (calendrier des cyclones, des alizés et des fêtes) et des vidéos. Leur titre, en revanche, est « Mouillages de la Grenade ».
- 5 bassins (D109, D114) : `/fr/<bassin>/` (annuaire des destinations), `/fr/<bassin>/mouillages/`, `/fr/<bassin>/ports/`, `/fr/<bassin>/carte/`. Les zones suivent la hiérarchie pays → région/archipel → île (`zones-points.csv`). Les pays OSM de D122 n'ont pas encore de régions.
- 23 idées de croisière (D116 ; 4 aux Antilles) sont rangées par bassin. Elles n'existent qu'en cartes sur la page du générateur et n'ont pas de page à elles.
- **Défaut trouvé au passage** : en production, le sitemap liste deux fois `/fr/france/`, `/fr/espagne/`, `/fr/maroc/` et `/fr/etats-unis/` (pays présents dans deux bassins, D114). La page France n'a pas de bloc « Quand venir ». Ce défaut est hors de ce lot et sera corrigé à part.

## 2. Ce que les gens tapent (Planificateur Google Ads, 17/12/2026, recherches mensuelles)
Les lieux sont FR : France ; EN : États-Unis, Royaume-Uni, Canada et Australie ; DE : Allemagne, Autriche et Suisse ; ES : Espagne et Mexique ; PL : Pologne. « — » veut dire aucune recherche mesurable.

| Famille de requêtes | Volumes relevés |
|---|---|
| **Nom du lieu seul** | bequia 10k–100k (EN), 100–1k (FR) ; tobago cays 1k–10k (EN, FR) ; saint vincent et les grenadines 1k–10k (FR) |
| **« naviguer à {pays / région} »** | sailing croatia 10k–100k ; sailing bvi, sailing caribbean, sailing turkey, sailing whitsundays 1k–10k ; sailing grenadines, grenada, st lucia, antigua, bahamas, exumas, greece, ionian, mallorca, sardinia, sicily, canary islands, azores, seychelles, thailand, phuket, french polynesia, tahiti, fiji, san blas, maldives, mediterranean 100–1k · segeln kroatien 1k–10k ; segeln karibik, griechenland, kykladen, mallorca, korsika, türkei, kanaren, seychellen, mittelmeer 100–1k · rejs po karaibach 1k–10k ; rejs chorwacja, czarter jachtu grecja, rejs sardynia, rejs wyspy kanaryjskie 100–1k · navegar menorca 100–1k, le reste de l'espagnol à 10–100 ou — |
| **« croisière en voilier {lieu} » (FR)** | croisière grenadines, croisière voilier méditerranée, croisière voilier bretagne 100–1k ; croisière voilier antilles, martinique, guadeloupe, corse, croatie, grèce, cyclades 10–100 |
| **Location** | location voilier martinique, corse, croatie 100–1k : c'est une intention d'achat, à laisser à l'affiliation |
| **Saison** | best time to sail caribbean 100–1k ; best time to sail croatia / greece 10–100 ; meilleure saison voile antilles, beste Reisezeit segeln …, mejor época…, najlepszy czas na rejs… : — |
| **Itinéraire** | bvi sailing itinerary 100–1k ; grenadines / croatia sailing itinerary 10–100 ; itinéraire voilier antilles, Segeltörn Route, ruta velero, trasa rejsu : — à 10–100 |
| **Formalités** | bahamas cruising permit 100–1k ; clearance martinique / guadeloupe / sainte lucie 10–100 ; clearance grenade, grenada clearance, st lucia clearance, einklarieren grenada, odprawa jachtu : — |
| **« Préparer / guide »** | préparer sa croisière, préparer croisière antilles : — ; guide nautique antilles / corse / croatie, bvi cruising guide, revierführer kroatien 10–100 |

**Lecture.** Personne ne tape « préparer sa croisière {lieu} ». Le volume est sur le **nom du lieu** et sur **« sailing / segeln / rejs / croisière voilier » + pays ou région de navigation**, dans toutes les langues. Saison, itinéraire et formalités sont des requêtes de longue traîne (10–1k). Une page qui gagne sur « sailing grenadines » les capte aussi, si elle répond à ces questions. L'espagnol est faible partout, l'allemand et le polonais suivent l'anglais en plus petit.

## 3. Les concurrents (recherche du 17/12, moteur non localisé, ordre approximatif)
- **Le niveau qui gagne est la région de navigation** : Grenadines, BVI, Cyclades, Ionienne, Whitsundays. Le pays ne gagne que lorsqu'il forme à lui seul un bassin de croisière (Croatie, Seychelles, Polynésie). Le niveau bassin (« Caraïbes ») ne sert qu'aux requêtes de saison. Les formalités se cherchent par pays (Noonsite), les mouillages par lieu.
- **Qui se classe** : loueurs (Moorings et Sunsail : une page par base, des pages d'itinéraire de 7 / 10 / 14 jours balisées `TouristTrip`, des « useful information » avec `FAQPage`), places de marché (Click&Boat, Borrowaboat : « X sailing guide »), médias (Culture Trip, Figaro Nautisme), noforeignland (pays → sous-zones → lieux) et sailingissues.com (itinéraires chiffrés jour / port / milles, sans balisage).
- **Les trous** : aucun ne met sur la même page des formalités datées et sourcées, un itinéraire chiffré, des mouillages notés et reliés à leur fiche, et une carte. Les Grenadines, partagées entre deux pays, sont toujours coupées par base de location. Les montants sont souvent périmés (kunas chez yachting.com). En FR, DE et PL, les résultats sont pauvres (médias, annonces), et c'est là que l'ouverture est la plus grande.

## 4. Principe proposé : une seule page par lieu, et la bonne
1. **Pas de page « préparer » par île ni par pays.** Elle répéterait la page de l'île (clearance, saison), ferait concurrence à cette page sur les mêmes requêtes et multiplierait par 5 langues des pages quasi identiques, exactement ce que Google sanctionne (`docs/SEO.md`, scaled content abuse). C'est la page du pays ou de l'île qui **devient** le guide « naviguer à X ».
2. **Un nouveau niveau, la région de navigation**, seulement là où elle ne coïncide pas déjà avec une page : une zone à cheval sur deux pays (Grenadines, Îles Vierges), ou une région qu'aucune de nos zones ne porte encore (Cyclades, Ioniennes, Îles de la Société).
3. **Une page « Préparer sa croisière » par bassin** : saison et phénomènes (cyclones, meltem, mousson), formalités comparées des pays, redevances et monnaies. C'est elle qui vise « sailing caribbean », « best time to sail… » et « rejs po karaibach ».
4. **Une page par itinéraire type**, que le générateur sait déjà calculer.

## 5. Les niveaux et leurs adresses

| Niveau | Exemple FR → EN | Requêtes visées | Combien |
|---|---|---|---|
| Accueil « préparer » (monde) | `/fr/preparer-sa-croisiere/` → `/en/plan-your-cruise/` (adresse inchangée) | navigation du site ; liste de contrôle commune à tous les bassins | 1 |
| Bassin « préparer » | `/fr/antilles/preparer-sa-croisiere/` → `/en/caribbean/plan-your-cruise/` | sailing caribbean, best time to sail caribbean, segeln karibik, rejs po karaibach, croisière voilier méditerranée | 5 (un par bassin publié) |
| Région de navigation (nouvelle) | `/fr/antilles/grenadines/` → `/en/caribbean/grenadines/` | sailing grenadines, croisière grenadines, sailing bvi, sailing cyclades | ≈ 12 pour commencer (§ 9) |
| Pays, région ou île existants (enrichis) | `/fr/grenade/carriacou/` (inchangé) | sailing grenada, carriacou, bequia, tobago cays, segeln kroatien | tous ceux qui ont des escales |
| Itinéraire type (nouvelle) | `/fr/itineraires/grenadines-7-nuits-depuis-le-marin/` → `/en/itineraries/…` | bvi sailing itinerary, grenadines sailing itinerary | une par idée de croisière dont toutes les étapes ont une fiche |

- Le texte Antilles actuel déménage vers `/fr/antilles/preparer-sa-croisiere/`. Ses ancres (`#formalites`…) suivent, et les tuiles de l'accueil y pointeront (fichier de l'accueil : à faire avec la session qui s'en occupe). L'adresse `/fr/preparer-sa-croisiere/` reste et devient le choix du bassin, plus la liste commune (papiers du bord, pavillon Q, assurance, VHF, sécurité). Pas de 301 : l'adresse ne change pas de sujet, elle s'élargit.
- La région de navigation vit sous le bassin : elle franchit les frontières et ne peut donc pas vivre sous un pays. Le segment de bassin est déjà traduit (`i18n.SEGMENTS`). Une région qui existe déjà comme zone (Exumas, Abacos, San Blas, Corse, Baléares, Canaries) garde sa page de zone ; on ne la double pas.
- Les fiches, les pays et les îles gardent leur adresse (D003, D114).

## 6. Les blocs, niveau par niveau
Un bloc n'apparaît que si sa donnée existe : jamais de titre vide ni de « bientôt ».

| Bloc | Bassin « préparer » | Région de navigation | Pays / île | Itinéraire type |
|---|---|---|---|---|
| Réponse en une phrase (saison, abri, formalité clé) | oui | oui | oui (chapeau) | oui |
| Saison et météo : calendrier, cyclones, meltem, mousson, vents dominants (rose ICOADS déjà calculée, D116) | détaillé | résumé + lien | « Quand venir » (existe) | mois conseillés |
| Formalités : port d'entrée, permis, coût, date du relevé, source | comparatif par pays | pays traversés, lien vers chacun | « Arriver par la mer » (existe) | passages de frontière |
| Mouillages phares (classement, repères D112) | 3 par région | 8 à 12, liés aux fiches | « Les meilleurs spots » (existe) | étapes |
| Itinéraires types (cartes vers les pages d'itinéraire) | par région | oui | **nouveau** : ceux qui passent par l'île | — |
| Distances et carte (tracé 2D, milles) | carte du bassin | carte des escales | carte de zone (existe) | **tracé, milles par étape** |
| Budget : permis, bouées, parcs, redevances, monnaie | tableau comparatif | oui | **nouveau**, tiré des faits chiffrés des fiches | total indicatif des droits |
| Sécurité et zones à éviter (France Diplomatie, D064) | oui | oui | si avis | si avis |
| Questions fréquentes visibles | 6 à 8 | 4 à 6 | **nouveau**, 3 à 5 | — |
| Bouton « Créer mon itinéraire ici » (générateur prérempli) | oui | oui | oui | « Personnaliser » |

Les textes sont rédigés à partir des faits structurés et des sources officielles, jamais à partir des concurrents. Ils passent le contrôle de similarité avant publication (CLAUDE.md §6). Chaque montant porte sa date et sa source.

## 7. Titres par langue (gabarit par langue, pas traduction libre)
Le titre commence par le lieu, puis le verbe que les gens tapent dans chaque langue :
- FR : « Grenadines en voilier : mouillages, formalités et saison » (aujourd'hui « Mouillages de la Grenade »).
- EN : « Sailing the Grenadines: anchorages, clearance and best season ».
- DE : « Segeln Grenadinen: Ankerplätze, Einklarieren, Reisezeit ».
- ES : « Navegar en las Granadinas: fondeaderos, trámites y temporada ».
- PL : « Rejs Grenadyny: kotwicowiska, odprawa, sezon ».

La traduction automatique (D043) ne produirait pas ces tournures à coup sûr : un gabarit de titre par langue, contrôlé par code, s'applique aux pages de pays, d'île, de région et de bassin (`i18n.titre_court` reste la limite de 60 caractères). Le H1 garde une phrase naturelle.

## 8. Données structurées et maillage
- **schema.org** :
  - pays, île et région : `TouristDestination` (geo, `containedInPlace`, `includesAttraction` vers les fiches phares), `ItemList` des mouillages, `FAQPage`, `BreadcrumbList` ;
  - bassin « préparer » : `Article` (éditeur Portolea, `dateModified` = date affichée), `FAQPage`, `ItemList` des régions ;
  - itinéraire : `TouristTrip` (`itinerary` = `ItemList` de `Place` reliées aux fiches, `touristType` « sailing »).
  
  Aucune note agrégée n'est inventée.
- **Maillage**, du plus petit au plus grand :
  - fiche → île → région de navigation → bassin « préparer » ;
  - fiche et île → « Itinéraires qui passent ici » ;
  - région → îles, fiches phares, itinéraires, formalités de chaque pays (ancre) ;
  - bassin « préparer » → régions et pays ;
  - générateur → pages d'itinéraire ;
  - les tuiles « Avant de partir » de l'accueil → bassin « préparer ».
  
  Le fil d'Ariane reste celui de l'adresse (pays) ; la région apparaît en lien « Dans la région : Grenadines ».

## 9. Régions de navigation candidates (à cocher par le fondateur)
Elles sont retenues quand une requête « sailing / segeln / rejs {région} » a du volume et que la région n'a pas encore de page.
- Antilles : **Grenadines** (Saint-Vincent + Grenade), **Îles Vierges** (BVI, USVI et Culebra/Vieques). Exumas, Abacos et San Blas existent déjà comme zones.
- Méditerranée : **Cyclades**, **Îles Ioniennes**, **Dalmatie** (si la Croatie en a besoin au-delà de sa page pays), **Îles Éoliennes**, **Côte lycienne**.
- Atlantique : Bretagne sud, Galice (déjà dans les idées de croisière), à confirmer selon les données.
- Océan Indien : **Mer d'Andaman** (Phuket, Langkawi : Thaïlande + Malaisie).
- Pacifique : **Whitsundays** (1k–10k), **Îles de la Société**, **Îles Fidji occidentales** (Mamanuca, Yasawa), **Vava'u**.

Les Seychelles, la Croatie, Maurice, la Martinique et la Corse restent des pages de pays, de région ou d'île : elles sont déjà au bon niveau.

## 10. Règle contre les pages vides
- **Région de navigation** : construite seulement si elle réunit au moins 10 escales publiées dont 5 avec faits vérifiés, la saison sourcée, les formalités de chaque pays couvert, au moins un itinéraire type et un texte d'introduction relu. Sinon, elle n'existe pas (ni page, ni lien).
- **Bassin « préparer »** : publié quand la saison est écrite et que les formalités couvrent au moins 80 % des pays du bassin qui ont des escales. Sinon `noindex, follow` et hors du sitemap, comme les zones vides (D084).
- **Itinéraire type** : toutes ses étapes ont une fiche (règle « pas d'étape sans page »), au moins 3 nuits, un tracé calculé.
- **Pays et île** : la règle actuelle reste (sans escale ni texte → `noindex`). Les nouveaux blocs se montrent seulement avec leurs données.
- **Contrôle automatique après chaque construction** : la part de texte propre à la page (hors gabarit) est mesurée. Sous un seuil (par exemple 150 mots propres), la page passe en `noindex`, et la liste sort dans le rapport de construction.
- **Langues** : la règle D043 reste (une page n'est publiée dans une langue que traduite).

## 11. Ordre des lots proposé (après validation)
1. Pages « préparer » par bassin, plus l'accueil « préparer » monde. Le texte Antilles déménage, les 4 autres textes sont écrits à partir des sources officielles et des données D116.
2. Titres par langue et nouveaux blocs des pays et îles (itinéraires, budget, questions fréquentes), plus `TouristDestination`.
3. Une page par idée de croisière (`TouristTrip`), reliée depuis les îles et le générateur.
4. Régions de navigation : un fichier de données par région (noms en 5 langues, zones ou emprise), puis les pages, en commençant par Grenadines et Îles Vierges.
5. Mesure : Search Console à 8 semaines (impressions par gabarit de page, requêtes « sailing … »), puis on ajuste la liste des régions.

Chaque lot passe sur dev, puis attend le oui du fondateur avant la production.
