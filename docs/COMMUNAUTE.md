# Site communautaire (D005, validé)

## Comptes membres
- Inscription gratuite, **uniquement par un compte tiers** (D038, `docs/ESPACE-USER.md`) : Google, Facebook, Microsoft, LinkedIn (Supabase Auth, gratuit). Pas de mot de passe, pas de lien magique : l'e-mail vérifié vient du fournisseur. CGU et politique de confidentialité acceptées à l'étape « Finaliser votre inscription », journalisées.
- Profil minimal : pseudo, langue, bateau (facultatif). Rien d'autre n'est demandé (RGPD).
- Double authentification proposée aux membres, obligatoire pour modérateurs, éditeurs et admins.
- Le membre peut exporter ses données et supprimer son compte ; ses contributions publiées restent, signées « membre supprimé ».

## Ce que les membres peuvent faire
| Action | Où | Publication |
|---|---|---|
| **Suggérer un lieu** (mouillage, port, spot de plongée, point utile) | clic sur la carte → formulaire court | après validation d'un modérateur |
| **Suggérer une modification** (position, fond, abri, services, tarif, fermeture) | bouton « Proposer une modification » sur la fiche | après validation ; la fiche n'est jamais modifiée directement |
| **Donner un avis** (note 1–5, texte, date de visite, conditions de vent, six curseurs à trois positions : tenue, houle, calme, affluence, débarquement, fonds marins, qui alimentent le Portolea score, D028) | fiche spot | immédiate, filtre automatique ; premières contributions d'un compte relues avant publication |
| **Commenter** (question, info du jour, réponse à un avis) | fiche spot | comme les avis |
| **Ajouter une photo** | fiche spot, avis, itinéraire | après validation |
| **Signaler** un contenu (faux, dangereux, illégal) | tout contenu | traité dans l'admin (obligation DSA) |
| **Créer un itinéraire** | espace membre | privé par défaut |

Un avis et un commentaire sont le même objet ; seul l'avis a une note. Un membre a un seul avis par lieu, qu'il peut mettre à jour.

## Photos
- Compression dans le navigateur avant envoi (WebP, 2 000 px max), stockage Cloudflare R2 (gratuit jusqu'à 10 Go).
- **Métadonnées EXIF supprimées** (dont la position GPS de l'appareil), seule la date de prise est conservée.
- L'envoi vaut cession de licence à Portolea, prévue dans les CGU (CLAUDE.md §6) ; crédit au pseudo de l'auteur.

## Itinéraires
- **Préparer** : enchaîner des étapes (lieux Portolea ou points libres sur la carte), dates prévues, notes ; distances en milles nautiques calculées automatiquement. Rappel visible : une suite d'étapes n'est pas une route de navigation (CLAUDE.md §8).
- **Garder un souvenir** : journal par étape (texte, photos), import de la trace réelle au format GPX depuis un traceur ou une application.
- **Export GPX** des étapes, ouvrable dans les logiciels de navigation.
- **Visibilité** : privé (défaut), lien partagé, public. Un itinéraire public n'affiche jamais une position en temps réel : publication des dates seulement après le retour, pour ne pas signaler un bateau absent ou un mouillage occupé.

## Garde-fous
- Limites par compte (ex. 10 suggestions et 20 photos par jour), captcha sur les envois, détection de doublons (lieu suggéré à moins de 200 m d'un lieu existant).
- Filtre automatique avant publication : règles (liens, insultes, données personnelles) + petit modèle de modération en lot (CLAUDE.md §3.6) ; le doute part en file de modération.
- **Confiance progressive** : après plusieurs suggestions acceptées, un membre devient « contributeur de confiance » ; ses avis et commentaires ne passent plus en relecture préalable. Les changements de position restent toujours validés par un modérateur.
- Neutralité : aucun contenu de sécurité ne peut être masqué ou acheté par un partenaire (CLAUDE.md §9).

## Rôles
`visiteur` (lecture) › `membre` › `contributeur de confiance` › `moderateur` (valide suggestions, avis, photos, signalements) › `editeur` › `admin`.

## Impact sur l'arborescence (D003)
- Fiche spot : sections Avis, Photos, bouton « Proposer une modification ».
- Espace membre `/{lg}/compte/…` (profil, mes contributions, mes itinéraires) : non indexé.
- Itinéraires publics `/{lg}/itineraires/{slug}/` : indexés seulement s'ils ont du contenu (texte + étapes).
- Pages légales : CGU, confidentialité, gestion des cookies, signalement.

## Impact sur le schéma
`profiles` (pseudo, langue, rôle, réputation), `suggestions` (type ajout / modification, lieu visé, contenu proposé en JSON, statut, décision, modérateur), `reviews` (note facultative, texte, date de visite, langue, statut), `photos` (fichier R2, auteur, objet lié, statut), `reports`, `itineraries` (auteur, titre, visibilité, dates), `itinerary_steps` (ordre, lieu ou point libre, dates, notes), `itinerary_tracks` (trace GPX). Droits : chaque membre n'écrit que ses propres contenus (RLS) ; la publication est réservée aux modérateurs.

## Calendrier proposé
CLAUDE.md §11 inclut avis et photos dans le MVP, pas les itinéraires.
- **MVP** : comptes, avis et commentaires, photos, suggestions d'ajout et de modification, signalement, modération dans l'admin.
- **Phase 2** : itinéraires (préparation, souvenir, GPX), confiance progressive, notifications.
Le schéma de la phase 2 est prévu dès maintenant pour ne rien refaire.
