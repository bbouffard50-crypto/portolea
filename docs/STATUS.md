# État du projet

Historique complet des lots : `docs/STATUS-historique.md` (chercher par date ou Dxxx, ne pas lire en entier). État au 17/12/2026.

## En production (portolea.com)
- Site live depuis le 03/12 ; D112 (repères de carte), D115 (type d'installation ports/mouillages), lien Facebook, D117 (avis de port, lien vidéo) promus ; fiche Pointe du Bout corrigée.
- Pas en prod : globe D109 (attend les points mondiaux du fondateur), D114 (4 bassins par océan), D116 (itinéraire monde), D118 (marées), D119, D120 lot 1.

## Sur dev, en attente de validation
- D109 globe, D114 (184 escales Gemini), D116 lot 1 (« Créer mon itinéraire » 5 bassins), D118 marées (lots 1–3), D119 clics sortants, D120 lot 1 « Mes bateaux » (migration 028).
- Recettes ROUGES : 1650eed (8 bloquants : fiches nouveaux bassins en français seul, textes antillais en croisière Corse, tests admin, Lighthouse carte 70) et 52293e3 (contact non testable hors site en ligne). PV dans `docs/recettes/`. Aucune promotion sans le oui du fondateur.

- Accueil 17/12 : « Les mouillages les mieux notés du monde » ; vivier des 3 meilleurs de chaque bassin (plancher 7,5 pour varier les pays),
  accueil.js en montre un par bassin, différent chaque jour ; liens vers le classement de chaque bassin. Sur dev, attend l'œil du fondateur avant prod.
  Note estimée signalée sur la carte (Atlantique, océan Indien, Pacifique n'ont encore aucun mouillage classé).

## Chantiers ouverts / prochaines étapes
- Corriger les bloquants de recette, puis nouvelle recette avant tout dev → prod.
- D118 : traduire les nouveaux libellés ; faits marée « à confirmer ».
- D116 lot 2 (Traversée) ; D110 San Blas : traductions, photos, fonds de carte après validation.
- D120 bourse aux équipiers : les 9 lots sont sur dev depuis le 16/12 (branche `bourse`, migrations 029–034 passées) ; tests du fondateur puis son oui avant prod (lot 1 déjà en prod).
- D113 partenaires payants : structure qui facture, bloc « Partenaire » et rapport à coder.
- Campagne marinas : répondre à Pointe du Bout (`data/campagne/reponse-marina-pointe-du-bout.md`) ; page Facebook, un post par jour.
- Après lancement : app mobile.

## Notes de lot récentes
- 18/12 Mouillages Croatie et Occitanie (non commité, attend le oui du fondateur) : retour du fondateur, ces cartes n'avaient que des ports. 75 mouillages trouvés par recherche web sur sources officielles ou ouvertes (`data/raw/mediterranee/recherche/{croatie,occitanie}.geojson` → `georef-mouillages.csv`) : 62 en Croatie (parcs nationaux Kornati, Mljet, Telašćica, Lastovo…), 13 en Occitanie dont 10 zones de bouées ZMEL (inventaire DIRM). Aucun doublon d'escale à moins de 350 m.
  Abris calculés sur la terre des fonds du site (zoom 13) ; Espiguette posée à la main, Thau sans abri (lagune). Faits « à confirmer ». Région Occitanie ajoutée au bassin. Restent sans mouillages : Slovénie, Espagne hors Baléares, l'essentiel de l'Italie, une partie de la Grèce et de la Turquie (mesure par zone : notes de session).
- 18/12 Méditerranée orientale (sur dev, attend le oui du fondateur pour la prod) : 224 escales en Crète, Grèce, Chypre, Malte, Tunisie, Slovénie, Monténégro et Albanie, issues de la recherche web du 17/12 (`data/raw/mediterranee/recherche/*.geojson` → `georef-recherche.csv`). 31 doublons d'escales D122 écartés (même port à moins de 350 m) ; faits « à confirmer ».
  Chypre du Nord publiée avec un avertissement (entrée illégale pour la République), Lara avec l'interdiction du 1er mai au 31 octobre ; régions Chypre et Tunisie ajoutées au bassin, zones d'îles grecques sous les régions D122. Restent : Croatie (hors côte D122), Sardaigne et Sicile détaillées.
- 17/12 D106 suite, sources par fiche (non commité) : `etl/couverture_sources.py` mesure port / office de tourisme / agenda par fiche. 990 fiches : port 26 → 48 %, tourisme 58 → 93 %, agenda 59 → 82 %, complètes 328 → 581 ; 250 fiches Méditerranée : tourisme et agenda 100 %, port 1/178. +601 adresses (6 agents, Wikidata par case de 10°, OSM). Overpass public refuse les robots (429) ; mail.ru trop lent : `--osm` à reprendre. D107 relit le CSV tel quel. D126 : les pages changées de la semaine → mail de validation du lundi ; Gemini en tire des mises à jour que le fondateur accepte, aucune fiche ne change sans lui ; prix des grilles désormais vus. Non commité, non essayé avec Gemini (essai avec Haiku).
- 17/12 D124 : Search Console, 3 fiches en 404 (Union Island déplacée de « grenadines » vers sa zone). Registre `site/contenu/adresses-publiees.json` + 301 auto vers l'adresse actuelle ; 25 redirections, tests i18n verts. Non commité, pas en prod.
- 17/12 Recette du 14/12 (a76beb7), B3–B6 : B3, B4 (alerte coupée exprès pour le compte « recette », migration 021) et B5 ne se reproduisent plus sur dev. B6 corrigé (fc9c5b4, sur dev en a09acb3) : supprimer son avis retire ses photos ; vérifié sur la vraie base le 17/12 (PV `docs/recettes/2026-12-17-a09acb3.md`). Reste : supprimer le signalement de test 4, robot à relancer, puis oui du fondateur pour la prod.
- 17/12 Reliquats du fondateur : clearance de Marigot réécrite (en ligne sur clairance.portdemarigot.com, puis Galisbay ; PAF à la gare maritime ; Fort-Louis et Anse Marcel agréés, vérifié sur portdemarigot.com, liste Douane, Metimer) ; « Grenadines · Grenadines » dédoublé ; robots.txt sans /compte/ ni /recherche/ (noindex ajouté à /recherche/) ; Union Island sans « à vérifier ». Beef Island déjà indexée en prod. Promu en production le 17/12 (oui du fondateur).
