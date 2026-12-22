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
- Collecte : recherche web par région (brief dans la session du 25/11/2026 ; hors Antilles, 17 groupes le 22/12/2026), JSON par région
  dans `data/raw/evenements/<bassin>/` (versionné) → `python3 etl/calendrier.py <json...>`. L'emprise contrôlée est celle du bassin du
  dossier (sinon du bassin qui contient le site, D101) ; lieux et zones sont ceux du site entier. Les textes n'écrivent jamais
  une édition datée (« la 25e édition s'est tenue en 2026 ») : les dates vont dans `prochaine`.
  Le script contrôle genre, mois, emprise, zone ; rattache les escales à ≤ 10 M du site (`evenements.RAYON`, 8 au plus) ;
  fusionne les doublons ; garde les colonnes éditées par le fondateur (texte, conseil, quand, prochaine, relu, nom, genre, mois).
  Confiance haute ou moyenne → `relu = oui` (publié) ; faible → `non` (attend le fondateur). Sans JSON, le script recomplète les lieux.

## Affichage
- Fiche (mouillage et port) : section « Quand venir : régates, fêtes et festivals » après « Découvrir » (`page_lieu.bloc_agenda`) :
  bandes des douze mois puis liste (quand, picto du genre, nom, où et distance, texte, conseil). Jamais de source (D036).
  Éditions datées en `Event` schema.org. L'index de recherche porte `ev` (mois où quelque chose se passe près du lieu).
- Pages d'île : `evenements` des JSON de zone, inchangés pour l'instant (à unifier avec le CSV, voir STATUS).
- Itinéraire (D074) : `/assets/evenements.json` (`evenements.publics`, avec `p` dates, `j` jours de la semaine, `c` conseil) lu au
  premier calcul ; chaque journée montre les événements à 3 M de l'escale du soir à sa date (édition datée, jour d'un rendez-vous
  hebdomadaire, sinon le mois « dates à confirmer »), une fois par programme, avec le conseil. Le moteur (`itineraire.json`, `ev`)
  donne 1,5 point à une escale où une édition datée couvre la nuit, 0,5 le jour d'un rendez-vous hebdomadaire.
## Veille hebdomadaire (D073)
- `python3 etl/lancer.py veille_evenements.py` (une fois par semaine ; GitHub Actions au lot 2) ; `--amorcer` complète le registre
  `data/review/sources-evenements.csv` (`id`, `zone` = pays, `url`, `format` page | tribe | ics, `suivi`, `note`) depuis les URL du
  calendrier : presse et articles datés en `suivi = non`. Une source ajoutée à la main y reste.
- Sans LLM : robots.txt lu, curl toutes les 2 s, corps en cache `data/raw/veille-evenements/` (hors Git). Lus par code : Event
  schema.org (JSON-LD), fichiers .ics liés depuis la page, API de The Events Calendar (Pure Grenada). Une édition à venir rapprochée
  d'un événement du même pays (nom normalisé ≥ 0,85, mois commun) remplace `prochaine` et date la ligne ; annulée : retirée et signalée.
- `prochaine` passée ou vide : recalculée par règle quand « quand » fixe la date (jour du mois, n-ième jour ou week-end du mois,
  fêtes mobiles autour de Pâques ; un week-end à cheval sur deux mois est ambigu, donc sans règle) ; une phrase vague (environ, ou, parfois, autour, années, jours suivants…) n'a pas de règle et
  une date passée est retirée, pour qu'aucune fiche n'annonce une édition finie.
- État `data/review/veille-evenements.json` : par source empreinte du texte visible, code, échecs, `a_lire` (page changée sans
  données structurées, pour le lot 2), puis candidats (éditions inconnues), signalements (source injoignable deux fois, annulation, édition annoncée déplacée de plus de 7 jours),
  changements et bilan du passage. Vue « Sources » de l'admin : source `veille-evenements`.
- Lot 2 (`etl/veille_gemini.py`, clé `GEMINI_API_KEY`, modèle `gemini-3.5-flash-lite` en palier gratuit, `GEMINI_MODELE` pour
  en changer) : une page `a_lire` est lue par Gemini (extrait des lignes datées, 8 000 caractères au plus, JSON contraint) ; une
  édition n'est gardée que si sa date de début est écrite dans l'extrait, sinon « date non vérifiée » ; elle ne remplace jamais
  une édition déjà annoncée à venir (essai du 28/11 : de « 9-19 décembre », Gemini n'avait gardé que le 19 pour l'ARC), elle
  est alors signalée « date à vérifier ». Température 0. Un candidat (édition à
  venir inconnue) est rédigé par Gemini (pertinent ?, genre, « quand », texte, conseil), contrôlé par code (longueurs, aucune
  source citée, aucune suite de 7 mots reprise de la page), placé par les escales du même pays qui nomment sa ville ou son île
  (sinon « position inconnue » : on ne devine pas), puis `calendrier.normaliser` (escale à 10 M au plus) et publié en confiance
  moyenne. Cache `data/review/veille-ia.json` (versionné) : une demande identique n'est jamais refaite ; 30 appels par passage
  au plus, une pause de 5 s, un nouvel essai après un refus de quota. Sans clé : lot 1 seul.
- GitHub Actions `veille-evenements.yml` : chaque lundi 10 h UTC (6 h aux Antilles), commit du calendrier, de l'état, du cache
  et du journal ; à la main, « essai » (par défaut) n'écrit rien ; un push sur la branche `veille-essai` lance un essai.
  Pas de copie dans Supabase (choix du fondateur du 28/11 : le site lit le CSV ; les lieux ne sont pas en base).
