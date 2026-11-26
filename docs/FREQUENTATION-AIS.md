# Fréquentation des mouillages par l'AIS (D032)

Un instantané par jour des navires AIS présents dans chaque zone de mouillage : un indicateur de fréquentation,
pas un suivi en temps réel. Gratuit, open source, sans API commerciale.

## Chaîne quotidienne
1. **Collecte** (interchangeable) : un fichier NDJSON de positions, une par ligne.
   - `aisstream.io` (clé gratuite, WebSocket, stations bénévoles) : `python3 etl/frequentation_ais.py --aisstream` (30 min par défaut) ;
     dépendance facultative `pip install websockets` ; la clé se met dans `.env` (hors Git). Le serveur met parfois 30 s à
     accepter la connexion (délai d'ouverture porté à 90 s). Couverture inégale aux Antilles : elle dépend des récepteurs à portée.
   - Récepteur local (AIS-catcher + clé RTL-SDR, ~30 €) ou partenaire : sa sortie JSON est lue telle quelle ;
     donner son emprise (`--emprise=OUEST,SUD,EST,NORD`) pour distinguer « aucun navire » de « hors de portée ».
   - AISHub : données contre partage d'un flux ; même format normalisé `{"mmsi","lat","lon","sog","t"}`.
2. **Traitement** (`etl/frequentation_ais.py`, sans dépendance) : une position par navire (MMSI, la dernière reçue), zone =
   polygone tracé par le fondateur (D026, `geometrie.feature`) ou cercle de 250 m autour d'un simple repère (« approx »),
   navire au mouillage si dans le polygone **et** vitesse ≤ 1 nd (sans vitesse : positions reçues à moins de 50 m).
   Les messages statiques (type 5 et 24, toutes les 6 min environ) donnent le type et les dimensions, joints par MMSI :
   catégorie (voilier, moteur, passagers, pêche, commerce ou service) et classe de taille (moins de 12 m, 12 à 18 m, plus de
   18 m) ; sans message statique reçu (fréquent en classe B), type et taille restent inconnus. Le nom n'est jamais lu.
   Un simple point (ni zone ni repère) reçoit le même cercle de 250 m autour de ses coordonnées (fondateur, 24/11/2026) : la fiche
   ne le dessine pas, la ligne dit « secteur approximatif ». Une zone n'est couverte que si un navire a été reçu à moins de 30 km
   (`PORTEE`) ; sinon pas de relevé, plutôt qu'un faux « 0 navire » là où aucun récepteur ne porte. Un flux muet n'écrit rien.
3. **Publication** : `data/frequentation/<chemin de la fiche>.json` (hors Git), copié par `site/build.py` sous `/frequentation/`
   (ou servi ailleurs : `PORTOLEA_FREQUENTATION`), comme la météo. Aucune base, aucune API : des fichiers statiques.
4. **Affichage** (`site/assets/frequentation.js`) : une ligne sous la carte de la fiche et des points sur la carte interactive.

Planification : une tâche par jour (cron, GitHub Actions) qui collecte 30 min à une heure fixe (par exemple 10 h locales,
quand les navires de la nuit sont encore là), traite, puis reconstruit ou pousse `data/frequentation/`.

## Format d'un relevé
```json
{"releve":"2026-11-24T14:02Z","fenetre_min":22,"source":"aisstream.io","fuseau":"America/Martinique",
 "zone":"zone","navires":7,"positions":[[-60.8926,14.4276,"voilier","moyen"],[-60.8914,14.4318,null,null]]}
```
Chaque position : `[lon, lat, catégorie, taille]`, catégorie parmi `voilier`, `moteur`, `passagers`, `peche`, `commerce` ou
`null`, taille parmi `petit` (< 12 m), `moyen` (12–18 m), `grand` (≥ 18 m) ou `null`. Ni MMSI, ni nom, ni cap, ni route :
pour la plaisance, le MMSI et le nom désignent une personne ; on ne les garde pas. Le nom pourra venir plus tard, en opt-in,
d'un membre qui lie son propre MMSI à son compte. `zone` vaut `approx` pour un secteur non délimité.

## Ce que la fiche dit, et ne dit pas
- « **7 navires AIS détectés** dans la zone de mouillage le 24 novembre à 10:02 (heure locale) : 5 voiliers, 1 bateau à
  moteur, 1 de type inconnu — estimation partielle : les bateaux sans émetteur AIS ne sont pas comptés. » Au-delà de 36 h :
  « relevé ancien » ; au-delà de 7 jours : rien.
- Sur la carte : un picto par navire selon sa catégorie (voilier, bateau à moteur, cargo, pêche, passagers, point
  d'interrogation cerclé de pointillés pour l'inconnu), grossi par classe de longueur, plus petit que les repères du design
  system ; la ligne sous la carte reprend les mêmes pictos et sert de légende. Au clic, « Voilier, 12 à 18 m » et rien d'autre.
- « **Aucun navire AIS détecté** … » n'est affiché que si la zone était dans l'emprise du collecteur et à portée d'un récepteur
  (un navire reçu à moins de 30 km) ; sinon pas de fichier et la fiche ne montre rien (pas de faux « mouillage vide »).
- Les points sont anonymes (pas de nom) et ne sont pas des points d'approche.

## Essayer
```
python3 etl/frequentation_ais.py data/raw/ais/exemple-sainte-anne.ndjson --emprise=-61.0,14.38,-60.8,14.5 --source "exemple"
python3 site/build.py
```
Puis ouvrir la fiche de Sainte-Anne (Martinique, côte sud). Tests : `etl/tests/test_frequentation_ais.py`, `site/tests/test_site.py` (FrequentationAIS).

## Limites connues
Couverture AIS très partielle pour les voiliers (classe B facultative, souvent éteinte au mouillage) ; une seule photo par
jour ; un navire amarré au ponton d'un port compte comme présent si le port a un polygone ; type et taille manquent pour les
navires dont le message statique n'a pas été reçu pendant la collecte.
