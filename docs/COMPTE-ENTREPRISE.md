# Compte entreprise et itinéraires à la marque d'un professionnel (D048, validé le 25/11/2026)

Demande du fondateur (25/11/2026) : un loueur (ex. Starvoyage, location de voiliers aux Antilles) se connecte à Portolea,
prépare un itinéraire et l'envoie à son client aux couleurs de sa société, avec son logo.

État au 25/11/2026 : codé et essayé par le fondateur (création d’entreprise). Commités : migration, fonction d’envoi, page de partage, envoi depuis le générateur ; leur branchement (build.py, compte, générateur, tests) attend le commit des lots D038, D040 et D043 dont il dépend. Migration `db/migrations/006_entreprises.sql` (exécutée sur Supabase le 25/11/2026), onglet « Mon entreprise »
et liste des itinéraires (`site/page_compte.py`, `compte.js`), bouton « Enregistrer / Envoyer » du générateur (`itineraire-envoi.js`),
page `/{lg}/i/{jeton}/` (`site/page_partage.py`, `partage.js`, `partage.css`), envoi du code (`functions/api/entreprise-verification.js`).

## Principe
- **Pas de second type de connexion.** On se connecte toujours en personne (Google, Facebook…, D038). Un membre crée ou rejoint
  une **entreprise** depuis son espace (onglet « Mon entreprise »). Plusieurs salariés d'un même loueur partagent ainsi la même marque.
