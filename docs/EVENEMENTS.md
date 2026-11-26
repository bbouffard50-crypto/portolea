# Calendrier événementiel des escales (D039)

Régates, courses de bateaux traditionnels, carnavals, festivals, fêtes patronales et rendez-vous hebdomadaires autour
de chaque mouillage et port, pour choisir la saison d'une escale au-delà de la météo.

## Données
- Source de vérité : `data/review/evenements.csv` (une ligne par événement), colonnes de `site/evenements.COLONNES` :
  `id` (pays/nom/ville), `nom`, `genre` (regate, course_au_large, carnaval, festival, fete_patronale, fete_hebdo, fete_nationale,
  religieux, gastronomie, culture), `zone` (clé de zone), `lieux` (clés d'import séparées par « ; », les plus proches d'abord),
  `ville`, `lat`/`lon` (site de l'événement, repère), `mois` (« 7;8 »), `quand` (phrase courte), `prochaine` (« AAAA-MM-JJ/AAAA-MM-JJ »
  quand les dates sont publiées), `texte` (rédigé par Portolea), `conseil` (effet sur le mouillage), `source`, `url`, `confiance`, `date`, `relu`.
- Base : `db/migrations/003_evenements.sql` (`evenement`, `evenement_place`, lecture publique des lignes relues).
- Collecte : recherche web par région (brief dans la session du 25/11/2026), JSON par région → `python3 etl/calendrier.py <json...>`.
  Le script contrôle genre, mois, emprise, zone ; rattache les escales à ≤ 10 M du site (`evenements.RAYON`, 8 au plus) ;
  fusionne les doublons ; garde les colonnes éditées par le fondateur (texte, conseil, quand, prochaine, relu, nom, genre, mois).
  Confiance haute ou moyenne → `relu = oui` (publié) ; faible → `non` (attend le fondateur). Sans JSON, le script recomplète les lieux.

## Affichage
- Fiche (mouillage et port) : section « Quand venir : régates, fêtes et festivals » après « Découvrir » (`page_lieu.bloc_agenda`) :
  bandes des douze mois puis liste (quand, picto du genre, nom, où et distance, texte, conseil). Jamais de source (D036).
  Éditions datées en `Event` schema.org. L'index de recherche porte `ev` (mois où quelque chose se passe près du lieu).
- Pages d'île : `evenements` des JSON de zone, inchangés pour l'instant (à unifier avec le CSV, voir STATUS).
- Itinéraire (accueil) : champ « Période du voyage » ; `/assets/evenements.json` (`evenements.publics`) lu au premier calcul ;
  le résultat liste les événements à ≤ 5 M de la route directe (`COULOIR`), le mois choisi ou toute l'année, 8 au plus.
