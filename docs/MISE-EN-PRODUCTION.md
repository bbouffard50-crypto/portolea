# Mise en production de portolea.com

Plan ouvert le 27/11/2026. [C] = Claude, [F] = fondateur (création de compte, paiement, confirmation e-mail, informations légales).
Rien n'est mis en ligne sans le « go » du fondateur à l'étape 5 (recette) et à l'étape 6 (bascule).

## État de départ
- Domaines portolea.com et portolea.app (Cloudflare Registrar, renouvellement auto le 25/11/2027). Projet Pages `portolea` vide ; `portolea-binaires` en ligne (noindex).
- Dépôt privé `bbouffard50-crypto/portolea`, tâche de nuit prête (`PUBLICATION_AUTO=non`). Workflows `avis-membres` et `flotte` en échec (secrets absents).
- Supabase `portolea` (Paris), migrations 001–015 exécutées ; Site URL `http://localhost:8000` ; Google en mode test, Meta en mode développement.
- Pages légales : identité de l'éditeur, hébergeur et date d'entrée en vigueur « à compléter ». Lot D080 non commité.

## Décisions du fondateur (27/11/2026, D082)
- D080 entre dans la v1.
- Deux environnements permanents : **dev** (`dev.portolea.com`, noindex, réservé par Cloudflare Access) reçoit chaque commit de `main` ;
  **prod** (`portolea.com`, référencé) ne reçoit que ce qui a été promu depuis dev (étiquette Git `prod`, sur l'accord du fondateur).
  La tâche de nuit reconstruit le commit étiqueté `prod` avec les données du jour : les données se mettent à jour seules, le code jamais sans promotion.
  Le contenu que le fondateur valide (admin, mail du jour) part en production à chaque enregistrement (D094).
- Éditeur : le fondateur à titre personnel (pas encore de société). À revoir avant la première publicité ou affiliation (micro-entreprise).
- Surveillance : être alerté sur le téléphone si le site tombe ou si des erreurs apparaissent, et que Claude lise ces erreurs pour corriger.

## 1. Version 1 figée [C]
- [x] D080 commité (d02fa3a).
- [x] Tests verts le 27/11 : site 363, ETL 248, admin 55 (deux tests recalés sur l'agenda daté).
- [x] Build depuis une copie propre de `main` (identique à celui de la tâche de nuit) ; liens internes morts = 0 (robot de recette, 03/12 : 5 016 pages).
- [x] Lighthouse mobile ≥ 90 (perf, accessibilité, SEO, bonnes pratiques) sur accueil, île, fiche, carte, itinéraire. Recette du 04/12 : 90 à 100 partout (performance 90 au plus bas, itinéraire).
- [ ] Étiquette Git `v1.0.0` sur le commit publié.

## 2. Légal et conformité
- [x] [F] Éditeur anonyme non professionnel (LCEN) ; contact par la page Contact.
- [x] [F] Responsable du traitement : Benoit Bouffard (politique de confidentialité) ; transferts hors UE (DPF ou clauses types) ; signalements gardés un an après traitement (purge quotidienne, migration 018) ; médiateur sans objet (non professionnel).
- [ ] [C] À la micro-entreprise : identité dans les mentions légales, médiateur de la consommation.
- [x] [C] « Sauvegardes techniques 7 jours » de la politique : corrigé le 03/12 (30 jours, chiffrées ; GitHub ajouté aux prestataires), 5 langues.
- [x] [C] Mentions légales (Cloudflare, Inc. ; Supabase Pte. Ltd., contractant d'après supabase.com/terms) et éditeur des CGU.
- [ ] [C] Date d'entrée en vigueur des CGU : posée le jour de la bascule (étape 6).
- [ ] [C] Vérifier : bandeau cookies (GA4 seulement après accord), lien « Cookies », export et suppression du compte, point de contact DSA, avertissement de navigation.
- [x] [C] Registre RGPD des traitements (`docs/RGPD.md`, usage interne) et liste des sous-traitants (03/12).

## 3. Sécurité
- [ ] [F] Double authentification sur Cloudflare, GitHub, Supabase, Google, Meta, Resend.
- [x] [C] En-têtes écrits par `build.securite` : HSTS (sans preload), nosniff, SAMEORIGIN, Permissions-Policy, CSP en rapport seulement (scripts en ligne par empreinte).
- [x] [C] CSP passée en mode bloquant après une recette sans violation dans la console (07/12/2026 : recette du 04/12 sans violation sur 16 pages, GA4 vérifié sur portolea.com).
- [x] [C] Cloudflare (27/11, portolea.com et portolea.app) : SSL Full (strict), Always HTTPS, TLS ≥ 1.2, surveillance des certificats émis (e-mail), DNSSEC en attente de l'enregistrement DS (automatique). HSTS de Cloudflare laissé éteint : `_headers` le pose, un doublon serait fusionné.
- [ ] [C] Jetons API à droits minimaux (revue des jetons Cloudflare et GitHub).
- [x] [C] Conseiller de sécurité Supabase lu (27/11) : 1 erreur, 52 avertissements, 4 infos. Appel anonyme de `valider_marque` refusé (vérifié). Tables internes sans règle = verrouillées (voulu). Mot de passe compromis : sans objet (connexion OAuth seulement).
- [x] [C] Migration `017_durcissement.sql`, exécutée et vérifiée le 27/11 : `search_path` figé (9 fonctions), fonctions de déclencheur retirées de l'API (13).
- [x] [C] Migration `018_membres_publics.sql` (accord du fondateur), exécutée et vérifiée le 27/11 : la vue ne montre plus que les auteurs d'un avis publié.
- [ ] [C] `pg_net` installé dans `public` (D083) : à déplacer dans `extensions` avec son propriétaire de lot.
- [x] [C] Clé `service_role` absente de `dist/` et de `site/assets/` (recherche de la valeur, 27/11).
- [ ] [C] Limites des formulaires vérifiées en recette.

## 4. Services tiers en mode production
- [ ] [C] Supabase : Site URL `https://portolea.com`, URL de redirection, e-mails d'authentification.
- [ ] [C/F] Google OAuth publié (domaine vérifié, liens confidentialité/CGU) ; Meta en mode Live (URL de suppression des données) ; Microsoft, LinkedIn.
- [x] [C] KV `RECHERCHES`, `CONTACTS` liés (production et dev) ; Worker `portolea-courrier` déployé (DESTINATAIRE posé) et lié `COURRIER` ; Email Routing actif, adresse du fondateur vérifiée (03/12). `ALERTES` sans objet : aucune fonction ne le lit.
- [x] [C/F] Resend : domaine vérifié (DKIM `resend._domainkey`, DMARC `p=none`) ; un envoi de `notifications@portolea.com` accepté le 02/12 (200).
- [ ] [C] Secrets du projet Pages et du dépôt (liste dans `DEPLOIEMENT.md`) ; workflows de nuit au vert. 03/12 : `SUPABASE_URL`, `SUPABASE_SERVICE`, `RESEND_CLE`, `VERIFICATION_EXPEDITEUR`, `GITHUB_DEPOT` posés sur production et dev par le workflow `configurer-pages.yml`  ; `GITHUB_JETON` aussi (jeton à grain fin « portolea-flotte », dépôt portolea seul, Actions en écriture, expire le 03/12/2027 ; secret `FLOTTE_JETON`). Reste : workflows de nuit au vert.
- [ ] [C] Météo et AIS planifiés (GitHub Actions) vers `portolea-meteo` ; budget de minutes Actions vérifié (2 000 min/mois en privé). 03/12 (go du fondateur) : `portolea-meteo` (753 prévisions) et `portolea-frequentation` (78 zones, positions brutes jamais publiées) en ligne ; secret `AISSTREAM_CLE` et variables `PORTOLEA_METEO`, `PORTOLEA_FREQUENTATION` posés ; workflow `meteo-ais.yml` à commiter pour la planification. Budget : l'écoute AIS seule prend ~900 min/mois.

## 5. Environnement dev et recette — go du fondateur requis pour le premier déploiement
- [x] Essai à blanc de « Site de nuit » (27/11, exécution n° 3, 3 min 12 s) : dev construit sans publier, prod sautée (pas d'étiquette).
- [x] [F] Cloudflare Zero Trust activé (offre Free, équipe `divine-limit-12cc`), 27/11.
- [x] [C] Access (27/11) : application « portolea - Cloudflare Pages » sur `*.portolea.pages.dev` et `dev.portolea.com`, règle « Allow Members » (membres du compte), code à usage unique par e-mail. Vérifié : un inconnu reçoit 302 vers la page de connexion.
- [x] [C] Supabase : URL de redirection `https://dev.portolea.com/**` (connexion des membres sur dev), 03/12.
- [x] [C] Premier déploiement dev (go du fondateur, 27/11) : « Déployer dev » (6bfa487, 2 min 47 s), domaine `dev.portolea.com` dans Pages, CNAME `dev` → `dev.portolea.pages.dev`, `PUBLICATION_DEV=oui`. Vérifié : 302 vers la connexion Access.
- [x] [C] Défaut corrigé : une variable de dépôt absente arrive vide sur GitHub ; le build la prenait pour réglée (plus de noindex, canoniques vides, météo lue à la racine). `or` au lieu d'une valeur par défaut, test `test_variables_vides`.
- [x] [C] `portolea.pages.dev` (production publiée le 27/11 avant D082, public et sans noindex à cause de ce défaut) réservé par Access sur l'accord du fondateur (27/11) ; vérifié : 302 vers la connexion, déploiements par hachage compris. À garder après la bascule (évite un double du site). `portolea-binaires.pages.dev` reste public (photos et fonds de carte lus par le build, D076).
- [x] [C] Actions en Node 20 dépréciées (checkout, cache, setup-python v4/v5) : passer aux versions suivantes. 07/12 : checkout v7, setup-python v7, setup-node v7, cache v6, upload-artifact v7.
- [x] Workflows (27/11) : `construire.yml` réutilisable ; nuit = main → dev et `prod` → prod ; `dev.yml` à la demande ; `promouvoir.yml`. Pas de déploiement à chaque push (l'admin en ligne commite à chaque enregistrement ; 2 000 min/mois d'Actions). GA4 coupé sur dev et aperçus (test).
- [x] Supabase : URL de redirection de dev ajoutées (même base, comptes de test), 03/12.
- [x] [C] Recette outillée (D087, `docs/RECETTE.md`) : robot bloquant dans « Promouvoir en production », agent `recette`, procès-verbal ; jeton Access et compte de test posés (02-03/12).
- [ ] Déployer la v1 sur dev ; essais : 5 langues, 404, redirections, carte (réponses 206), recherche, fonctions `/api/*`, connexion par chaque fournisseur, avis + photo, contact (e-mail reçu), alerte de modération, itinéraire (PDF, GPX), mobile 375 px.
- [ ] Procès-verbal de recette dans ce fichier ; le fondateur valide.

## 6. Bascule — go du fondateur requis
- [x] Rattacher `portolea.com` et `www` (www → apex en 301), `portolea.app` → `portolea.com` (301). Vérifié le 07/12.
- [x] `PORTOLEA_URL=https://portolea.com` : noindex levé, canoniques, `sitemap.xml`, `robots.txt` ; rebuild et déploiement.
- [ ] Search Console et Bing Webmaster (DNS TXT), sitemap soumis ; événements clés GA4 marqués. GA4 (07/12) : `itineraire_genere`, `sign_up`, `contact_envoye` marqués ; restent `avis_envoye`, `suggestion_envoyee` (jamais reçus par GA4).
- [ ] IndexNow (Bing, donc ChatGPT) : clé et envoi prêts (`etl/indexnow.py`, étape de `construire.yml` après chaque publication en prod) ; au lancement, un premier envoi complet : `PORTOLEA_URL=https://portolea.com python3 etl/indexnow.py --tout` (D084).
- [ ] `PUBLICATION_AUTO=oui` ; essai à blanc de retour arrière (Pages → déploiement précédent). `PUBLICATION_AUTO=oui` vérifié le 07/12 (nuit #13 verte) ; reste l'essai de retour arrière.

## 7. Surveillance
- [x] [C] Worker `portolea-sentinelle` (cron 5 min, offre gratuite) : accueil, une fiche, une tuile, `/api/*`, âge de la météo ; alerte ntfy + e-mail au 2e échec, message de rétablissement. Déployé le 03/12 sur dev (jeton Access) ; `SITE` → portolea.com à la bascule, secrets CF_ACCESS_* à retirer. Sujet ntfy : `~/.portolea/ntfy-sujet.txt`.
- [ ] [F] Installer l'application ntfy sur le téléphone et s'abonner au sujet privé (2 min, guidé).
- [ ] [C] Journal d'erreurs : erreurs JavaScript des visiteurs et des fonctions `/api/*` envoyées à `/api/erreur` (sans donnée personnelle, regroupées par empreinte, plafonnées) → KV ; alerte si une erreur nouvelle ou en rafale ; `etl/erreurs.py` les exporte pour que Claude les lise et corrige.
- [ ] [C] Sonde externe UptimeRobot (compte gratuit, à créer par le fondateur) : voit aussi une panne de Cloudflare.
- [ ] [C] Cloudflare Web Analytics (Core Web Vitals, sans cookie) ; notifications GitHub des workflows en échec.
- [ ] [C] Quotas surveillés chaque semaine : Supabase (500 Mo base, 1 Go fichiers, 50 000 MAU), KV, Resend, DeepL, minutes Actions.

## 8. Sauvegardes et reprise
- [ ] [C] `pg_dump` Supabase chaque nuit, chiffré, conservé 30 jours (artefact GitHub) + copie hebdomadaire sur le Mac ; photos du stockage Supabase de même. 03/12 : `sauvegarde.yml` (pg_dump 17 par le pooler, fichiers du stockage, chiffrement CMS pour `.github/sauvegarde-cert.pem`, clé privée `~/.portolea/sauvegarde-cle.pem`) ; attend le secret `SUPABASE_DB_MOT_DE_PASSE`. Copie sur le Mac : plus tard.
- [ ] [C] Essai de restauration dans un Postgres local ; durée notée. Fait chaque nuit par `sauvegarde.yml` (Postgres 17 vide, lignes de chaque table recomptées) dès le premier passage.
- [ ] Code : Git ; binaires : `portolea-binaires` + Mac.

## 9. Exploitation
- [x] [C] `docs/EXPLOITATION.md` (03/12) : contrôles quotidiens/hebdo/mensuels, procédures d'incident (site en panne, connexion cassée, spam, signalement DSA, fuite de secret), échéances (domaines, jetons, apps OAuth), retour arrière.
