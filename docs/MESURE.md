# Mesure d'audience (D078)

Google Analytics 4, chargé seulement après « Accepter » dans le bandeau (`site/assets/mesure.js`). Refus : rien ne part, cookies `_ga` effacés. Choix gardé 6 mois ; lien « Cookies » dans le pied de chaque page.

## 1. Propriété GA4 (créée le 27/11/2026)
Compte « Portolea » (417618041), propriété « Portolea - site web » (566081176, fuseau Martinique, EUR), flux « Portolea web » sur https://portolea.com, ID `G-VE75T0NLWV` (dans `mesure.js`). Conditions GA et avenant RGPD acceptés (France). Partages de données avec Google : tous décochés. Google Signals : désactivé. Conservation : 14 mois. Mesure améliorée : pages vues, défilement, recherche (`q`), vidéos, téléchargements ; clics sortants et formulaires désactivés (`mesure.js` les envoie avec l'emplacement). 24 dimensions et 6 métriques personnalisées (paramètres du §3). Filtre « Internal Traffic » (`traffic_type=internal`) : actif.

Événements clés (vérifié le 15/12/2026) : `itineraire_genere`, `sign_up`, `contact_envoye`. Reste à étoiler `avis_envoye` et `suggestion_envoyee` dès leur première réception (GA4 ne marque qu'un événement déjà reçu). Exploration « Parcours : itinéraire, compte, avis » (Explorer), un onglet par entonnoir : Itinéraire = `formulaire_debut` → `formulaire_envoi` (formulaire contient itineraire) → `itineraire_genere` ; Compte = `connexion_debut` → `sign_up` (l'étape 1 compte aussi les connexions de membres existants) ; Avis = `avis_ouverture` → `avis_envoye`. Changer l'URL du flux si le domaine change.

Tests : `?mesure=test` (arrêt par `?mesure=fin`) marque vos visites `internal` et `debug_mode` : visibles dans DebugView, exclues des rapports.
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
| | `itineraire_etape` | etape (depart, quand, ou, bateau, barre, style) : une étape passée par « Continuer » (D147 ; la dimension `etape` existe déjà) | itineraire-page.js |
| | `itineraire_connexion_demandee` | le bloc de connexion s'ouvre après les six questions (D147 ; à l'entrée de la page du 12 au 29/12/2026 : ne pas comparer les deux périodes) | itineraire-page.js |
| | `itineraire_connexion_refusee` | retour du fournisseur sans connexion (refusée ou annulée) | itineraire-page.js |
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
