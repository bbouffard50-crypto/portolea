# Outil d’administration (D004, validé)

## Choix
Une petite application web d'admin, séparée du site public, construite avec les mêmes briques gratuites :
Astro + MapLibre (carte), Supabase (base PostGIS + comptes), hébergée sur Cloudflare Pages à l'adresse `admin.<domaine>`.
Écartés : Supabase Studio (accès brut à toute la base, aucune carte, trop risqué pour un non-développeur) ; QGIS (puissant mais logiciel de bureau, sans contrôle des droits par personne).

## Fonctions
- **Carte de tous les lieux**, couleur par type, contour par statut de position (`ok`, `approx`, `nc`), filtres pays / île / type / statut, recherche par nom.
- **Fiche lieu** : nom, type, zone, position (déplacer le marqueur ou saisir lat/lon), attributs (fond, profondeur, abri, services, tarifs), traductions FR/EN, note interne, statut de publication (`brouillon`, `publie`, `archive`).
- **Ajouter un point** : clic sur la carte → formulaire. **Ajouter des points** : dépôt d'un CSV, contrôlé par les mêmes règles que le script d'import, aperçu avant validation.
- **File « à vérifier »** : les lieux `approx` et `nc` (80 aujourd'hui), un par un, avec les candidats OSM proposés.
- **Historique** par lieu : qui a changé quoi et quand, avec retour à une version précédente.
- **File de modération** (voir `docs/COMMUNAUTE.md`) : suggestions d'ajout et de modification affichées en « avant / après » sur la carte, avis, commentaires et photos en attente, signalements. Accepter, refuser avec motif, ou corriger avant d'accepter ; l'auteur est prévenu.
- **Membres** : consulter un compte et ses contributions, suspendre ou bannir, promouvoir en contributeur de confiance ou modérateur.
- Aucune suppression définitive : un lieu retiré passe en `archive`.

## Sécurité (plusieurs verrous indépendants)
1. **Porte d'entrée Cloudflare Access** (gratuit jusqu'à 50 personnes) : avant même de voir la page de connexion, il faut recevoir un code à usage unique sur une adresse e-mail autorisée. Un pirate ne voit rien.
2. **Compte Supabase** : e-mail + mot de passe long + **double authentification obligatoire** (application type Google Authenticator, Aegis ou 2FAS). Pas d'inscription libre : comptes créés sur invitation uniquement.
3. **Droits vérifiés dans la base elle-même** (Row Level Security) : le public ne peut que lire les lieux publiés ; seuls les rôles `admin` et `editeur` peuvent écrire. Même si quelqu'un contournait l'interface, la base refuse.
4. **Protection de la connexion** : limitation du nombre d'essais, captcha Cloudflare Turnstile, sessions courtes, déconnexion automatique après inactivité.
5. **Aucun secret dans le navigateur** : seule la clé publique de Supabase est utilisée ; la clé de service reste hors du code publié.
6. **Journal d'audit** rempli par la base (impossible à effacer depuis l'admin) et **sauvegarde quotidienne** automatique (GitHub Actions) de la base vers des fichiers.
7. HTTPS partout, admin non indexée par les moteurs, mises à jour de sécurité des dépendances surveillées (Dependabot).

## Rôles
Les membres du site public n'ont jamais accès à l'admin. Rôles de l'admin :
- `admin` : tout, y compris inviter des comptes, gérer les rôles et restaurer une version.
- `editeur` : consulter, ajouter, modifier, archiver des lieux ; modérer.
- `moderateur` : traiter la file de modération et les signalements ; pas de modification directe des lieux.

## Impact sur le schéma
- `place.statut_publication` (`brouillon` par défaut pour les ajouts, `publie`, `archive`), `place.updated_by`.
- Table `profiles` (utilisateur → rôle) et politiques RLS sur toutes les tables.
- Table `audit_log` (table, id, action, avant, après, auteur, date) alimentée par trigger.
- Tables communautaires et file de modération : voir `docs/COMMUNAUTE.md`.

## Prérequis
L'admin a besoin de la base en ligne : c'est le moment où le compte Supabase devient nécessaire. Le domaine est facultatif au début (adresse gratuite `*.pages.dev`).
