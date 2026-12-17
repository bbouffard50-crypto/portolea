# Mettre en place Supabase pour le compte membre (D038)

À faire une fois par le fondateur, environ une heure en tout. Coût : 0 € (offre gratuite).
Tout ce qui est secret reste chez Supabase ou dans `.env` (hors Git). La clé publique du site n'est pas un secret.

État au 25/11/2026 : étapes 1 à 4 faites (organisation « Portolea », projet `portolea` en West EU (Paris), migration exécutée, `.env` rempli,
Site URL provisoire `http://localhost:8000` tant que le site n'est pas en ligne). Google et Facebook faits et vérifiés (Google Cloud `nootic` en mode test ; app Meta « Portolea » 4570068816654781 en mode développement). Restent Microsoft et LinkedIn.
Meta : vérifier après « Save Changes » que l'adresse de retour est restée dans « Valid OAuth Redirect URIs » (elle doit apparaître en pastille, Entrée après la saisie).
Astuce secret client : cliquer soi-même l'icône de copie juste avant de coller dans Supabase, puis Save ; Google ne réaffiche jamais un secret (en créer un autre au besoin, 2 au plus par client).

## 1. Créer le projet (10 min)
1. https://supabase.com → **Start your project** → se connecter avec GitHub ou un e-mail.
2. **New project** :
   - Organization : celle proposée (plan Free) ; Project name : `portolea` ;
   - Database password : **Generate a password**, le garder dans le gestionnaire de mots de passe (il ne sert qu'à l'accès direct à la base) ;
   - Region : **West EU (Paris)** ou Central EU (Frankfurt). Les données des membres restent dans l'UE, ce qui simplifie le RGPD. Depuis les Antilles, l'écart de temps de réponse est négligeable pour une connexion.
   - Data access : laisser « Grant API access to new tables automatically » **décoché** (la migration donne elle-même les droits utiles), cocher « Enable RLS on new tables automatically ».
3. Attendre 1 à 2 minutes que le projet soit prêt.

À savoir : un projet gratuit se met en pause après 7 jours sans activité. Les données sont gardées ; « Restore » dans le tableau de bord le relance. Une fois le site ouvert, le trafic l'empêche.

## 2. Relier le site au projet (2 min)
**Project Settings → API Keys** (ou **Connect** en haut de page) : copier **Project URL** et la **Publishable key**
(`sb_publishable_…`, ou à défaut la clé `anon` de l'onglet « Legacy »). **Jamais** la secret / service_role key.
Ajouter à `.env`, à la racine du dépôt :
```
PORTOLEA_SUPABASE_URL=https://xxxxxxxx.supabase.co
PORTOLEA_SUPABASE_CLE=sb_publishable_xxxxxxxx
```
Facultatif : `PORTOLEA_FOURNISSEURS=google,azure` pour n'afficher que les fournisseurs déjà prêts (défaut : les quatre ; un fournisseur absent de la liste apparaît « bientôt »).

## 3. Créer les tables (2 min)
**SQL Editor → New query** → coller tout `db/migrations/002_comptes.sql` → **Run**.
Puis, de la même façon, `db/migrations/004_avis.sql` (avis, photos, suggestions, signalements, D042) et enfin
`db/seeds/valeurs_permises.sql` (valeurs permises des critères ; à rejouer à chaque changement de `site/referentiel.py`,
après `python3 db/generer_valeurs.py`). Le bucket privé « photos » est créé par la migration 004.
Puis `db/migrations/005_alertes.sql` (alertes de modération) et `016_courriels_membres.sql` (e-mails aux membres, D083) :
elles activent pg_net et pg_cron (gratuits) ; la base écrit elle-même par Resend. Clés à mettre ensuite, jamais dans le dépôt :
voir « E-mails automatiques » dans `docs/DEPLOIEMENT.md`. Exécutées le 27/11/2026.
Puis `db/migrations/006_entreprises.sql` (compte entreprise et itinéraires partagés, D048) : tables, règles, bucket public « logos ». Exécutée le 25/11/2026.
Validation à la main d'une marque tant que l'envoi du code n'est pas configuré : `SELECT valider_marque('<id de l'entreprise>');`
(id dans **Table Editor → entreprises**).
Puis `db/migrations/007_flotte.sql` (flotte des entreprises, D055). Exécutée le 26/11/2026.
Puis `db/migrations/008_parcours_pro.sql` (accord explicite, logo et couleurs proposés, bases, D055). Exécutée le 26/11/2026.
Puis `db/migrations/009_photos_sans_credit.sql` (photos des membres sans nom d'auteur, D061 ; après 004). Exécutée le 26/11/2026.
Puis `db/migrations/010_droits_service.sql` (droits de la clé de service : file « À valider », traduction et export des avis). Exécutée le 26/11/2026.
Puis `db/migrations/011_lecture_publique_avis.sql` (avis et photos publiés lisibles sans compte : `mon_role()` en security definer). Exécutée le 26/11/2026.
Puis `db/migrations/012_retours_itineraires.sql` (avis des membres sur les itinéraires, export RGPD complété, D065). Exécutée le 26/11/2026.
Puis `db/migrations/013_bases_embarquement.sql` (embarquement aux bases des loueurs : ponton, horaires, consignes, D066). Exécutée le 26/11/2026.
Puis `db/migrations/014_admin_membres.sql` (vue « Membres » de l'admin : itinéraires comptés par membre, D075). Exécutée le 27/11/2026.
Puis `db/migrations/015_proposer_autres_noms.sql` (Proposer un lieu : clé `contenu.autres_noms` acceptée, D077). Exécutée le 27/11/2026.
Puis `db/migrations/017_durcissement.sql` (conseiller de sécurité : `search_path` figé, fonctions de déclencheur retirées de l'API, D082). Exécutée le 27/11/2026 par Claude, vérifiée (9 / 0).
Puis `db/migrations/018_membres_publics.sql` (vue publique limitée aux auteurs d'un avis publié ; purge des signalements traités depuis un an, tâche pg_cron n° 3, D082). Exécutée le 27/11/2026 par Claude, vérifiée en anonyme.
Puis `db/migrations/019_partage_apercu.sql` (lien partagé : aperçu sans compte, e-mail à l'expéditeur à la 1re ouverture, colonne `partages.alerte_le`, D089). Exécutée le 03/12/2026 par Claude, empreinte vérifiée, droits anon et authenticated conservés.
Puis `db/migrations/020_alertes_where.sql` (alerter_moderation() avec WHERE id : un membre ordinaire ne pouvait envoyer ni avis, ni photo, ni suggestion, « UPDATE requires a WHERE clause », trouvé par la recette du 10/12). Exécutée le 10/12/2026 par Claude, empreinte vérifiée ; vérifiée par un avis + photo de test accepté sur dev, puis supprimé.
Puis `db/migrations/021_alertes_sans_recette.sql` (pas d'e-mail « à valider » pour les contenus du compte de test « recette » : réglage `compte_recette`, vérifié dans alerter_moderation()). Exécutée le 10/12/2026 par Claude, empreinte vérifiée ; fonction et réglage vérifiés en lecture.
Puis `db/migrations/022_marque_saisie.sql` (marque saisie par le pro affichée sans attendre la vérification : colonne `entreprises.marque_du_site`, `itineraire_partage` selon l'origine du logo et des couleurs, D097). Exécutée le 13/12/2026 par Claude avec le oui du fondateur, empreinte vérifiée ; colonne, droits (authenticated oui, anon non) et fonction vérifiés en lecture ; 2 entreprises, dont 1 reprise comme « marque du site ».
Puis `db/migrations/023_suppression_compte_pro.sql` (suppression du compte d'un pro seul dans son entreprise : ses itinéraires au nom de l'entreprise partent avec elle, au lieu de l'erreur 23514 trouvée à la recette de D097). Exécutée le 13/12/2026 par Claude avec le oui du fondateur, empreinte vérifiée ; fonction, déclencheur et droits vérifiés en lecture, puis suppression réelle du compte de test resté bloqué (204), rien ne reste en base.
Puis `db/migrations/024_signalements_quota_index.sql` (audit du 13/12, D100 : signalements sous quota, alerte urgente au plus une par quart d'heure, dix index). Exécutée le 13/12/2026 par Claude (« tu commit et fait tout sans moi »), empreinte vérifiée ; colonnes `dernier_urgent` et `urgents_en_attente`, 10 index, quota et anti-rafale dans les fonctions, contrainte d'e-mail vérifiés en lecture.
Puis `db/migrations/025_lieux.sql` (D103 : table `lieux` à identifiant stable, `lieu_id` sur avis, photos, suggestions, lieux sauvegardés et bases des loueurs, clé inconnue refusée). La ligne « -- DONNÉES » est remplacée par la sortie de `python3 etl/lieux_base.py --sql` et le tout est collé d'un bloc (presse-papiers en UTF-8 : `LANG=en_US.UTF-8 pbcopy`). Exécutée le 13/12/2026 par Claude (« go pour le prochain chantier »), empreinte du texte collé vérifiée ; 1 105 lieux (1 082 publiés), 3 avis, 3 photos, 1 lieu sauvegardé, 1 base rattachés, aucun orphelin, 6 déclencheurs, 7 index, droits et RLS vérifiés en lecture. Ensuite `construire.yml` tient la table à jour avant chaque publication en production.
Puis `db/migrations/026_avis_video.sql` (D117 : lien vidéo dans un avis, toujours relu ; service refusé nommé), suivie de `db/seeds/valeurs_permises.sql` (44 valeurs des ports manquaient : tout avis de port détaillé était refusé). Exécutées le 16/12/2026 par Claude avec le oui du fondateur, empreintes vérifiées ; `site/verifier_supabase.py` tout vert (179 valeurs, colonne vidéo), `search_path` de 017 et droits de `avis_avant()` conservés, vérifiés en lecture.
Puis `db/migrations/027_suppression_compte_contributions.sql` (recette B3 : un membre qui a écrit un avis, envoyé une photo, une suggestion ou un signalement peut supprimer son compte ; les déclencheurs de mise à jour ne tournent plus pour la seule remise à NULL de l'auteur ou du modérateur effacé ; essai `db/essais/027_pglite.mjs`). Exécutée le 16/12/2026.
Puis `db/migrations/028_mes_bateaux.sql` (D120, bourse lot 1 : flotte ouverte aux particuliers, Mes bateaux, bateau par défaut recopié dans `profils.bateau`, export RGPD). Exécutée le 16/12/2026 par Claude avec le oui du fondateur, empreinte vérifiée ; colonnes, 8 règles RLS, 4 déclencheurs, droits (anon aucun) et `mes_donnees` (11 clés, `search_path` gardé) vérifiés en lecture ; essai réel annulé d'office (2 bateaux, défaut, copie au profil, port rattaché, export, fiche refusée) tout vert ; 15 bateaux d'entreprise intacts.

Puis `db/migrations/029_annonces.sql` à `034_missions_emplois.sql`, dans l'ordre (D120, bourse lots 2 à 7 : annonces, profils d'équipier et messagerie, alertes par trajet, canal Telegram, régates, missions et candidatures). Chacune a son essai `db/essais/0NN_pglite.mjs`. Exécutées le 16/12/2026 par Claude avec le oui du fondateur, empreintes SHA-256 vérifiées une à une ; 9 tables sous RLS, 4 vues, 11 déclencheurs, aucune écriture pour anon, `candidatures_recues` fermée à anon, `mes_donnees` à 18 clés ; essai réel annulé d'office (annonce publiée, lue par son auteur et par un visiteur, numéro refusé), aucune ligne ni e-mail restant. 032 ne fait rien tant que `reglages.telegram_jeton` et `telegram_canal` sont vides.

**Clé de service pour l'admin local** (file « À valider ») : Settings → API → `service_role` (secret) → dans `.env` :
`PORTOLEA_SUPABASE_SERVICE=…`. Jamais dans le site ni dans `dist/` ; elle passe outre toutes les règles de la base.
Même clé pour `python3 etl/traduire_avis.py` (traductions), avec `DEEPL_CLE=…` dans `.env` (sinon Haiku par le CLI claude).
Attendu : « Success. No rows returned ». En cas d'erreur, rien n'est créé (transaction) : copier le message, on corrige, on relance.
Le conseiller de sécurité (Advisors) signalera la vue `membres_publics` (« security definer view ») : c'est voulu, elle n'expose que le pseudo, le rôle et l'avatar.

## 4. Adresses autorisées (2 min)
**Authentication → URL Configuration** :
- Site URL : `http://localhost:8000` tant que le site n'est pas en ligne, puis `https://portolea.pages.dev`, puis le vrai domaine ;
- Redirect URLs, **Add URL** pour chacune : `https://portolea.pages.dev/fr/compte/**`, `http://localhost:8000/fr/compte/**`, `http://localhost:8001/fr/compte/**` (serveur local de « Ouvrir Portolea.command »).

**Authentication → Sign In / Providers** :
- laisser **Allow new users to sign up** activé ;
- activer **Allow manual linking** (onglet « Connexions » de l'espace : lier un second fournisseur) ;
- **Email** : le désactiver (aucune connexion par e-mail sur Portolea).

## 5. Les fournisseurs
Pour chacun, la page du fournisseur dans Supabase (**Authentication → Sign In / Providers → nom**) affiche la **Callback URL**,
de la forme `https://xxxxxxxx.supabase.co/auth/v1/callback`. C'est elle qu'on colle chez le fournisseur, jamais l'adresse du site.
Commencer par Google (le plus simple), tester, puis les autres.

### Google (15 min)
1. https://console.cloud.google.com → créer un projet `Portolea`.
2. **Google Auth Platform** (ex « OAuth consent screen ») → **Get started** : nom `Portolea`, e-mail d'assistance, audience **External**, e-mail de contact.
3. **Data Access** : ajouter seulement `openid`, `.../auth/userinfo.email`, `.../auth/userinfo.profile` (non sensibles : pas de vérification Google).
4. **Clients → Create client** : type **Web application** ; Authorized JavaScript origins : `https://portolea.pages.dev` ; Authorized redirect URIs : la Callback URL Supabase.
5. Copier Client ID et Client secret dans Supabase → **Google** → Enable → Save.
6. **Audience** : tant que l'état est « Testing », seuls les comptes ajoutés comme testeurs (100 au plus) se connectent. À l'ouverture : **Publish app**.

### Microsoft (15 min)
1. https://entra.microsoft.com (ou portal.azure.com → Microsoft Entra ID) → **App registrations → New registration**.
   Si le portail demande un abonnement, créer le compte Azure gratuit ; l'inscription d'une application ne coûte rien.
2. Nom `Portolea` ; Supported account types : **Accounts in any organizational directory and personal Microsoft accounts** ;
   Redirect URI : **Web**, la Callback URL Supabase → Register.
3. **Certificates & secrets → New client secret** (24 mois) : copier la **Value** tout de suite (elle n'est montrée qu'une fois). Noter la date d'expiration.
4. **Token configuration → Add optional claim → ID** : cocher `email` et `xms_edov` (dit si le domaine de l'e-mail est vérifié).
5. Supabase → **Azure** : Application (client) ID, Secret Value ; Azure Tenant URL vide (= tous les comptes) → Enable → Save.

### Facebook (20 min)
1. https://developers.facebook.com → **My Apps → Create app** ; cas d'usage **Authenticate and request data from users with Facebook Login**.
2. **Use cases → Customize** : ajouter la permission `email` (`public_profile` est déjà là). Rien d'autre.
3. **Facebook Login → Settings** : Valid OAuth Redirect URIs = la Callback URL Supabase → Save.
4. **App settings → Basic** : copier App ID et App secret dans Supabase → **Facebook** → Enable → Save.
5. Tant que l'application est en mode **Development**, seuls ses administrateurs et testeurs se connectent : suffisant pour essayer.
   Passer en **Live** demande, dans App settings → Basic : Privacy Policy URL (`/fr/confidentialite/`), User data deletion
   (lien vers les instructions de suppression, `/fr/confidentialite/#suppression`), Terms of Service URL (`/fr/conditions/`), catégorie et icône.
   Ces pages ne sont pas encore en ligne : à publier d'abord. `email` et `public_profile` n'exigent pas de revue de l'application.

### LinkedIn (15 min)
1. LinkedIn exige qu'une application soit rattachée à une **page entreprise** : créer la page « Portolea » si elle n'existe pas (gratuit).
2. https://www.linkedin.com/developers/apps → **Create app** : nom `Portolea`, page LinkedIn Portolea, logo, accepter les conditions.
   Dans la page entreprise, approuver la demande de vérification de l'application.
3. **Products** → **Sign In with LinkedIn using OpenID Connect** → Request access (accordé aussitôt).
4. **Auth** : Authorized redirect URLs = la Callback URL Supabase ; copier Client ID et Primary Client Secret.
5. Supabase → **LinkedIn (OIDC)** → Enable → coller → Save.

## 6. Vérifier, construire, essayer
```
python3 site/verifier_supabase.py
```
Le script dit, avec la seule clé publique, si le projet répond, quels fournisseurs sont activés et si les tables existent.
Puis `python3 site/build.py`, double-clic sur « Ouvrir Portolea.command », **Se connecter** → Google : on revient sur
« Finaliser votre inscription », puis l'espace membre. Dans Supabase, **Authentication → Users** montre le compte ; **Table Editor → profils** son pseudo.
Pour le site en ligne : même build, puis `npx wrangler@4.20.0 pages deploy dist …` (docs/DEPLOIEMENT.md).

## Secrets et entretien
- Les secrets des fournisseurs restent dans Supabase (et dans le gestionnaire de mots de passe), jamais dans le dépôt.
- Le secret Microsoft expire (24 mois au plus) : noter la date, en créer un nouveau avant, le coller dans Supabase.
- Avant l'ouverture au public : pages Conditions et Confidentialité en ligne, Google publié, Facebook en Live.
Puis `db/migrations/035_bourse_retours.sql` (D126 : annonces d'équipier par zone et par mois ou saison, bateau saisi dans l'annonce avec photos dans le bucket public `bateaux`, trimaran, annonces d'essai vues seulement par la vue `annonces_essais` ; essai `db/essais/035_pglite.mjs`). Exécutée le 17/12/2026 par Claude avec le oui du fondateur (« Oui, lance tout »), empreinte SHA-256 vérifiée ; 5 colonnes, 3 vues, bucket public, déclencheurs d'alerte et de Telegram filtrés sur `NOT essai`, aucune écriture accordée sur `essai`, vérifiés en lecture. Puis `db/essais/annonces_essai.sql` (6 membres d'essai, 6 bateaux, 50 annonces) le même jour, empreinte vérifiée : 50 annonces dans `annonces_essais`, 0 dans `annonces_publiques`. À effacer avant la mise en production avec `db/essais/annonces_essai_effacer.sql`.
