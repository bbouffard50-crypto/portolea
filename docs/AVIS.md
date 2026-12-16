# Avis des membres, traduction, modération, proposition de lieu (D042, proposé)

Suite de D005 (communauté), D029 (référentiel), D038 (compte). Aucun code : proposition à valider (questions en §8).
Hypothèse : le membre est connecté par `compte.js` (jeton Supabase dans `localStorage`) ; tout ce qui suit lit et écrit la base
Supabase par son API REST, protégée par RLS, depuis le site statique.

## 1. Accès : « Donnez votre avis » et « Ajouter une photo »
- **Visiteur** : les deux boutons ouvrent le **panneau de connexion** sur la fiche, comme « Créer mon itinéraire »
  (`docs/ITINERAIRE.md` §0) ; ce qu'il a déjà saisi est gardé dans `sessionStorage`, le retour du fournisseur (puis « Finaliser votre
  inscription » pour un nouveau membre) ramène sur la fiche, panneau d'avis ouvert et rempli. Même mécanisme pour « Compléter »,
  « Proposer une modification », « Signaler une erreur » (`bloc_score`, `bloc_corrections`), qui pointent aujourd'hui vers
  `/fr/compte/connexion/`.
- **Membre** : panneau latéral sur la fiche (téléphone : plein écran), sans quitter la page. Un script `avis.js` chargé par les
  seules fiches, comme `frequentation.js`. Si le membre a déjà un avis sur ce lieu, le panneau l'ouvre en modification
  (un avis par membre et par lieu, COMMUNAUTE.md).

## 2. Le formulaire d'avis : deux niveaux
**Niveau 1 — l'essentiel (30 secondes)**, seul visible à l'ouverture :

