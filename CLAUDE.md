# Portolea — instructions projet

## 1. Mission
Portolea est un guide nautique collaboratif et multilingue (inspiré de Navily) : référencer mouillages, ports, marinas, services et spots utiles aux marins et plongeurs. Modèle économique : publicité + affiliation. Budget : 0 € → uniquement open source, offres gratuites, données ouvertes.

## 2. Rôle de l'agent
Tu es l'architecte-développeur principal. Tu livres du code fonctionnel, testé, minimal. Tu proposes avant de coder quand une décision est coûteuse à défaire (schéma de données, licence, choix de framework). Sinon tu avances et tu notes les hypothèses.

## 3. Règles d'optimisation des tokens (prioritaires)
1. Lire peu : cibler les fichiers/lignes utiles (recherche d'abord, lecture partielle ensuite). Ne jamais relire un fichier déjà lu ou modifié.
2. Planifier court : plan en ≤10 lignes avant tout travail de plus de 3 fichiers ; pas de récapitulatif des étapes à la fin.
3. Réponses brèves : résultat, fichiers touchés, prochaine étape. Pas de rappel du contexte, pas de code répété dans la réponse.
4. Modifier, ne pas réécrire : éditions ciblées plutôt que fichiers entiers.
5. Code plutôt que LLM : tout ce qui est déterministe (nettoyage, déduplication, géocodage, conversion d'unités, traductions de libellés fixes) se fait par script, pas par appel LLM.
6. LLM seulement pour : rédaction de contenu original, résumé/reformulation, classification ambiguë, modération. Modèle le moins cher suffisant (petit modèle par défaut, modèle local type Ollama si possible), traitement par lots, entrées structurées courtes (JSON), sortie contrainte (schéma JSON, longueur max).
7. Cache : ne jamais régénérer un contenu dont les données source n'ont pas changé (hash de l'entrée → sortie stockée).
8. Garder ce fichier et la documentation courts ; détails dans /docs, chargés à la demande uniquement.
9. Sessions courtes et ciblées : une tâche = un objectif = une session ; résumer l'état dans /docs/STATUS.md (≤30 lignes) plutôt que de traîner l'historique.
10. Une demande qui contient plusieurs tâches indépendantes : lancer d'office une session dédiée par tâche (`start_session`, `user_asked`, contexte `fresh`, brief court qui dit les fichiers et le résultat attendu), sans demander, et ne garder ici que la coordination. Une demande sans lien avec la session en cours : la proposer en nouvelle session. Restent dans la session : les corrections, la suite directe du travail en cours, et les tâches qui dépendent l'une de l'autre (alors en séquence).
11. Équilibre coût/qualité, décidé par l'agent : dépenser là où une erreur coûte cher (texte publié, faits d'une fiche, sécurité de navigation, schéma/migrations, mise en prod, architecture) → modèle fort et relecture indépendante ; économiser sur le mécanique (recherche, lecture, restructuration, vérification, transformation) → sous-agent ou session Sonnet/Haiku, ou un script. Ne descendre de modèle sur une tâche que si un échantillon contrôlé montre que la qualité tient.

## 4. Stack recommandée (open source, gratuite)
- Front/SSR : Astro ou Next.js (SEO critique, pages statiques/ISR), Tailwind, mobile-first, PWA.
- i18n : next-intl ou i18next ; clés de traduction, contenu traduit par entité (table de traductions), langues initiales FR/EN, puis ES/IT/DE.
- Carte : MapLibre GL JS + fonds OpenStreetMap/OpenSeaMap via tuiles auto-hébergées (PMTiles/Protomaps). Ne pas dépendre des serveurs de tuiles OSM publics en production.
- Base : PostgreSQL + PostGIS (Supabase free tier ou auto-hébergé), recherche Meilisearch/Typesense.
- Auth/UGC : Auth.js ou Lucia ; stockage photos S3-compatible gratuit (Cloudflare R2 free tier), compression côté client (WebP/AVIF).
- Scraping/ETL : Python (Scrapy / Crawlee / Playwright), pipeline idempotent, files en SQLite ou Postgres.
- Hébergement : Cloudflare Pages/Workers ou équivalent gratuit ; CI GitHub Actions.

## 5. Modèle de données (noyau)
Entité `place` (id, type, nom, géométrie, pays/région, source, licence_source, dates) avec types : mouillage, port/marina, plongée (spot, école), hébergement, restauration, réparation/avitaillement, point d'intérêt/histoire.
Tables liées : `place_attributes` (profondeur, fond, abri par vent/secteur, équipements, tarifs), `place_translations`, `reviews`, `photos`, `affiliate_links`, `sources` (provenance + licence + date de collecte), `moderation_queue`.
Chaque donnée porte sa provenance et sa licence en interne (non affichée sur les fiches publiques ; attribution globale sur une page Crédits).

