# Outil d’administration (D004, validé)

## Admin simplifiée (D141, 23/12/2026)
Six entrées de menu, les écrans d'expert derrière « Outils » ; la page et ses scripts changent, pas les API ni les données.
- **Aujourd'hui** (`accueil.js`, page d'ouverture) : avis à relire, photos à valider, lieux et corrections proposés, signalements, avis qui
  contredisent une fiche ; état du site (changements pas encore sur portolea.com, vérification automatique, bouton Publier) ; sites sources en
  retard, annuaires à faire par le fondateur, envois de la campagne du jour, photos envoyées en cours de publication. Une ligne à zéro : « rien à faire ».
- **Fiches** (`vue-carte`, admin.js) : liste (recherche, pays, type, publication) et carte ; une fiche = sections dépliables Identité, Position,
  Photos et vidéos, Texte (description, activités), Infos pratiques (l'ancien « En bref » et les services du port), Sources, Note interne ;
  « Enregistrer » collant en bas. Photos, vidéos et infos pratiques s'enregistrent aussitôt, le reste avec « Enregistrer ».
- **Communauté** : À traiter (`vue-moderation`, l'ancien « À valider », avec en bas les avis qui contredisent une fiche), Avis (historique par statut), Membres (deux filtres).
- **Publier** (`vue-publications`) : portolea.com et le site d'essai, « Mettre à jour le site d'essai » (`construire`) et « Publier sur portolea.com » (`p-promouvoir`), historique sous « Détails ».
- **Campagne** : Envois, Retours (`vue-retours`, D143 : ce qu'on nous dit hors du site, notre réponse, la suite donnée), Annuaires, Concurrents (`vue-concurrents`, D140 : ce que les plaisanciers citent), Partenaires et concurrents (`vue-partenaires`, D145 : dernière et prochaine action par acteur), Clics vers les partenaires.
- **Outils ▾** : tableau d'édition en série (`vue-tableaux`), importer / exporter des fiches (fenêtre `d-import`), tracés Google Earth à rattacher, surveillance des sites sources (`vue-sources`), ajouter un point sur la carte, se déconnecter.
Chaque écran garde `vue-<nom>` et `voir-<nom>` et se recharge à l'événement `<nom>` que `basculer()` émet à chaque ouverture. Téléphone : le menu passe en bas
(Aujourd'hui, Fiches, Communauté, Publier, Plus), les tableaux `a-table--cartes` deviennent des cartes. Le reste de ce document décrit les écrans un à un.

## Version locale (D015, en service)
Double-clic sur `Administrer Portolea.command` (ou `python3 site/serveur.py admin`) : l'admin s'ouvre sur http://localhost:8000/admin/, servie par le serveur du site (`python3 admin/serveur.py` la sert seule sur 8003). Identifiant et mot de passe (10 caractères au moins) se choisissent à la première ouverture ; empreinte PBKDF2 dans `data/admin/acces.json` (hors Git), à supprimer pour en changer. Session de 12 h (cookie HttpOnly), perdue au redémarrage du serveur ; 5 essais manqués par minute au plus.
- **Tableaux** (vue d'ouverture) : Îles et zones, Ports et marinas, Mouillages ; colonnes nom, point GPS (pas pour les îles),
  photos, vidéos, description, activités, en bref, publication. Les cellules se modifient sur place (ligne surlignée), puis
  « Enregistrer n lignes » ; une ligne fausse bloque l'envoi et le message la nomme. Description vide : le texte tiré des guides
  s'affiche en gris et reste sur la fiche. Photos et vidéos, « en bref » (pictos du mouillage, D016, ou services du port)
  s'ouvrent dans une fenêtre et s'enregistrent aussitôt.
- Photos envoyées depuis le Mac (JPEG, PNG, WebP, HEIC) : redressées, copiées sans métadonnées (position GPS de l'appareil
  comprise), réduites en WebP, en tête de galerie, créditées « Photo <auteur> ». Originaux (`data/raw/photos/`) et WebP hors Git,
  comme les photos libres : garder ses originaux. Vidéos : lien YouTube, trois au plus, publiques et intégrables (clé de `.env`).
- **Exporter n fiches** télécharge la liste affichée, filtres compris (tableau ouvert, pays, recherche ; sur la carte, ses
  filtres), par exemple `portolea-mouillages-martinique-<date>.json` ; « tout exporter » prend toutes les fiches. Le fichier JSON donne lieux et zones avec nom,
  position, publication, description, activités, services des ports, bref des mouillages, liens des vidéos, plus « info » en
  lecture seule (pays, adresse, crédits des photos, texte des guides), « fiche » (le contenu de la page publiée : résumé, en bref, passage du guide, rubriques du mouillage, faits du web, services et documents du port, réglementation, voisins, questions, photos avec le lien de l'image, vidéos ; pour une zone, sa page, ses escales et ses médias) et « aide » (valeurs permises). **Importer** relit ce fichier
  modifié : aperçu des changements fiche par fiche, puis « Appliquer » ; un champ absent garde sa valeur, une fiche sans clé devient
  un nouveau point (brouillon par défaut), un nom déjà présent dans la même zone est refusé, une seule fiche fausse bloque tout.
  Les photos ne passent pas par le fichier.
- **Google Earth** : « Importer » accepte aussi le .kml / .kmz exporté de Google Earth (Fichier › Exporter en fichier KML).
  Chaque polygone nommé comme un lieu va à sa zone de mouillage (plusieurs polygones possibles), chaque point nommé à ses
  **repères**, autant que voulu, le genre lu dans le nom (Ponton…, Bouée…, Épave…, Plongée…, Plage…, Carburant…, sinon Repère).
  Un tracé sans nom (« Polygone sans titre »), d'un lieu inconnu ou ambigu n'est plus perdu : il attend dans l'onglet
  **À rattacher** de la carte (en orange ; bouton « n tracés Google Earth à rattacher » dans les tableaux), où on le rattache
  à un lieu proche, en fait un nouveau mouillage (brouillon) ou l'écarte. Réimporter le même fichier ne ramène ni les tracés
  rattachés (ils retournent à leur lieu) ni les tracés écartés. Les repères s'affichent tous sur la fiche, et l'export les donne.
- **Carte** : onglet **Lieux** : chercher et filtrer (pays, type, position, publication), cliquer un lieu dans la liste ou sur la carte, modifier, « Enregistrer ». Repère magenta à glisser ; un lieu sans position se place d'un clic sur la carte.
- Onglet **Îles et zones** : nom, rattachement, texte de présentation (une ligne vide sépare deux paragraphes).
- **Ajouter un point** puis clic sur la carte : île la plus proche proposée, créé en brouillon.
- **Mettre à jour le site** traduit d'abord les blocs nouveaux ou modifiés dans les langues déjà ouvertes (`etl/traduire.py`, D043 : une langue est ouverte dès que `data/traductions/<lg>.csv` existe), puis relance `site/build.py` (une dizaine de secondes) ; le site se consulte avec `Ouvrir Portolea.command`.
- **Sources** : chaque collecte extérieure déclarée dans `admin/sources.py` (scripts, sorties, pages touchées, planification), son dernier passage (date des fichiers, ou journal `data/admin/executions.jsonl` si lancée par `python3 etl/lancer.py <script>.py`), son bilan, ses pages et son prochain passage. Un nouveau script de collecte s'y déclare (test `admin/tests/test_sources.py`).
Fenêtre « En bref » d'un port : le formulaire du référentiel port (D052, le même que localhost:8004/ports).
Fichiers : `data/admin/corrections.json` (lieux, îles, description, activités), `data/review/attributs-ports.csv` (ports au référentiel, D052 ; les cinq services du bandeau y sont des colonnes `svc_*`),
`data/review/attributs-mouillages.csv` (en bref, D016), `site/contenu/photos-escales.json` et `videos-escales.json` (médias, îles comprises).
La fiche rédigée de Tyrrel Bay garde ses textes et photos dans `site/contenu/lieux/tyrrel-bay.json`. Changer un lieu d'île change l'adresse de sa fiche : relancer ensuite `etl/plan_port.py` et `etl/points_osm.py escales` pour retrouver son plan et ses repères OSM. Le texte d'une île qui partage la page de son pays (Dominique…) se saisit sur le pays.

## En ligne (D081, GitHub Codespaces) — arrêté le 13/12/2026
Codespace « expert yodel » arrêté (pas supprimé) : l'admin en ligne est admin.portolea.com (D096, ci-dessous). Il se rallume
d'un clic (github.com/codespaces) pour l'agent « Compléter » ; sans usage, GitHub le supprime de lui-même (rien n'y est gardé hors Git).
Ouvrir : github.com/bbouffard50-crypto/portolea → Code → Codespaces → ouvrir (ou créer) le codespace ; l'onglet « Admin »
s'ouvre seul (sinon onglet Ports → 8003), « Site (aperçu) » sur 8000 une fois le site construit (2 à 3 min).
Une fois : secrets GitHub → Settings → Codespaces → Secrets, accès au dépôt portolea, noms et rôles listés dans
`.devcontainer/devcontainer.json` (`PORTOLEA_ADMIN_ACCES` = contenu de `data/admin/acces.json`) ; dans le terminal du
codespace, `claude` pour se connecter (traduction, agent). Chaque enregistrement est commité et poussé sur main ;
journaux `/tmp/admin.log`, `/tmp/site.log`, `data/admin/push.log`. Compte GitHub : clé d'accès ou application de codes.

## Admin sur Cloudflare (D096, validé le 11/12)
Lots, le plus utile d'abord ; l'admin du codespace reste en service jusqu'au dernier. Chaque lot : tests + note dans STATUS.md.
0. Socle : Worker `portolea-admin` + `admin.portolea.com`, Access (code e-mail, adresse du fondateur), vérification du jeton Access,
   mot de passe actuel, secrets (Supabase service, jeton GitHub fin à créer par le fondateur). Mesure du coût du mot de passe (10 ms).
1. À valider, Avis, Membres : `moderation.py` et `membres.py` refaits en JS (Supabase direct), export → « Avis des membres ».
   Puis la comparaison « avant → après » des notes (`site/evaluation.py` en JS, tests croisés Python/JS).
2. Édition des fiches : instantané Python dans dev.yml, Tableaux, Carte, Îles et zones, En bref, services, écarts ; commits par l'API.
3. Publication : « Mettre à jour le site », vue Publications, « Mettre en production », Sources.
4. Rare et lourd : import/export JSON et KML, tracés à rattacher, photos et vidéos, photo d'avis vers la fiche. Puis arrêt du codespace.
Lot 0 en service (11/12) : `admin/cloudflare/` (worker.js, wrangler.toml, copier.sh qui ne copie que la page et ses scripts).
Déployer : `cd admin/cloudflare && npx wrangler@4.20.0 deploy`. Secrets (`wrangler secret put`) : ACCESS_EQUIPE (`divine-limit-12cc`),
ACCESS_AUD (application Access « Admin Portolea (D096) »), ADMIN_COURRIEL, ADMIN_IDENTIFIANT, ADMIN_SEL, ADMIN_EMPREINTE_H (SHA-256 de
l'empreinte de `data/admin/acces.json`), CLE_SESSION (changer la clé déconnecte tout le monde). Nouveau mot de passe : refaire
`acces.json` sur le Mac, puis remettre ADMIN_SEL et ADMIN_EMPREINTE_H. Pas de limite d'essais dans le Worker (pas de stockage) :
Access ne laisse arriver que l'adresse du fondateur.
Lot 1, première moitié (12/12) : À valider, Avis, Membres en ligne (`supabase.js` = moderation.py + membres.py, secrets SUPABASE_URL et
SUPABASE_SERVICE). Noms des lieux, libellés et valeurs du fondateur : instantané pris au déploiement (`instantane.py`, lancé par
copier.sh) ; déployer depuis un dépôt à jour. Un avis publié compte dans les notes après l'export de la nuit (Avis des membres).
Lot 1, seconde moitié (12/12) : comparaison « avant → après » et écarts à arbitrer (`evaluation.js`, la part « avis » de
site/evaluation.py). La part « fiche » (critere(), avis officiel, faits, poids du fondateur) est calculée par le Python dans
l'instantané (`fiches`, `score`) ; les avis publiés sont lus en direct dans Supabase. Arrondis de Python reproduits (`arrondi`).
Restent dans le codespace : Garder / Adopter un écart et accepter un lieu proposé (lot 2), photo d'avis vers la fiche (lot 4).
Tests croisés JS/Python (13) : mêmes réponses Supabase, et 500 avis au hasard sur des fiches réelles pour le score.
Lot 2a (12/12) : Tableaux, Carte, Îles et zones en ligne (`fiches.js` = corrections.py + etat/enregistrer_* de serveur.py).
`data/admin/corrections.json` se lit et s'écrit sur GitHub (main, API contents, secret GITHUB_JETON : jeton fin du fondateur,
Contents et Actions en écriture sur `portolea` seul ; régénéré le 13/12/2026 sans date d'expiration, révocable sur
github.com/settings/personal-access-tokens « Admin Portolea Cloudflare » ; en cas de fuite : Regenerate, puis `wrangler secret put GITHUB_JETON`).
Chaque enregistrement est un commit « Admin en ligne : … » : contenu.yml met la production à jour, comme depuis le codespace.
Sources des lieux, adresses des pages et tableaux (texte automatique, bref, médias) : instantané du déploiement ; une fiche
publiée après le déploiement n'a son lien « Fiche ↗ » qu'au suivant. Services des ports cachés (lot 2b). Fichier réécrit octet
pour octet comme le Python (tests `fiches.test.mjs`, 5). Écart repris tel quel du Python : un ancien champ « ponton » donne aussi
sa position au lieu (corrections.py réutilise lon, lat).
Vidéos (ajouter par lien, retirer) et ordre des photos (retirer, mettre en tête), avancés du lot 4 à la demande du fondateur
(12/12) : `medias.js` = medias.py, commits sur site/contenu/{photos,videos}-escales.json, secret YOUTUBE_CLE ; tests
`medias.test.mjs`. Envoyer une nouvelle photo reste au lot 4 (conversion d'image).
Lot 2b (13/12) : En bref, services des ports, écarts Garder / Adopter / Attendre (`bref.js`, `csv.js`). Le formulaire
« En bref » de chaque fiche est rendu par le Python au déploiement (`genere/bref/`, servi au Worker seul) ; le Worker y pose les
valeurs du moment (colonnes du fondateur des CSV, descriptions, corrections lues sur GitHub). Un enregistrement = un commit
(API Git : CSV, descriptions.csv, corrections.json, arbitrages.json ensemble) ; seule la ligne touchée est réécrite, comme
ecrire() la refait. Tests `bref.test.mjs` (2, ~20 s) : mêmes réponses et mêmes fichiers que le Python sur des CSV normalisés.
Limites : score et textes du formulaire, fiches des écarts : instantané du déploiement (un écart déjà adopté est masqué).
`instantane.py` prend ~4 min (753 formulaires).
« Compléter avec l'agent » est caché en ligne (`etat.agent = false`) : l'agent `claude` tourne avec l'abonnement du fondateur, sur le Mac ou le codespace seulement (0 €).
Lot 3 (13/12) : « Mettre à jour le site » pousse main sur `deployer-dev` ; vue « Publications » et « Mettre en production »
(`publier.js` = publications.py par l'API GitHub : dev-commit.txt de `donnees`, étiquette `prod`, docs/recettes sur main,
Actions). Le Worker revérifie la recette verte du commit de dev, puis refait la branche `promouvoir` (D087 inchangée).
Lecture comparée au Python sur le vrai dépôt le 13/12 (identique) ; boutons testés sur un faux GitHub (`publier.test.mjs`, 2).
Lot 4a (13/12) : import Google Earth (.kml, .kmz dézippé par DecompressionStream), « À rattacher » (rattacher, créer, écarter),
lieu proposé → colonnes du fondateur (`reporter`), vue « Sources » (instantané du déploiement, `genere/sources.json`) : `traces.js`.
Tests `traces.test.mjs` (2) : mêmes aperçus et mêmes fichiers que zones_mouillages.py, serveur.trace et proposition.reporter.
Écart connu : un sommet sur un degré rond s'écrit -61 (JS) au lieu de -61.0 (Python), même valeur.
Lot 4b (13/12) : export et import d'un fichier de fiches (`echange.js`). L'export part de l'instantané (`genere/export/`, parties
d'une soixantaine de fiches : texte des guides et contenu des pages en lecture seule) ; formulaire, vidéos, crédits, services et bref
sont relus sur GitHub (bref et services repris de l'instantané si la ligne du CSV n'a pas bougé). La page demande les parties une à
une (10 ms de CPU par requête) et assemble le fichier ; le codespace rend toujours le fichier entier. L'import : un commit
(corrections, deux CSV, vidéos). Tests `echange.test.mjs` (2) : même export, mêmes aperçus, mêmes erreurs et mêmes fichiers que le
Python. Écart connu : un lieu créé depuis le déploiement n'a pas « texte_des_guides » dans l'export.
Mesuré sur Cloudflare le 13/12 (wrangler tail) : 29 parties, toutes « ok », CPU jusqu'à 18 ms (tolérées au-delà des 10 ms).
Lot 4c (13/12) : envoyer une photo et « photo d'un avis → fiche » en ligne. La page réduit la photo (1920 px, JPEG redressé ;
un HEIC illisible par le navigateur part tel quel) ; le Worker la dépose dans `data/admin/photos-attente/` (un commit : .json +
image) ; l'action « Photos de l'admin » (`photos-admin.yml`) la passe par `admin/photos_attente.py` → medias.ajouter_photo (même
code que le codespace), publie les WebP sur portolea-binaires, pousse photos-escales.json et l'index puis lance « Publier le
contenu ». 2 à 3 min. Photo illisible : `data/admin/photos-refusees.jsonl`. `etl/binaires.py publier` télécharge d'abord ce qui
est en ligne et absent ici : une publication du Mac ou du codespace ne retire plus une photo préparée en ligne. Vignettes de
l'admin en ligne : `/vignette/<id>.webp` relayé depuis portolea-binaires. Test `photos.test.mjs` (dépôt par le Worker, puis
photos_attente.py sur les mêmes fichiers, images réelles).
Essai réel le 13/12 (photo envoyée sur Anse Mabouyas, brouillon) : action verte au premier passage, WebP en ligne, vignette, puis
retirée. La fenêtre « Photos et vidéos » relit en ligne les galeries du moment (`action: lire`), sinon elle montrait l'instantané.
Vue « Campagnes » (D098) en ligne aussi (`campagnes.js` du Worker, secret `CAMPAGNE_URL`) : même résumé que campagnes.py (`campagnes.test.mjs`).

## Publications (D095)
Vue « Publications » : version de ce poste, de dev et de prod, constructions GitHub en cours, recette, bouton « Mettre en production »
(éteint sans procès-verbal vert, `docs/RECETTE.md`). Demande `gh` connecté (Mac et codespace) ; sans lui, seul l'état Git s'affiche.

## Campagnes (D098)
Vue « Campagnes » : un contact par ligne (premier message, relances : envoyé, prévu, annulé parce que le contact a écrit, non envoyé), les prochains envois et les comptes. Lue chez le programme d'envoi de Gmail (application web du script, `admin/campagnes.py`) ; adresse et clé dans `PORTOLEA_CAMPAGNE_URL` (.env, secret Codespaces). Sans elle, la vue dit quoi ajouter.

## Annuaires (22/12/2026)
Vue en lecture seule de `data/campagne/annuaires.csv` (main, lu sur GitHub par le Worker ; `admin/cloudflare/annuaires.js`, `/api/annuaires`) : annuaires où Portolea est **en ligne**, **soumis** en attente de réponse, **à faire de ton côté** (compte, captcha, décision : statut qui nomme le fondateur ou un compte), **à relancer par Claude**, écartés avec le motif. Le groupe vient du début du statut écrit par `etl/annuaires.py` (publié / soumis ou envoyé / écarté / le reste). L'admin locale renvoie 503 (comme Clics). Test : `node --test admin/cloudflare/annuaires.test.mjs` (sur le vrai CSV).

## Concurrents (D140, 23/12/2026)
Vue « Concurrents » : les concurrents et outils que les plaisanciers citent dans leurs retours (groupes Facebook, messages, avis), dans `data/campagne/concurrents.json` (liste d'entrées : `id`, `nom`, `url`, `type` parmi guide collaboratif / app de navigation / outil officiel / météo / autre, `couverture` (zones), `modele`, `forces` et `faiblesses` citées, `position_portolea` en une phrase, `date_maj`, `mentions`). Tableau trié par nombre de mentions, filtres par type et par zone, détail d'une entrée avec ses mentions et le lien de chaque fil, formulaires d'ajout et d'édition d'une entrée et d'une mention. Une mention garde la date, la source, l'auteur en **prénom + initiale** (« Per F. »), une **citation de 15 mots au plus** et le lien du fil : le serveur refuse un nom complet ou une citation plus longue ; jamais de texte de commentaire, ni photo (D028, RGPD). Les entrées sans mention (Navily, Noonsite…) portent la lecture du projet (docs), pas des citations. En local `admin/concurrents.py` lit et écrit le fichier ; en ligne `admin/cloudflare/concurrents.js` fait un commit sur main par geste (`modifierJSON`), même texte octet pour octet (test croisé `concurrents.test.mjs` ; `admin/tests/test_concurrents.py`). Le robot ouvre la vue.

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

Sources de la fiche (18/12) : bloc de la fiche, `admin/sources_lieu.py` = `admin/cloudflare/sources_lieu.js` (test croisé `sources_lieu.test.mjs`).
Essai réel en ligne, sans toucher main : `node admin/cloudflare/essai_sources_en_ligne.mjs` (routes du Worker contre GitHub, sur une branche jetable supprimée à la fin).
Robot de vérification (18/12) : `node admin/cloudflare/robot_admin.mjs` après chaque déploiement du Worker (vert obligatoire avant de dire « c'est en ligne »). Il enregistre aussi pour de vrai par les boutons (note d'une fiche de port, sources, texte de zone, En bref) sur une branche `essai-robot-…` créée puis supprimée : avec l'en-tête X-Portolea-Essai, le Worker redirige vers elle toutes ses lectures et écritures GitHub (AsyncLocalStorage, `nodejs_als`) et refuse toute écriture sur main ; Aussi : une ligne des Tableaux, photos (en premier, retirer, envoyer), vidéo, import Google Earth puis « Écarter ce tracé », « Attendre » sur un écart. Base des membres : seulement le compte de test « recette » (`supabase.RECETTE` ; le Worker refuse tout autre membre au robot) : avis refusé, « Créer la fiche » d'un lieu proposé, bloquer / débloquer / supprimer le compte, contenus effacés en membre. Jamais : publication du site, photo d'avis vers une fiche, signalements (rien ne permet d'en effacer). `--lecture` : sans enregistrements. Jeton de service Access « portolea-recette » (`.env.recette`) ; le Worker le reconnaît par son Client ID (secret ROBOT_ID) et le laisse entrer sans mot de passe, en GET seulement. Il faut une règle « Service Auth » pour ce jeton sur l'application Access « Admin Portolea (D096) » (ajoutée par le fondateur). Captures de chaque vue dans le dossier donné en 2e argument.

## Retours (D143, 29/12/2026)
Onglet « Retours » de Campagne : ce qu'on nous dit hors du site (groupes Facebook, réponses à nos mails, forums, YouTube), un retour par ligne avec notre réponse et ce qu'on en a fait ; filtres « à répondre », « à traiter », recherche ; l'accueil compte ceux qui attendent. Table privée `retours_recus` de Supabase (migration 036) : noms et textes ne vont jamais dans le dépôt. En local `admin/retours.py`, en ligne `retours.js` du Worker, mêmes requêtes (`retours.test.mjs`) ; `/api/retours` lit, `/api/retour` ajoute, corrige ou supprime.

**Relevé des commentaires Facebook (D146, 30/12/2026).** Facebook n'envoie pas de mail de commentaire : on relève la page. Seulement quand le fondateur le demande, une fois par jour au plus, sans rien publier ni aimer.
1. Posts à relever : ceux de la table (liens `/groups/…/posts/…`, le groupe y est un numéro ou un nom) et ceux que signale `facebook.com/notifications` (liens dont `notif_t` contient `comment`). Si l'on ne connaît que le groupe : `facebook.com/groups/<groupe>/my_posted_content` liste nos posts, survoler la date d'un post donne son adresse.
2. Ouvrir le post **par son adresse** dans le Chrome du fondateur et lancer « `window.__portolea = ` + `outils/campagne/facebook/releve_commentaires.js` », puis lire le résultat par tranches (`await Promise.race([window.__portolea, une attente de 35 s])`) : un fil long dépasse les 45 s que l'outil accorde à un appel. « This content isn't available » : post supprimé ou groupe quitté, rien à relever. Le résultat ne donne que des comptes : `compte` doit être le prénom du profil personnel (pas « Portolea »), `reste` doit valoir 0 (sinon relancer), et le nombre de commentaires doit ressembler à celui que le post affiche.
3. Mettre de côté le presse-papiers du fondateur (`pbpaste` dans un fichier temporaire), cliquer le bouton « Copier le relevé » posé dans la page, puis tout de suite `LC_ALL=en_US.UTF-8 pbpaste > data/raw/facebook/releves/AAAA-MM-JJ-<post>.json` (dossier hors Git). Vérifier que le fichier est bien un relevé (une autre fenêtre peut avoir copié autre chose entre-temps : recliquer), remettre le presse-papiers du fondateur, et seulement ensuite ouvrir le post suivant.
4. `python3 admin/retours.py data/raw/facebook/releves/AAAA-MM-JJ-*.json` : une ligne par commentaire d'un tiers, « à classer », marquée « Relevé sur Facebook » dans la page ; un second passage n'ajoute rien (`cle_source`, migration 037) ; nos réponses sont laissées, et une saisie à la main reconnue reçoit la clé au lieu d'être doublée. La ligne affichée compte aussi les identifiants illisibles : s'il y en a, Facebook a changé, ne pas conclure « rien de neuf ».
Premier relevé d'un vieux post : une saisie à la main que le relevé ne reconnaît pas (résumé, auteur écrit autrement) se retrouverait en double. Faire d'abord la collecte à blanc ; si l'auteur de la saisie n'a qu'un commentaire non reconnu sous ce post, poser sur la saisie la clé de ce commentaire (`cle_source`, rien d'autre) avant de collecter ; s'il en a plusieurs, laisser les lignes s'ajouter avec la note « peut doubler le résumé », et le fondateur garde une seule ligne. Ne pas supprimer une ligne relevée (elle reviendrait) : à la demande de son auteur, vider son nom et remplacer son texte par « retiré à la demande de l'auteur ».
Tests : `admin/tests/test_retours.py` (collecte, et le script sur une fausse page par `releve_commentaires.test.mjs`), `db/essais/037_pglite.mjs`.

## Partenaires et concurrents (D145, 30/12/2026)
Onglet de Campagne : une ligne par acteur (concurrent, partenaire, partenaire potentiel), site, ce qu'il apporte, dernière action et sa date, prochaine action (échue en tête), statut. Tenu dans `data/campagne/concurrents-partenaires.csv` (entreprises seulement, ni nom de personne ni e-mail : le fichier les refuse) ; en local `admin/partenaires.py`, en ligne `partenaires.js` du Worker, qui lit le fichier sur main (sans redéployer). Lecture seule : mettre le CSV à jour après chaque action.

## Véracité des faits (D148, 29/12/2026)
Outil « Véracité des faits » (`admin/veracite.js`, `/api/veracite` servi par `admin/serveur.py` seulement : l'admin en ligne ne le calcule pas encore) :
`site/veracite.mesurer` note chaque fait affiché A/B/C/X/0 d'après `data/review/faits-sources.csv` (jamais le texte des sources) ; chiffres par périmètre
(Antilles, toutes), puis les fiches à arbitrer d'abord (contradictions X, faits de décision sans source, valeurs venues d'une source interdite), avec le détail
des sources de chaque X et un lien vers la fiche. Le fondateur tranche un X en corrigeant la fiche ou en marquant la ligne dans `faits-sources.csv` (`docs/VERACITE.md`).