| Champ | Saisie | Règle |
|---|---|---|
| Note globale | 5 étoiles de mer (composant de la fiche) | obligatoire |
| Date du séjour | mois + année (par défaut : le mois en cours) | obligatoire, ≤ aujourd'hui, ≥ 36 mois (au-delà, l'avis n'est pas pris dans le score) |
| Votre avis | texte libre, 0–2 000 caractères, compteur | facultatif ; sans texte = simple note (COMMUNAUTE.md : avis et commentaire, même objet) |
| Lien vidéo | https, YouTube, Vimeo, Facebook, Instagram ou TikTok, ≤ 300 caractères (D117, migration 026) | facultatif ; l'avis passe toujours en relecture ; affiché « Voir la vidéo », sans lecteur intégré |
| Photos | 0–5, glisser-déposer ou appareil ; WebP ≤ 2 000 px, métadonnées (GPS) retirées dans le navigateur ; légende facultative | facultatif ; rappel d'une ligne : « Vous cédez à Portolea le droit de publier ces photos (CGU §…) » |
| Bateau | repris du profil (type, longueur, tirant d'eau), modifiable d'un clic | aide à lire le roulis et la profondeur ; jamais affiché tel quel, seulement « monocoque 12 m » |

Un bouton **« Publier mon avis »** suffit. Sous lui, un lien dépliable : **« Compléter la fiche de ce mouillage (2 minutes) »**.

**Niveau 2 — compléter la fiche**, replié, dans l'ordre : *d'abord ce qui manque sur cette fiche* (les critères « Non
renseigné » que `bloc_score` connaît déjà, mis en tête et marqués « Personne ne l'a encore dit »), puis le reste.

| Bloc | Champs | Saisie |
|---|---|---|
| Conditions pendant votre séjour | vent de (8 secteurs, rose de la fiche), force (calme / modéré ≤ 15 nd / fort 15–25 / très fort > 25), houle (nulle / faible / forte) | pastilles ; sert à pondérer : un roulis « très rouleur » par houle forte de N vaut moins contre la fiche qu'un roulis par alizé ordinaire |
| Sécurité | Houle et roulis, Approche, Sûreté | pastilles à 5 valeurs, **libellés exacts de `referentiel.CRITERES`** (un seul vocabulaire sur tout le site) |
| Confort | Calme, Affluence, Qualité de l'eau, Nuisances | idem |
| À terre | Plage ; Débarquement (si ni ponton ni plage connus, sinon affiché calculé) | idem |
| Nature | Fonds marins, Paysage | idem |
| Ce que vous avez constaté (faits) | amarrage utilisé (ancre / bouée / quai) ; fond trouvé (multi, 8 natures) ; profondeur mouillée (m) ; **l'ancre a dérapé ?** (oui / non → force `tenue`) ; prix payé (montant, devise, par nuit / bateau / mètre, gratuit) ; trajet en annexe (court / moyen / long ou exposé) | valeurs du référentiel §1 |
| Services vus à terre | la liste « Autour » en 11 catégories, cases à cocher « vu sur place » | facultatif, replié une seconde fois |

Tout le niveau 2 est facultatif, chaque champ garde « Je ne sais pas ». Les clés et valeurs sont celles de `referentiel.py` :
pas de texte à interpréter, le score se calcule par code (CLAUDE.md §3.5). **Ports et marinas** (D052, 26/11) : niveau 1 identique ; niveau 2 sur la grille port :
conditions, onze critères par groupe (ceux qui manquent sur la fiche en tête), poste occupé, tension au quai, prix payé avec son unité, services vus au ponton et autour.

**Envoi** : une ligne `avis` + n lignes `photos`. Message : « Merci ! Votre avis est en relecture, il paraîtra sous 48 h. Vous le
retrouvez dans Mes avis. » (contributeur de confiance : « Votre avis est publié. »). Retour sur la fiche, bouton devenu « Modifier
mon avis ». Limites : 10 avis et 20 photos par jour et par membre (contrainte en base, pas seulement dans la page).

## 3. Schéma `db/migrations/004_avis.sql`
- `avis` : `id`, `membre_id` → `profils` **ON DELETE SET NULL** (« membre supprimé »), `ext_key` (lieu), `note` 1–5, `texte`,
  `langue` char(2) (celle du profil, modifiable dans le panneau), `visite` date (1er du mois), `conditions` jsonb, `criteres` jsonb
  (clés ∈ `referentiel.SAISIS` + `tenue` forcée, valeurs contrôlées par une fonction SQL alimentée depuis `referentiel.py` au
  build), `faits` jsonb, `services` text[], `bateau` jsonb (copie au moment de l'avis), `statut` (en_relecture / publie / refuse /
  retire), `motif_refus`, `modere_par`, `modere_le`, `cree_le`, `modifie_le` ; UNIQUE (`membre_id`, `ext_key`).
- `avis_traductions` : (`avis_id`, `langue`) PK, `texte`, `moteur`, `hash_source`, `cree_le` — cache (CLAUDE.md §3.7).
- `photos` : `id`, `membre_id` (SET NULL), `ext_key`, `avis_id` (facultatif), `chemin`, `largeur`, `hauteur`, `legende`,
  `credit` (pseudo au moment de l'envoi), `statut`, `motif_refus`, `modere_*`, `cree_le`.
- `suggestions` (§6) : `id`, `membre_id`, `genre` (ajout / modification / erreur), `ext_key` (nul pour un ajout), `type_lieu`,
  `nom`, `lat`, `lon`, `zone_id` proposée, `contenu` jsonb (mêmes blocs que le niveau 2), `texte`, `statut`, `motif_refus`,
  `modere_*`, `place_id` créé à l'acceptation.
- `signalements` (DSA notice & action) : `objet` (avis / photo / lieu), `objet_id`, `motif`, `texte`, `membre_id` ou e-mail, `statut`.
- **RLS** : `anon` et `authenticated` lisent `statut = 'publie'` ; le membre lit, ajoute et modifie ses lignes tant que
  `statut ≠ 'publie'` (une modification d'un avis publié le repasse en relecture, par trigger) ; `moderateur`, `editeur`, `admin`
  (rôle lu dans `profils`) changent `statut`, `motif_refus`, `modere_*`. Déclencheur `avant_insertion_avis` : quotas du jour,
  statut initial (`publie` si rôle `confiance`+ et filtre automatique passé, sinon `en_relecture`), `langue` par défaut.
- **Vue `moderation_en_attente`** (avis ∪ photos ∪ suggestions ∪ signalements, avec pseudo, lieu, âge) : réservée aux rôles
  de modération ; c'est elle que l'admin et les alertes lisent.
- **Photos** : Supabase Storage, bucket `photos` (1 Go gratuit ≈ 5 000 photos WebP de 200 Ko), envoi direct avec le jeton du
  membre, règle « un membre n'écrit que dans `photos/<uid>/` », lecture publique des seules photos publiées (via la table).
  Plus simple que R2 (qui exige un Worker signataire) ; passage à R2 quand le Go est atteint (question 8.4).
- `mes_donnees()` (002) s'étend aux avis, photos, suggestions et signalements du membre.

## 4. Affichage et Portolea score
- **Fiche** : `avis.js` lit les avis publiés du lieu (`GET /rest/v1/avis?ext_key=eq.…&statut=eq.publie`, triés récents d'abord,
  20 par page) et les rend dans la section « Avis et photos des marins » : pseudo, badge « contributeur de confiance », mois du
  séjour, bateau résumé, note, texte, photos, « Utile » (phase 2), « Signaler ». Sans JavaScript ou hors ligne : la section
  statique garde le compte d'avis et la note moyenne du dernier build.
- **Score** : chaque nuit, un GitHub Action (`etl/avis_membres.py`) exporte les avis publiés en `data/review/avis-membres.csv`
  (sans texte : critères, note, date, poids), `evaluation.py` applique la moyenne bayésienne de EVALUATION §10 (n0 = 5, demi-poids
  après 24 mois, confiance × 1,5), puis `build.py` republie. La note du fondateur reste prioritaire sur un critère (§11).
- **Espace membre** « Mes avis » et « Mes photos » : liste par lieu, statut, motif de refus, modifier, supprimer (déjà prévu, D038).

## 5. Traduction des avis
- **Principe** : l'avis est stocké dans sa langue (`avis.langue`), traduit **une fois**, **après publication**, vers les langues
  publiées du site (fr, en, de, es ; it plus tard), par un traitement serveur en lot, jamais dans le navigateur, jamais pour un
  avis refusé. Une modification de l'avis change `hash_source` → retraduction des seules langues dépassées.
- **Moteur** : DeepL API Free (500 000 caractères par mois, les quatre langues, usage commercial permis par ses conditions ;
  ≈ 250 avis de 500 caractères traduits en trois langues) ; au-delà du quota, Haiku en lot, sortie JSON contrainte, « traduis
  sans ajouter ni retirer » (CLAUDE.md §3.6). Un seul module `etl/traduire_avis.py`, moteur interchangeable, exécuté par le même
  GitHub Action nocturne (ou toutes les heures) avec la clé de service Supabase en secret du dépôt.
- **Ce qui ne se traduit pas par moteur** : critères, conditions, faits, services, libellés de l'interface du formulaire et des
  valeurs = **clés** rendues dans la langue de la page par des tables de libellés (`site/i18n/<lg>.json`, déterministe,
  CLAUDE.md §3.5). Prérequis hors de ce lot : sortir du français en dur `referentiel.py`, `composants.py`, `page_lieu.py`
  (aujourd'hui `donnees.LANGUE = "fr"`), travail du passage multilingue (D003).
- **Affichage** : la page `/en/…/` montre `avis_traductions[en]` avec la mention « Traduit automatiquement du français ·
  Voir l'original » (bascule), attribut `lang` sur le texte. Le membre voit toujours son original dans « Mes avis ».
- **Modération** : la file montre l'original **et** sa traduction française (faite dès l'entrée en file, pas seulement après
  publication : c'est la seule exception, pour que le modérateur francophone relise un avis en allemand). Le modérateur ne
  corrige jamais une traduction à la main : il refuse ou publie l'original.
- **Recherche** : les avis ne sont pas indexés par le moteur du site (Meilisearch plus tard) tant qu'il n'y en a pas assez.

## 6. Modération et alerte de l'admin
**Chaîne** : envoi → filtre automatique (règles par code : liens, e-mails, téléphones, liste d'insultes fr/en/de/es, texte
dupliqué, photo < 400 px ; un petit modèle en lot seulement pour les cas ambigus, CLAUDE.md §3.6) → file `en_relecture` →
décision du modérateur → traduction → publication → statut visible dans « Mes avis » (e-mail seulement si opt-in `alertes_email`).

**Écran de modération** (dans l'admin local `localhost:8003`, onglet « À valider », puis dans l'admin en ligne D004) :
liste de la vue `moderation_en_attente` triée par âge ; pour chaque entrée : lieu (lien fiche + admin), pseudo et historique
(n acceptés / n refusés, rôle), original + traduction française, photos en vignettes avec zoom, critères proposés **face aux
valeurs actuelles de la fiche**. Boutons : **Publier**, **Refuser** (motif à choisir : hors sujet, injurieux, publicité, données
personnelles, doublon, photo non conforme, hors charte — texte libre ajouté), **Corriger puis publier** (fautes, pas le sens).
Raccourcis clavier P / R / →. Promotion « contributeur de confiance » proposée après 5 avis acceptés sans refus.
L'admin lit Supabase avec la clé de service rangée dans `.env` (jamais dans le navigateur ni dans `dist/`).

**Alerte « un avis est à valider »**, trois canaux gratuits, du plus simple au plus confortable :
1. **E-mail** : Database Webhook Supabase sur INSERT de `avis`, `photos`, `suggestions`, `signalements` →
   la base elle-même (pg_net, D083 ; d'abord `functions/api/moderation-alerte.js`, retiré) → e-mail à l'adresse admin par Resend
   (3 000 par mois gratuits) ; **anti-rafale** : au plus un e-mail par heure (clé KV `ALERTES` avec expiration), sujet
   « Portolea : 3 avis, 1 photo, 1 lieu proposé à valider », lien vers l'admin. Un signalement passe toujours tout de suite (DSA).
2. **Récapitulatif quotidien** 8 h (heure Antilles) par `pg_cron` Supabase (gratuit) : compte des éléments en attente et le
   plus ancien ; rien si la file est vide.
3. **Notification sur le téléphone** (facultatif) : la même fonction publie sur un sujet privé **ntfy.sh** (gratuit, appli
   iOS/Android) ; utile pendant le lancement, quand les premiers avis arrivent.
Le badge « n à valider » apparaît aussi dans l'admin à l'ouverture (`/api/etat`).

## 7. Proposer un lieu qui n'existe pas
**Points d'entrée** (membre connecté ; visiteur → connexion avec retour) : en bas des résultats de recherche vides (« Vous ne
trouvez pas ? Proposez ce lieu », la fonction `recherche-vide.js` compte déjà ces cas) ; bouton « Proposer un mouillage ou un port »
sur la carte des pages de zone et dans l'espace membre (onglet « Mes suggestions ») ; page dédiée `/fr/proposer-un-lieu/`
(hors moteurs de recherche).

**Formulaire court** (D005), une colonne, carte en tête ; depuis D077, **quatre étapes** (genre → position → nom, assez pour
envoyer → détails facultatifs), sans spot de plongée et sans les conditions du séjour :
1. **Type** : mouillage, port ou marina, quai ou ponton (D077 : un quai part comme un port, `contenu.port.genre = quai`).
2. **Position** : clic ou glisser sur la carte MapLibre (fond OSM/OpenSeaMap), ou saisie « 14°28.5'N 61°05'W » / décimal (le
   lecteur de coordonnées de la recherche D035), ou « Ma position ». Rappel CLAUDE.md §8 : « un repère, pas un point d'approche ».
   Pays et île déduits de la zone la plus proche (déterministe, comme « Ajouter un point » de l'admin), modifiables.
3. **Contrôle des doublons avant d'aller plus loin** : lieux publiés à moins de 1 000 m affichés sur la carte et en liste
   (« Est-ce l'un de ceux-ci ? ») ; à moins de **200 m** d'un lieu existant, l'ajout est refusé et le formulaire propose
   « Compléter ou corriger ce lieu » (genre `modification`).
4. **Nom** (tel que les marins l'appellent, autres noms facultatifs), **pourquoi y aller** (texte 0–1 000 caractères), **photo**.
5. **« En savoir plus »** replié : les mêmes blocs que le niveau 2 de l'avis (conditions, critères, faits, services) et, pour un
   port : VHF, téléphone, places visiteurs, tirant d'eau au ponton.
Envoi → `suggestions` (`genre = ajout`, `en_relecture`), même quota (10 par jour), message « Merci, un modérateur vérifie la
position et publie la fiche sous quelques jours ». **Toujours validé par un humain**, même venant d'un contributeur de confiance
(COMMUNAUTE.md : les positions se valident toujours).

**Côté admin** : les propositions apparaissent sur la carte de l'admin en **orange**, comme les tracés Google Earth « À rattacher »
(même onglet, même geste) : **Créer la fiche** (lieu `brouillon`, `source = membre`, ligne dans `provenance.csv` « Membre Portolea
<pseudo> », usage interne et Crédits seulement), **Fusionner** avec un lieu existant (les critères deviennent une suggestion de
modification), **Refuser** avec motif. Le membre voit le statut dans « Mes suggestions » et, à la publication, un lien vers la fiche
dont il est le premier contributeur (badge « a proposé ce lieu », phase 2).
**Signaler une information erronée** (D121, remplace « Proposer une modification / Signaler une erreur ») : un seul lien au pied
de la fiche, formulaire d'avis.js ouvert dans le volet, sans compte (e-mail pour la réponse) : rubriques cochées (position, profondeur,
fond, abri, équipements, services, tarifs, contacts/horaires, texte, photo, autre), bonne valeur facultative, commentaire → table
`signalements` (`objet = lieu`, `motif = faux`, une ligne « rubrique : valeur » par case). Le même formulaire signale un avis ou une
photo (motif de la table), sous l'avis et dans la visionneuse. Accusé de réception à l'écran.

## 8. Questions au fondateur
1. Niveau 2 : les **dix critères saisissables** à cinq valeurs, ou trois valeurs (« mieux / comme la fiche / moins bien ») pour
   que plus de membres répondent ? (COMMUNAUTE.md parlait de six curseurs à trois positions.)
2. Date du séjour au **mois** (proposé) ou au jour ?
3. Avis **sans texte** (note seule) accepté ? Proposé : oui, c'est le plus court chemin vers un score vivant.
4. Photos : **Supabase Storage** pour le MVP (proposé) ou R2 tout de suite (D005) ?
5. Traduction : DeepL Free puis Haiku (proposé), ou Haiku seul (un seul fournisseur, coût ≈ 0,001 $ par avis) ?
6. Alerte : e-mail groupé par heure + récapitulatif 8 h (proposé) ; ntfy sur le téléphone dès le lancement ?
7. Doublon à **200 m** : refus ferme (proposé) ou simple avertissement ?
8. Contributeur de confiance : publication directe des **avis** après 5 avis acceptés (proposé) ; les photos aussi ?

## 9. Lots de mise en œuvre (après validation)
1. **Fait le 25/11** : `db/migrations/004_avis.sql` (tables, RLS, déclencheurs, vue `moderation_en_attente`, quotas, bucket
   `photos`, `mes_donnees()` étendu), `db/generer_valeurs.py` → `db/seeds/valeurs_permises.sql` (135 valeurs tirées de
   `referentiel.py`, contrôlées en base par `verifier_valeurs`), `verifier_supabase.py` étendu, `site/tests/test_avis_sql.py`.
   Non exécutée (pas de PostgreSQL local) : à passer dans l'éditeur SQL Supabase (`docs/SUPABASE.md` §3). Les clients
   anonymes listent les colonnes qu'ils lisent (droits par colonne sur `avis` et `photos`).
2. **Fait le 25/11** : panneau d'avis sur toutes les fiches (`site/panneau_avis.py` → HTML caché dans la page, `avis.js`, `avis.css`
   chargée par les fiches seules) : « Donnez votre avis », « Compléter » (ouvre le niveau 2), « Ajouter une photo ou une vidéo » et les
   boutons du bloc Avis des ports ouvrent le volet ; visiteur → fournisseurs de connexion dans le volet, brouillon dans `sessionStorage`,
   `compte.js` ramène sur la fiche (`portolea.retour`) et le volet se rouvre ; membre → note (étoiles de mer), mois, texte avec compteur,
   photos réduites en WebP ≤ 2 000 px sans métadonnées (5 au plus, légende), bateau du profil ; niveau 2 : conditions, critères manquants
   en tête, groupes du référentiel, faits, services (pastilles décochables) ; envoi `POST/PATCH /rest/v1/avis` puis bucket `photos` +
   `/rest/v1/photos` ; avis existant → « Modifier mon avis », suppression. Non testé contre une vraie base (connexion non activée
   localement, mais le parcours membre a été joué avec une session et des réponses simulées) : les erreurs de la base sont traduites
   (`traduire`). Poids : niveau 2 et fournisseurs construits par le script depuis `/assets/avis.json`, ≈ 7,5 Ko de HTML par fiche.
3. **Fait le 25/11** : admin local, vue « À valider » (`admin/moderation.py`, `admin/moderation.js`, badge dans l'en-tête) : file des avis,
   photos (adresse signée du bucket privé), suggestions et signalements avec auteur, rôle, historique (publiés / refusés), critères
   proposés face aux valeurs du fondateur ; Publier, Corriger puis publier, Refuser avec motif, Traité / Rejeter avec réponse (DSA) ;
   P / R / flèches au clavier. Clé de service `PORTOLEA_SUPABASE_SERVICE` dans `.env`, reconnue comme modérateur par la base (004).
   Vue « Avis » (demande du fondateur, 25/11) : tous les avis ou ceux d'un statut (en attente par défaut, publiés, refusés, retirés),
   recherche sur le lieu, le pseudo et le texte, compte par statut, mêmes cartes ; un avis publié se retire ou se refuse, un avis
   refusé ou retiré se publie (`GET /api/avis?statut=`, `moderation.lister_avis`).
   Alertes : `db/migrations/005_alertes.sql` (pg_net : déclencheurs après insertion, sans le texte ; pg_cron : récapitulatif 12 h UTC)
   → Resend appelé par la base (D083 ; ntfy en option, table `alertes_etat` : un e-mail par heure, signalement
   immédiat). Non essayé contre une vraie base. La création de la fiche depuis une suggestion acceptée reste au lot 6.
4. **Fait le 25/11** : `etl/avis_membres.py` exporte les avis publiés (clé publique, jamais le texte) dans `data/review/avis-membres.csv` ;
   `evaluation.evaluer` applique la moyenne bayésienne de EVALUATION §10 à chaque critère renseigné par les avis (N0 = 5, demi-poids
   après 24 mois, × 1,5 pour un contributeur de confiance ; un critère inconnu prend la valeur la plus citée), les attributs portent
   `_lieu` pour retrouver leurs avis ; le score affiche « n avis de marins ». Fiche : bloc Avis avec compte et moyenne du dernier
   export, puis la liste lue en direct par `avis.js` (20 derniers, pseudo via `membres_publics`, badge contributeur de confiance,
   mois du séjour, bateau, étoiles, texte dans sa langue, critères en pastilles, photos du bucket privé chargées avec la clé publique,
   « Signaler » vers le contact). Action GitHub `avis-membres.yml` (5 h UTC) : export et commit du CSV ; la mise en ligne reste
   manuelle (photos et données hors Git). Traductions : lot 5.
5. **Fait le 25/11** : `etl/traduire_avis.py` : avis publiés → toutes les langues du site (`i18n.LANGUES`), avis en relecture dans
   une autre langue → français seulement ; cache `avis_traductions` par hash du texte ; DeepL Free (`DEEPL_CLE`) sinon Haiku par le CLI
   claude, lots de 50, upsert ; dans l'Action nocturne avant l'export. Fiche : la traduction dans la langue de la page avec
   « Traduit automatiquement · voir l'original » (bascule) ; admin : traduction française sous l'original dans la file.
6. **Fait le 25/11** : page `/fr/proposer-un-lieu/` (`site/page_proposer.py`, `proposer.js` ; hors moteurs) : type, carte MapLibre à cliquer
   avec repère à glisser, coordonnées en degrés-minutes ou décimales, « Ma position », doublons d'après l'index de recherche (liste à
   moins de 1 000 m, refus ferme à moins de 200 m avec « Compléter ou corriger ce lieu »), nom, autres noms, pourquoi y aller, « En savoir
   plus » (niveau 2 partagé avec le panneau d'avis par `window.portolea.avisFormulaire`, bloc port : VHF, téléphone, places, tirant d'eau),
   brouillon gardé pendant la connexion, zone proposée = page de l'île du lieu le plus proche. Fiche : « Proposer une modification »
   (information à corriger, valeur proposée, explication) et « Signaler une erreur » dans le volet d'avis → `suggestions`. Admin : lieux
   proposés en orange sur la carte, « Créer la fiche » (point en brouillon, note « Proposé par … », proposition acceptée avec
   `place_ext_key`), refus avec motif. Espace membre : « Mes avis » et « Mes suggestions » listés avec leur statut et le motif d'un
   refus. Restent : le bouton sur les pages de zone et dans la recherche vide, la fusion dans un lieu existant, la provenance.
Chaque lot : code + tests + trois lignes dans STATUS.md ; D042 consigné dans DECISIONS.md à la validation.

## 10. Des avis au score : pondération et écarts à arbitrer (D072, lot A, 27/11)
- **Poids de la fiche** face aux avis (moyenne bayésienne) selon sa source : fondateur 10, guides/web/IA 5, calculé 3, vide 0 (le premier avis remplit).
- **Sécurité** (roulis, approche, sûreté, tenue) : un avis plus bas pèse double dès le premier ; plus haut, il ne compte qu'à partir de deux.
  « L'ancre a tenu » donne au moins « Bonne », sans baisser une tenue meilleure ; « dérapages » → « Incertaine ».
- **Conditions** : roulis noté par houle forte ou vent > 25 nd : mauvais × 0,5, calme × 1,5.
- **Faits** (fond, amarrage, trajet en annexe, profondeur, prix par nuit) : remplissent un champ vide, « à confirmer » tant que deux avis ne concordent pas.
- **Étoiles** : hors du Portolea score ; écart > 3 points sur 10 (3 avis et plus) signalé.
- **Admin** : une décision sur un avis relance l'export (`etl/avis_membres.py`, conditions et faits compris) ; chaque carte d'avis montre,
  par critère, la valeur de la fiche, l'état (complète, confirme, écart léger, conflit) et la note avant → après, puis le score avant → après ;
  vue « Avis » : **Écarts à arbitrer** (sécurité dès un avis plus bas, fait contraire, confort à 3 avis récents à deux crans dans le même sens,
  étoiles) → Garder la fiche (valeur du fondateur) / Adopter la valeur des avis / Attendre le prochain avis (`data/admin/arbitrages.json`).
- Reste (lot B) : critères déduits du texte, validés par le modérateur (colonne Supabase à ajouter). Faits des ports non repris.