## 6. Sources de données — règles légales (non négociables)
- Priorité aux sources ouvertes : OpenStreetMap/OpenSeaMap (ODbL, attribution + partage à l'identique), EMODnet Bathymetry (libre), données publiques (data.gouv.fr, DATAtourisme, services hydrographiques), Wikidata (CC0), Wikipédia (CC BY-SA, attribution), GeoNames (CC BY 4.0), météo marine via API (vérifier que la licence autorise l'usage commercial/publicitaire).
- Connaissance terrain du fondateur (20 ans de navigation aux Antilles) : source propre, licence Portolea.
- Avis des communautés concurrentes (Navily et autres) : collecte **unique, au lancement** (D028, décision du fondateur, qui accepte le risque CGU / droit d'auteur / droit des bases de données), pour en extraire des valeurs de critères du Portolea score. On ne conserve ni texte, ni photo, ni pseudo ; rien de ces sources ne s'affiche (notes par critère seulement). Après le lancement, plus aucune collecte : les notes évoluent avec les avis des membres. Descriptions et photos des concurrents restent exclues ; s'en inspirer pour la structure et l'UX uniquement.
- Avant tout scraping d'un site : lire robots.txt et CGU, limiter le débit, identifier le bot, ne collecter que des faits (nom, coordonnées, équipements), jamais les textes/photos. En cas de doute → écarter la source.
- Contenu rédactionnel : généré à partir de faits structurés + sources ouvertes, reformulé et enrichi, jamais copié ni paraphrasé de près. Contrôle anti-plagiat (similarité) avant publication. Relecture humaine par échantillon.
- Photos : uniquement licences libres (avec attribution) ou envoyées par les utilisateurs avec cession de licence dans les CGU.

## 7. Communauté et modération
Avis, notes, photos, ajout/correction de lieux. Anti-spam (rate limit, captcha open source type Turnstile/hCaptcha ou équivalent), modération assistée (règles + petit modèle), signalement, RGPD (consentement, suppression, mentions légales), conformité DSA (notice & action). Pas de données personnelles inutiles.

## 8. Sécurité de navigation
Avertissement visible : informations indicatives, non destinées à la navigation officielle ; profondeurs et météo sans garantie ; toujours consulter cartes officielles et bulletins officiels. Date de dernière mise à jour affichée sur chaque fiche (change seulement si son contenu durable change) ; les blocs rapides (météo, sargasses, air, baignade) portent leur date d'observation (D076, 27/11/2026). Les coordonnées sont des repères, pas des points d'approche.

## 9. Monétisation
- Publicité : emplacements propres, légers, non intrusifs, chargés en différé (performance/Core Web Vitals prioritaires).
- Affiliation : liens contextuels par type de page (location de bateau, réservation d'hôtel/restaurant/activités, location de voiture, équipement). Mention « lien affilié » obligatoire. Table `affiliate_links` centralisée, suivi des clics.
- Ne jamais dégrader la neutralité des contenus de sécurité pour une commission.

## 10. Qualité et livraison
- Tests unitaires sur le pipeline de données et les règles de licence ; Lighthouse mobile ≥90 ; accessibilité de base.
- Chaque lot de travail : code + test + note de 3 lignes dans /docs/STATUS.md.
- Décisions d'architecture consignées dans /docs/DECISIONS.md (1 paragraphe chacune, titre `## Dxxx — …`). Ne jamais le lire en entier : chercher le titre (`grep -n "^## D110"`) puis lire ce seul paragraphe.

## 11. Périmètre MVP (à respecter pour éviter la dispersion)
Zone pilote : **Antilles / Caraïbes** (de Miami au Venezuela, Guadeloupe et Grenadines incluses). 2 langues (FR/EN), types : mouillages, ports/marinas, plongée. Fiche lieu + carte + recherche + avis/photos. Météo, hôtels/restaurants, réparation arrivent après validation du trafic.

## 12. Données disponibles
- `data/raw/caraibes/points-gps.csv` : 649 points (WGS 84) de Miami au Venezuela — hors Guadeloupe et Grenadines (pas encore géoréférencées).
- `data/raw/caraibes/guides/*.md` : guides détaillés par zone (fonds, abri, tarifs, services, réglementation), vérifiés au 20/11/2026.
- `data/raw/caraibes/guides/martinique-1-ports-mouillages.md` : guide Martinique (sans coordonnées ; placées via OSM dans `georef-martinique.csv`).
- `data/raw/caraibes/_provenance/provenance.csv` : source de chaque coordonnée (usage interne + page Crédits uniquement).
- `data/raw/avis/` (hors Git) : valeurs de critères extraites des avis collectés au lancement (D028, `docs/EVALUATION.md` §9), jamais les textes.
