# Mesure d'audience (D078)

Google Analytics 4, chargé seulement après « Accepter » dans le bandeau (`site/assets/mesure.js`). Refus : rien ne part, cookies `_ga` effacés. Choix gardé 6 mois ; lien « Cookies » dans le pied de chaque page.

## 1. Mise en route (fondateur)
1. analytics.google.com → Admin → Créer une propriété « Portolea » (fuseau Martinique, devise EUR) → flux Web sur le domaine de production → copier l'ID `G-XXXXXXXXXX` dans `ID` en tête de `mesure.js`.
2. Propriété → Collecte des données → Conservation : **14 mois**. Google Signals : **désactivé**.
3. Flux Web → Mesure améliorée : garder pages vues, défilement, recherche sur le site (paramètre `q`) ; **décocher « Clics sortants » et « Interactions avec les formulaires »** (`mesure.js` les envoie déjà, avec l'emplacement).
4. Admin → Définitions personnalisées → dimensions *de portée événement* : `type_page`, `langue`, `zone`, `lieu`, `connecte`, `emplacement`, `libelle`, `vers`, `section`, `formulaire`, `dernier_champ`, `terme`, `type_resultat`, `erreur`, `message`, `fichier`, `filtre`, `mode`, `etape`, `style`, `genre`, `method`, `page_demandee`, `origine` ; métriques : `nb_resultats`, `position`, `nuits`, `milles`, `hors_portee`, `note`.
5. Admin → Filtres de données → « Trafic interne » : **actif**. Vos visites de test (`?mesure=test`, arrêt par `?mesure=fin`) portent `traffic_type=internal` et apparaissent dans DebugView.
6. Événements clés : `itineraire_genere`, `sign_up`, `avis_envoye`, `suggestion_envoyee`, `contact_envoye`.

Sur localhost, rien ne part sans `?mesure=test`. Dans l'aperçu (artifact), jamais.

## 2. Contexte envoyé avec chaque événement
`langue` · `type_page` (accueil, fiche_mouillage, fiche_port, zone, carte, itineraire, itineraire_partage, compte, proposer, 404, ou le segment des pages fixes : contact, preparer-sa-croisiere…) · `zone` (pays/île, fiches et zones) · `lieu` (slug de la fiche) · `connecte` (oui/non) · `page_location` sans fragment, identifiant de partage masqué en `:id`, seul `q` gardé.

## 3. Plan de marquage
| Parcours | Événement | Paramètres | Où |
|---|---|---|---|
| Navigation | `lien_clic` | vers, emplacement (entete, menu, pied, carte, id de section), libelle | mesure.js |
| | `lien_sortant` | domaine, emplacement | mesure.js |
| | (hors GA) mise en relation | clearance / reservation, domaine, fiche : KV `SORTIES`, sans cookie (D119) | site.js → /api/sortie |
| | `bouton_clic`, `depliage` | libelle, emplacement | mesure.js |
| | `section_vue` | section (id) | mesure.js |
| | `langue_changement` | vers | mesure.js |
| Recherche | `recherche` | terme, nb_resultats | recherche.js |
| | `recherche_choix` | type_resultat, vers, position, saisie (longueur) | recherche.js |
| | `recherche_sans_resultat` | terme | recherche.js |
| Fiche | `video_lecture` | video, format | mesure.js |
| | `carte_filtre` | filtre, actif | mesure.js |
| | `carte_repere_clic` | repere | mesure.js |
| | `partage`, `copie` | emplacement / quoi | mesure.js |
| Itinéraire | `formulaire_debut` → `formulaire_envoi` (formulaire=itineraire) | | mesure.js |
| | `itineraire_saisie_invalide` | message | itineraire-page.js |
| | `itineraire_connexion_demandee` | | itineraire-page.js |
| | `itineraire_genere` | nuits, milles, style, hors_portee, recalcul | itineraire-page.js |
| | `itineraire_erreur` | erreur, piste, recalcul | itineraire-page.js |
| Compte | `connexion_debut` | method (fournisseur) | mesure.js |
| | `login` | | compte.js |
| | `sign_up` | pro | compte.js |
| | `invite_compte` | action (vue, fermee, inscription) | lieu.js (D088) |
| Contribution | `avis_ouverture` | mode, etape (formulaire, connexion, demo) | avis.js |
| | `avis_envoye` | note, statut, photos_ratees | avis.js |
| | `signalement_ouverture`, `signalement_envoye` | objet (avis, photo, lieu) | avis.js (D121, remplace `suggestion_envoyee`) |
| | `contact_envoye`, `contact_erreur` | | mesure.js |
| Formulaires | `formulaire_debut`, `formulaire_envoi`, `formulaire_abandon` | formulaire, dernier_champ (nom, jamais la valeur) | mesure.js |
| Frictions | `erreur_js` | message, fichier, ligne (5 par page au plus) | mesure.js |
| | `page_404` | page_demandee, origine | mesure.js |

Hors lot : affiliation (décision du fondateur), succès de « Proposer un lieu » (fichier en cours ailleurs ; ses formulaires sont suivis par `formulaire_*`).

Ajouter un événement : `window.portolea.suivre('nom', { param: valeur })` (noms en snake_case, 40 caractères, aucune donnée saisie ni personnelle), puis la ligne du tableau et la dimension GA4.

## 4. Exploitation par l'agent IA (lot suivant)
`etl/analytics_export.py` (à écrire quand la propriété a des données) : API Data de GA4, compte de service en lecture seule, une fois par semaine → `data/analytics/semaine-AAAA-SS.json` court : entonnoirs (recherche → fiche, itinéraire début → envoi → généré, avis ouverture → envoyé, connexion_debut → login → sign_up), sections jamais vues par type de page, recherches vides, abandons par dernier champ, erreurs, 404, pages de sortie. Les calculs sont faits par le script ; l'agent ne lit que ce résumé.
