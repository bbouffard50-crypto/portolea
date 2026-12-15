# Sortir des Caraïbes : analyse d'impacts (14/12/2026)

Sources lues : le dossier du fondateur `~/Desktop/sortie septeo/portolea/` (fichiers produits avec Gemini), l'audit `docs/AUDIT-2026-12.md`, D100 à D105, le code du site, de l'itinéraire et du cinéma 3D.

## 1. Verdict

**Oui, on peut y aller, mais pas d'un coup et pas avec ces fichiers mis en ligne tels quels.**
- Le socle est prêt à moitié. Le « bassin » est déjà une donnée (D101), les lieux ont un identifiant stable (D103), le site se construit sur disque (D105), et l'URL `/fr/<bassin>/<pays>/…` accueille un second bassin sans rien casser.
- Ce qui manque est précis : construire **plusieurs bassins dans le même site** (aujourd'hui la carte, la recherche et l'itinéraire ne connaissent que le bassin courant) et sortir de quelques réglages propres aux Caraïbes (saison cyclonique, alizés, marées, emprises codées).
- Les fichiers Gemini sont une bonne **liste de départ**, pas une source publiable. Ce sont des réponses d'IA sans source citée : 9 sont coupées en cours de route, certains doublonnent, et le « confidence_score » est une note que l'IA se donne à elle-même. Elles passent d'abord par une vérification automatique contre OpenStreetMap (§3.1).
- Recommandation : un **second bassin pilote, la Méditerranée occidentale française** (Corse + Provence-Côte d'Azur : 39 lieux déjà au format Portolea, même langue, même droit, euro). Ensuite Italie et Espagne, puis Grèce et Croatie. Atlantique Europe, Polynésie et Asie viennent plus tard.

## 2. Ce que contient le dossier

| Fichier(s) | Zone | Lieux | Format | État |
|---|---|---|---|---|
| `portolea_corse_complet.json` | Corse | 29 | **Format Portolea** (champs du référentiel, textes FR) | lisible, coordonnées déclarées « ok » |
| `portolea_mediterranee_extension-v2.json` | Côte d'Azur, Sardaigne, Baléares, Sicile/Éoliennes, Grèce, Croatie, Catalogne/Valence | 45 | **Format Portolea** | lisible ; v1 et `corse`/`corse_aligne` sont d'anciennes versions |
| 21 `gemini-code-*.json`, `italie.json`, `turquie.json` | Grèce (Cyclades, Dodécanèse, Sporades, Saronique, Ioniennes, Péloponnèse, Crète), Croatie, Monténégro, Italie, Malte, Espagne, Tunisie-Maroc, Turquie, Europe Atlantique, Polynésie, mer d'Andaman | ≈ 200 | GeoJSON en anglais, autre schéma (`wind_protection`, `services`…) | **9 fichiers tronqués** (Cyclades, petites Cyclades, Dodécanèse, Saronique, Crète, Italie bis, Polynésie, Andaman), 21 paires de points à moins de 300 m |
| `portolea-fiches-2026-12-13.json` | Caraïbes | 1 105 | export de l'admin | ce sont **nos** fiches actuelles (servies de modèle à Gemini), rien de nouveau |

En tout, environ **230 lieux uniques hors Caraïbes**, 5 à 12 par sous-zone. À comparer : 1 105 lieux aux Caraïbes. Une zone avec 6 lieux ne fait pas une page crédible : il faut compléter par OpenStreetMap (`etl/escales_osm.py` le fait déjà par région).

Contrôle par échantillon contre OpenStreetMap (18 points tirés au hasard) : voir §6.

## 3. Impacts, chantier par chantier

Effort : S = une session, M = 2 à 4, L = plus.

### 3.1 Données (le vrai chantier)
- **Import** : un convertisseur GeoJSON Gemini → format Portolea (code, pas d'IA), qui récupère aussi ce qu'il peut des 9 fichiers coupés. Les fichiers déjà au format Portolea passent par l'import JSON de l'admin. **S**
- **Vérification** : chaque point est comparé aux mouillages, ports et marinas d'OpenStreetMap. À moins de 300 m d'un objet du même nom, il passe en « vérifiée ». Sinon il entre en brouillon « à vérifier », non publié. Les doublons entre fichiers sont fusionnés. **S**
- **Compléter** : `escales_osm.py` et `georef_osm.py` tournent sur les nouvelles régions, puis `completer_web.py` / prompts Gemini (`docs/PROMPTS-GEMINI.md`, à « dé-antilliser » : « expert des Antilles » en dur) pour remplir les faits. **M**
- **Emprises codées en dur** encore restantes : `etl/portes_passage.py`, `etl/meteo.py`, `etl/climatologie_vent.py`, `etl/escales_osm.py` (régions), `etl/fond_carte.py` (zones). Elles doivent venir du bassin. **S**
- **Référentiel** : les champs restent bons (le format Portolea de Corse le prouve). Il manque l'amarrage « à l'italienne / pendille avec pendille-mère » (existe), la **posidonie** (interdiction de mouiller : France, Baléares, Corse), les **taxes de croisière** (TEPAI grecque, vignette croate) et la marée (Atlantique). La clearance ne joue qu'hors Schengen (Turquie, Monténégro, Tunisie, Maroc). **M**
- **Avis des concurrents (D028)** : la collecte était unique, au lancement. Pour un nouveau bassin, le score part des faits seuls, sauf si tu décides une seconde collecte : c'est ta décision (même risque que D028).

### 3.2 Page d'accueil
Aujourd'hui elle est construite pour **un** bassin : héros « Caraïbes », 8 destinations (`destinations_accueil`), exemples de recherche, « de Miami au Venezuela ». À faire :
- une accueil **monde** : choix du bassin (Caraïbes, Méditerranée…), destinations par bassin, illustrations par bassin (`etl/illustrations.py`) ;
- les pages de bassin (`/fr/antilles/`, `/fr/mediterranee/`) gardent l'accueil actuel ;
- la nav et le pied se génèrent déjà depuis la liste des bassins (D101). **M**

### 3.3 Page Carte
`carte-zones.js` est écrit pour l'arc antillais (départ sur la Jamaïque sur mobile, écartement des noms « arc serré des Petites Antilles ») et le fond `antilles.pmtiles` couvre 9-28° N / 86-58° O. À faire : une vue monde (fond zooms 0-5) qui mène aux bassins, puis la carte actuelle par bassin. **M**

### 3.4 Fonds de carte et hébergement
393 Mo de fonds PMTiles pour les seules Caraïbes, servis par Cloudflare Pages, qui refuse les fichiers de plus de 25 Mio et plafonne à 20 000 fichiers par déploiement. La Méditerranée doublera ce volume. Il faut donc passer les archives sur **Cloudflare R2** : gratuit jusqu'à 10 Go, et c'était déjà prévu (D010, audit §5.6). **S à M**

### 3.5 Recherche
`recherche.json` est chargé en entier côté client et ne couvre que le bassin courant. Il faut un index par bassin, découpé ; le lecteur de coordonnées suppose « nord / ouest » quand il n'y a pas de signe (`recherche.js:249`, faux en Méditerranée orientale où la longitude est est). **S**

### 3.6 Itinéraire (moteur)
C'est là que les hypothèses caribéennes sont les plus nombreuses :
- **Carte de routage** (où le bateau peut passer) tirée d'`antilles.pmtiles` sur une emprise fixe (`portes_passage.py:28`) → une par bassin. **M**
- **Vent sans prévision** : climatologie ICOADS sur le cadre caribéen seul. La donnée est mondiale, il suffit de l'élargir ; en revanche, ce que le moteur en dit (« alizé d'est-nord-est ») ne vaut plus. Méditerranée : meltem, mistral, bora, sirocco, coups de vent courts. **M**
- **Saisons** : la saison cyclonique « juin-novembre » est codée en dur (`itineraire.js:1370`, `itineraire-page.js:1304`), comme les « vents de Noël » et la houle de nord. Ces règles doivent dépendre du bassin : rien en Méditerranée, novembre-avril en Polynésie, mousson en Andaman. **S**
- **Marées et courants** : aujourd'hui ignorés (marnage faible aux Caraïbes, nul en Méditerranée). C'est **bloquant pour l'Atlantique Europe** (Bretagne, Manche : courants de 5 nd, ports à seuil). Raison de plus pour ne pas ouvrir ce bassin en premier. **L**
- Bonnes nouvelles : soleil et fuseaux horaires se calculent déjà par position, et le modèle de vitesse est général (sauf le bonus « canal entre deux îles, alizé renforcé »).

### 3.7 Cinéma 3D
- **Relief et profondeurs** : tuiles Terrarium d'AWS, **mondiales et gratuites**. `etl/relief.py` les prend autour des escales : il suffit de le relancer par bassin (≈ 315 Mo et 15 min pour les Caraïbes). Le lissage « bancs des Bahamas au nord de 20° N » est un réglage propre aux Caraïbes et doit devenir une option du bassin. **S**
- **Couleur de la mer** : réglée sur le turquoise des hauts-fonds tropicaux (`mer.js`). Pour la Méditerranée il faut un bleu profond, et un vert-gris pour l'Atlantique : une palette par bassin. **S**
- **Ciel** : latitude par défaut 14° et dérive des nuages « de l'alizé » ; il faut passer la vraie latitude et le vrai vent. **S**
- Moteur 3D, bateau, sillage : rien à changer. **Vérification** : capture headless d'un itinéraire en Corse, aux Cyclades et en Croatie (outil déjà prêt : mémoire « headless WebGL capture »).

### 3.8 Météo, sargasses, fréquentation
- Météo (`etl/meteo.py`) : grilles NOAA (vagues WW3, vent GFS) **mondiales**, mais la requête porte sur le cadre caribéen. Il suffit de passer l'emprise du bassin. **S**
- Sargasses : n'ont de sens que dans l'Atlantique tropical. Il faut les masquer ailleurs (règle par bassin). **S**
- Fréquentation AIS : aisstream est mondial, l'emprise est déjà en paramètre. Rien à faire.

### 3.9 Traduction et langues
- Les langues du site (fr, en, de, es, pl) suffisent pour démarrer : ce sont les clientèles de la Méditerranée. **L'italien** est la prochaine langue logique. Les noms de zones viennent de Wikidata, déjà en `it`.
- Le coût reste nul : `claude -p` Haiku sur l'abonnement. Il faut seulement du temps machine (≈ 230 fiches × 4 langues) et respecter « un seul traducteur à la fois ».
- Textes à généraliser : « des Antilles », « trou à cyclone », exemples de recherche. Ils sont déjà dans le bassin (D101), il suffit d'en écrire la version Méditerranée.
- Il faut ajouter la langue dans la base : `CHECK (langue IN ('fr','en','de','es','pl'))` (migration 006 et itinéraires), donc une migration. Pour le grec et le turc, il manquera les polices grecques (audit §5.8). **S par langue**

### 3.10 Photos (gratuites)
- **Wikimedia Commons** marche déjà dans le monde entier (`etl/photos_candidats.py` : photos géolocalisées près de l'escale, licences CC0 / CC BY / CC BY-SA, validées par toi). La Méditerranée y est bien mieux couverte que les Caraïbes. Il suffit de lancer le script sur le nouveau bassin, puis de passer à ta page de validation.
- Pour l'accueil, deux sources : tes photos ou des illustrations IA (`etl/illustrations.py`, Gemini).
- Exclues : photos de Navily, des guides et des sites de marinas (droit d'auteur).

### 3.11 Vidéos
- On **ne télécharge pas** de vidéos : les republier serait illégal. On intègre des vidéos YouTube, ce que les conditions de YouTube autorisent, et c'est déjà en place (`etl/videos.py` + tes tâches planifiées « vidéos agent quotidien » et « zones vides »).
- La limite est le quota gratuit de 10 000 unités par jour, soit environ 95 escales par jour. 230 nouvelles escales prennent donc 3 jours. Les tâches existantes s'en chargent si on leur donne la liste du nouveau bassin. Rien à coder, juste la validation par toi.

### 3.12 Textes rédigés (îles, zones, fiches)
- Les textes de Gemini (`texte_mouillage`, `description` de Corse) sont de la prose d'IA sans source. Le risque : qu'elle **reprenne de près un guide nautique** (Imray, Heikell, Navily). Le contrôle de similarité exigé par CLAUDE.md §6 est à faire avant publication. Ensuite, réécriture par `reecrire_textes.py` / `rediger_iles.py`.
- Mesure du 26/11 : 6 à 8 % de faits faux dans les textes d'agents. Il faut le même échantillon de relecture humaine pour la Méditerranée.

### 3.13 Base Supabase
- Langues figées (voir 3.9) et `type_hors_mvp`, qui refuse les types hors mouillage, port et plongée : à revoir seulement si de nouveaux types arrivent.
- La table `lieux` (D103) est mondiale : rien à changer. **S**

### 3.14 SEO, marque, campagne
- URL `/fr/mediterranee/france/corse/…` : rien à casser, les sitemaps sont déjà découpés. Hreflang : rien à changer.
- L'accroche « Portolea Caraïbes » devient « Portolea Méditerranée » sur les pages du bassin.
- La campagne e-mail (loueurs, agences) se refait par bassin : les cibles méditerranéennes sont les grosses flottes (Croatie, Grèce). C'est ton travail de prospection, l'outil existe.

### 3.15 Concurrence
La Méditerranée est le **terrain de Navily**, qui y est né et y est le plus fort, alors que les Caraïbes étaient leur côté faible. Il faut y arriver avec ce qu'ils n'ont pas (itinéraire, film 3D, Portolea score par critère) plutôt qu'avec plus de fiches, ce qui conforte l'ordre : Corse et Côte d'Azur bien faites d'abord.

## 4. Ordre proposé

1. **Plusieurs bassins dans un même site** : accueil monde, carte monde, recherche et données d'itinéraire par bassin, fonds sur R2 (§3.2-3.5). **L**, prérequis de tout le reste.
2. **Méditerranée occidentale française** : import Corse + Côte d'Azur, vérification OSM, compléments OSM, photos Commons, vidéos, textes, traduction (§3.1, 3.9-3.12). **M**
3. **Itinéraire et 3D en Méditerranée** : routage, saisons et vents du bassin, couleur de la mer, captures de contrôle (§3.6-3.8). **M**
4. Recette sur dev, puis promotion en production avec ton accord.
5. Italie, Espagne, puis Grèce et Croatie : lot par lot, données d'abord, avec l'italien en 6e langue.
6. Atlantique Europe seulement après les marées et courants ; Polynésie et Asie en dernier.

## 5. Décisions qui t'appartiennent

1. **Le moment** : le site est en ligne depuis le 03/12. Ouvrir un second bassin maintenant retarde la consolidation des Caraïbes (contenu, campagne, trafic). C'est un choix de stratégie.
2. **Le premier bassin** : je propose Corse + Côte d'Azur.
3. **Une seconde collecte d'avis concurrents** pour ce bassin (comme D028) ou un score fondé sur les seuls faits.
4. **L'italien** comme 6e langue, et quand.
5. Les **fichiers tronqués** : les relancer dans Gemini en demandant moins de lieux par réponse, ou laisser OpenStreetMap compléter.

## 6. Contrôle par échantillon (OpenStreetMap, 14/12)

18 points tirés au hasard, comparés aux marinas, ports, mouillages et baies nommées d'OpenStreetMap dans un rayon de 3 km. Overpass a refusé 11 requêtes (débit limité), il reste donc 7 réponses :
- 4 à moins de 300 m d'un objet OSM : Port Charles Ornano (102 m), Port de Saint-Tropez (249 m), Palamós (110 m), Komiža (76 m) ;
- 1 plausible : Anse de Barcaggio, 408 m du village ;
- 2 douteux : « Île Piana (banc de Piantarella) » tombe à 2,2 km de l'objet OSM le plus proche, et « Gerakas (Ierakas) » n'a rien autour de lui à 3 km.

L'échantillon est trop petit pour donner un taux, mais il confirme le verdict : la majorité des points est juste et une part non négligeable est à reprendre. Il faut une vérification automatique complète (§3.1), lancée au débit qu'Overpass tolère, avant toute publication.