- **Rôles** : `proprietaire` (gère la marque et l'équipe) et `membre` (prépare et envoie des itinéraires à la marque).
- Au moment d'enregistrer ou d'envoyer un itinéraire, le membre choisit « en mon nom » ou « au nom de Starvoyage ».

## Ce que l'entreprise personnalise
- Logo (PNG ou WebP, 1 Mo au plus, recadré et recompressé dans le navigateur ; pas de SVG, qui peut contenir du script).
- Deux couleurs (principale, accent), contrôlées pour rester lisibles (contraste AA calculé, sinon la couleur est assombrie).
- Bloc contact : nom commercial, site web, téléphone, e-mail, ville ; texte d'accueil court (300 caractères).
- **Non personnalisable** : l'avertissement de navigation (CLAUDE.md §8), la mention discrète « Réalisé avec Portolea », les données des escales.

## Ce que reçoit le client
- Un **lien privé** `/{lg}/i/{jeton}/` (non indexé, jeton aléatoire long, révocable, date d'expiration au choix) : page de
  l'itinéraire aux couleurs et au logo de l'entreprise, étapes, carte, horaires, escales ; sans compte Portolea.
- **Version imprimable / PDF** de la même page (feuille d'impression du navigateur, sans service payant).
- Export GPX des étapes, comme aujourd'hui.
- Langue : le client voit l'itinéraire dans la langue choisie à l'envoi (cinq langues, D043).

## Préalable
Les itinéraires sont aujourd'hui calculés dans le navigateur et ne sont **pas enregistrés**. Il faut d'abord les enregistrer
(table `itineraires`, prévue dans COMMUNAUTE.md) et créer la page de partage ; la marque s'ajoute ensuite.

## Schéma (migration 006, après validation)
- `entreprises` (id, nom, slug, logo_url, couleur_principale, couleur_accent, site_web, telephone, email_contact, ville,
  texte_accueil, verifiee bool, cree_le) ; logos dans Supabase Storage (bucket public `logos`, 1 Go gratuit).
- `entreprise_membres` (entreprise_id, membre_id, role) ; invitations par lien à usage unique.
- `itineraires` (id, auteur_id, entreprise_id facultatif, titre, parametres JSON, resultat JSON, langue, cree_le) ;
  `partages` (itineraire_id, jeton, expire_le, revoque bool, vues).
- RLS : seuls les membres d'une entreprise lisent et modifient sa marque ; la page de partage lit l'itinéraire et la marque par une
  fonction qui ne renvoie que les champs publics, et seulement pour un jeton valide.

## Garde-fous
- **Marque autorisée seulement après vérification** d'une adresse e-mail professionnelle (voir ci-dessous) ; avant, les liens
  partagés s'affichent aux couleurs de Portolea, signés du pseudo de l'auteur, sans nom, logo ni contact de l'entreprise.
- Suppression : le propriétaire supprime l'entreprise (liens partagés révoqués) ; un membre qui quitte garde ses itinéraires personnels.
- Gratuit tant que D041 tient ; une offre « Pro » payante pourra s'y greffer plus tard sans changer le schéma.

## Vérification de l'e-mail professionnel (réponse 3)
- Le propriétaire saisit une adresse dont le domaine est celui du site web déclaré (`contact@starvoyage.com` pour
  `https://www.starvoyage.com`, sous-domaine du site accepté) ; domaines grand public refusés (gmail, googlemail, hotmail, outlook,
  live, msn, yahoo, icloud, me, aol, orange, wanadoo, free, sfr, laposte, gmx, proton…). Règle vérifiée dans la base, pas seulement dans la page.
- `POST /api/entreprise-verification` (fonction Cloudflare Pages) : contrôle le jeton du membre auprès de Supabase, enregistre le
  **haché** d'un code à 6 chiffres (15 min, 5 essais, 5 envois par jour) puis l'envoie par **Resend** (déjà utilisé pour les alertes, D042 ;
  offre gratuite 3 000 e-mails par mois, 100 par jour). Le membre saisit le code dans « Mon entreprise » ; la base compare les hachés.
- Variables d'environnement Cloudflare, jamais dans le dépôt ni dans `dist/` : `RESEND_CLE`, `VERIFICATION_EXPEDITEUR`,
  `SUPABASE_URL`, `SUPABASE_SERVICE`. Sans elles : réponse « envoi non configuré », et l'admin valide à la main
  (`SELECT valider_marque('<id>')` dans l'éditeur SQL). Changer le site web ou l'adresse annule la vérification.
- Resend n'écrit à n'importe quelle adresse qu'avec un **domaine vérifié** (enregistrements DNS) ; avant, seulement à l'adresse du compte Resend.

## Ce que voit le client (réponse 4)
Lecture seule, sans compte : la page, l'export GPX et « Télécharger en PDF » (feuille d'impression du navigateur, mise en page dédiée).
Un encart l'invite à créer son compte Portolea gratuit (garder l'itinéraire, météo à l'approche du départ, avis des escales).
Pas de réponse ni de commentaire du client pour l'instant.

## Réponses du fondateur (25/11/2026)
1. Plusieurs personnes par entreprise, rôles propriétaire / membre, invitation par lien à usage unique.
2. Logo (PNG/WebP, pas de SVG), deux couleurs contrôlées en contraste, bloc contact : validé.
3. Marque autorisée seulement après vérification d'un e-mail professionnel au domaine du site web (ci-dessus).
4. Lecture, téléchargement et partage en PDF sans compte ; incitation claire à créer un compte.

## Flotte (D055)
- **Analyse du site** : case « Rechercher ma flotte sur mon site web » (active par défaut, le propriétaire la coupe). Lancée à
  l'enregistrement du site web, relançable depuis « Ma flotte » et depuis le générateur (« Mes bateaux n'y sont pas ? »), 3 fois par jour au plus.
- **Exécution** : `etl/flotte_entreprise.py` lit la file `flotte_analyses` (clé de service). `/api/flotte-analyse` met la demande en file et,
  si `GITHUB_JETON` et `GITHUB_DEPOT` sont réglés sur Cloudflare, lance aussitôt le workflow `flotte.yml` ; sinon la file est traitée chaque
  nuit par ce workflow, ou à la main (`python3 etl/flotte_entreprise.py`).
- **Repris** : modèle (reconnu dans le catalogue), année, fiche détaillée si la page du bateau la donne. Jamais de photo, de nom de bateau ni de texte.
- **Modèles hors catalogue** (fondateur, 26/11) : un chantier connu suivi d'un numéro plausible (« Lagoon 55 », « Tanna 47 »)
  est ajouté seul à `site/contenu/modeles-bateaux.json`, marqué `a_verifier`, avec les chiffres de sa page s'il en a une ; le workflow
  commite ce fichier. Les entrées existantes ne sont jamais réécrites.
- **Validation** : un bateau trouvé est « proposé » ; seul un bateau validé par le pro sert dans le générateur et le dossier envoyé.
- **Dossier envoyé** : la page partagée et son PDF montrent la fiche du bateau choisi, puis le programme.
