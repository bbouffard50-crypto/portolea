# Recette avant chaque mise en production (D087)

La même procédure à chaque promotion de dev vers prod : un robot sans IA qui bloque la publication s'il trouve un défaut,
puis l'agent `recette` (`.claude/agents/recette.md`) pour ce qu'un script ne sait pas juger, puis le « go » du fondateur.

## 1. Le robot : `recette/robot.py`
| Étape | Ce qu'il vérifie |
|---|---|
| `tests` | tests du site, de l'ETL, de l'admin (unittest) et de la fonction des tuiles (`node --test`) |
| `site` | tout `dist/` : liens, images et hreflang internes (fichiers, `_redirects`, fonctions), langue de chaque page, titre, textes de remplissage (`None`, `à compléter`, `{{`…), sitemaps (page existante, pas de noindex, canonique), `_headers` |
| `navigateur` | Chrome sans écran, 24 pages types (accueil et fiche dans les 5 langues) en mobile 375 px et ordinateur 1 280 px : réponse, erreurs JavaScript, ressources introuvables, violations de la CSP, débordement en largeur, images cassées, carte dessinée, en-tête d'ordinateur sur une ligne (aucun lien coupé sur deux lignes, recherche d'au moins 200 px, 66 px de haut au plus) ; une capture par vue |
| `en_ligne` | le site publié : `/` → `/fr/`, pages types en 200, 404, en-têtes (HSTS, nosniff, SAMEORIGIN, CSP, noindex sur dev seulement), tuiles en 206, `/api/*` qui refusent proprement un envoi vide, Lighthouse mobile ≥ 90 sur 5 pages (médiane de 3 mesures, 5 pour la carte, qui varie plus : décision du fondateur du 10/12 ; mesuré en HTTP/2, `--disable-quic`, car le simulateur de Lighthouse compte HTTP/3 comme du HTTP/1.1 : la même page valait 96 ou 89 selon le protocole, 30/12), lien d'itinéraire partagé |

Sur le Mac (copie propre du commit, photos et fonds de carte liés depuis ce dépôt), environ 15 min :
`python3 recette/robot.py --commit <sha> --etapes tests,site,navigateur,en_ligne --url https://dev.portolea.com --cible dev`
Rapport : `recette/sorties/<date>-<commit>/rapport.md` (hors Git), captures à côté. Code de sortie 1 s'il y a un bloquant.
« À voir » ne bloque pas (donnée facultative absente, violation de la CSP en mode rapport, canonique manquante).

Sur GitHub : « Promouvoir en production » lance le robot sur le commit à promouvoir (build prod, puis les quatre étapes contre
dev.portolea.com) **avant** de poser l'étiquette `prod` ; rouge = rien n'est étiqueté ni publié. Rapport : artefact `recette` de l'exécution.
Sur GitHub, la performance Lighthouse est « à voir » (`--perf-indicative`, décision du fondateur du 03/12) : le processeur lent des machines d'Actions fait simuler un téléphone plus lent que la réalité (carte 68 sur GitHub, 92 à 99 sur le Mac) ; elle reste bloquante sur le Mac.
Le contrôle en ligne ne vaut que si dev porte ce commit (`donnees:dev-commit.txt`) ; sinon il est sauté et signalé.

## 2. L'agent de recette
Lance le robot, regarde les captures, fait les parcours réels sur dev.portolea.com (connexion, bienvenue du nouveau membre,
itinéraire envoyé sans puis avec personnalisation, lien ouvert sans compte, avis + photo, contact, alerte de modération,
signalement, PDF/GPX, export et suppression du compte, bandeau cookies), nettoie ses données de test et écrit le procès-verbal
`docs/recettes/<date>-<commit>.md`. Il ne corrige rien et ne publie rien.

Depuis D147 le compte de l'itinéraire est demandé après les questions : sans session, la page montre le formulaire en six étapes
(c'est lui que le robot capture et que Lighthouse mesure) et « Créer mon itinéraire » amène le bloc de connexion.
Les parcours réels écrivent dans la base commune à dev et à la production : il leur faut le oui du
fondateur pour ce passage (compte de test recréé, envois, e-mails « vient d'être ouvert »), cité tel quel à l'agent, et un
navigateur sans la session du fondateur. Si dev est fermé au navigateur intégré (Cloudflare Access), la recette du 13/12 a servi :
copie locale du commit reliée à la vraie base sur le port 8001 (`http://localhost:8001/fr/compte/**` est une adresse de retour
autorisée), lien validé par curl puis rejoué sur la page voulue ; le détail est dans `docs/recettes/2026-12-13-60b6908.md`.
Finir par « Supprimer mon compte » sur les données créées, puis compter par SQL ce qui reste (c'est ainsi que le défaut de la
migration 023 a été trouvé).

## 3. Le fondateur
Lit le procès-verbal et dit « go » ; Claude lance alors « Promouvoir en production ».
Ou il clique lui-même « Mettre en production » dans l'admin, vue « Publications » (D095) : le bouton reste éteint sans procès-verbal vert
pour la version qui est sur dev.

## Mise en place (une fois)
- [x] Jeton de service Cloudflare Access « portolea-recette » (02/12, expire le 02/12/2027 : le régénérer avant) ; règle
      « Robot de recette (D087) » (Service Auth) sur l'application « portolea - Cloudflare Pages » ; secrets du dépôt
      `CF_ACCESS_CLIENT_ID` et `CF_ACCESS_CLIENT_SECRET` ; sur le Mac, `.env.recette` (hors Git).
- [x] Compte de test « recette » dans Supabase (02/12, `bbouffard50+recette@gmail.com`, sans profil : l'agent le crée comme un nouveau
      membre). Il est supprimé à chaque fin de passage ; `python3 recette/connexion.py [site] [page]` le recrée et donne un lien
      magique à usage unique, sans e-mail ni OAuth, vers l'espace membre ou la page donnée. Ses avis restent en modération.
- [x] Supabase → Authentication → URL Configuration : `https://dev.portolea.com/**` dans les URL de redirection (03/12 ; vérifié : le lien
      de `recette/connexion.py` arrive connecté sur dev.portolea.com/fr/compte/).
