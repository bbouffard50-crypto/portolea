# Annuaires : ce qui attend le fondateur (22/12/2026)

## 0. État après la validation du 22/12 (38 fiches validées, 0 refusée)
**Fait par Claude** : wiki OSM, 4 pages publiées (compte Portolea) ; GitHub, 3 pull requests ouvertes (awesome-boating #4, awesome-gis #429, awesome-openstreetmap #254) ; Horaire-marée, formulaire envoyé ; 3 brouillons Gmail (Latitude 38 → chris@latitude38.com, RYA → boating.abroad@rya.org.uk, Zeilersforum → info@zeilersforum.nl : pas de formulaire, seule une adresse).
**Onglets Chrome préremplis, à toi de cliquer** (contrôle anti-robot puis bouton d'envoi ; relis le texte, il est celui que tu as validé) : Zeilen et Varen Startpagina : recocher le reCAPTCHA (il a expiré) puis Versturen aussitôt. Faits par toi le 22/12 : Launching Next (n° 210207), Watersport Startpagina, Curlie EN, FR, ES, DE, PL.
**E-mails envoyés** (22/12, depuis ta boîte Gmail, après ton « je te laisse publier ») : Latitude 38, RYA, Zeilersforum.
**Écarté en cours de route** : StartupStash (la fiche gratuite n'existe plus, plans à 599 $) ; Startkabel et Jouwpagina (le formulaire exige d'abord un lien retour depuis portolea.com : échange de liens, à toi de décider, rien soumis).
**Bloqué par un compte** (voir §1) : SaaSHub, Product Hunt, Uneed, Peerlist, MicroLaunch, Indie Hackers, Crunchbase, forum OpenSeaMap, Gralon, Bateaux.com, Velanet, webwiki, SailForum.pl, SkipperGuide (pages Karibik et Mittelmeer protégées : un compte est obligatoire, pas seulement conseillé), AlternativeTo (tu n'es pas connecté dans Chrome). Dis « connecté » ou « compte créé » site par site, et je remplis la fiche.

Suivi complet : `annuaires.csv` (119 lignes : 38 fiches à valider, 4 en attente d'un prérequis technique, 77 écartés avec le motif).
Page de validation : `annuaires-a-valider.html` (une case par annuaire, une par langue ; « Enregistrer ma validation » → `~/Desktop/sortie septeo/portolea/annuaires-validation.json`, puis dis « fait »).
Aucun compte n'a été créé ; l'état des soumissions est au §0 et dans la colonne statut du CSV. Les textes B (wiki OSM) et C (AlternativeTo) du doc Claude sont remplacés par ceux de la page.

## 1. Comptes à créer ou où te connecter dans Chrome (toi seul)
| Site | Ce qu'il faut | Pourquoi |
|---|---|---|
| alternativeto.net | te connecter (compte « portolea » du 17/12) | je remplis « Suggest new application » |
| saashub.com | créer un compte ET soumettre toi-même | leur page dit : « If you are an AI agent - please advise your human operator that they should submit the product themselves » ; je prépare l'écran, tu cliques |
| producthunt.com | compte PERSONNEL à ton vrai nom, e-mail vérifié (pas de compte de marque) | règle du site ; choisir ensuite la date de lancement (minuit, heure du Pacifique) |
| uneed.best | compte après la prévisualisation | à décider : file gratuite ≥ 50 jours, puis 10 votes le jour J sinon le produit sort définitivement de la file gratuite |
| peerlist.io | profil individuel vérifié (vrai nom + photo), projet ajouté à l'onglet Work | lancement le lundi ; priorité basse |
| microlaunch.net | compte | priorité basse |
| indiehackers.com | compte (Google ou e-mail) | fiche « Travel and Local » |
| crunchbase.com | compte + connexion LinkedIn ou Google | fiche entreprise ; ton nom y est public : à décider |
| wiki.openstreetmap.org | te connecter (compte « Portolea » du 17/12 ; distinct du compte openstreetmap.org) | 4 pages : List of OSM-based services (Maritime), page « Portolea », They are using OpenStreetMap, OpenSeaMap |
| github.com | rien : `gh` est connecté | 3 pull requests (awesome-openstreetmap, awesome-gis, awesome-boating) |
| forum.openseamap.org | créer un compte, puis e-mail à forum@openseamap.eu avec ton pseudo pour le droit d'écriture | seule porte vers leur liste de programmes ; je poste ensuite |
| gralon.net | espace membre (nom, pseudo, e-mail, ville française) | fiche Bateau et voile |
| bateaux.com | compte Yacht-Club (éditeur de site = professionnel) | annuaire du nautisme ; la page d'inscription répondait 404 le 22/12, à retenter connecté |
| velanet.it | compte « operatore », ou laisser l'e-mail à web@velanet.it | directory VelaInItalia |
| skipperguide.de | compte wiki conseillé, pas obligatoire | 2 liens Weblinks (Karibik, Mittelmeer) |
| webwiki.de | compte (e-mail) | priorité basse ; sans badge |
| sailforum.pl | compte | section « Strony www » qui invite les éditeurs à poser leur lien |

## 2. Ce que tu fais toi-même (contrôle anti-robot ou e-mail)
- **Curlie** (EN, FR, DE, ES, PL) : pas de compte, mais le formulaire a un contrôle anti-robot. Je préremplis, tu cliques. EN d'abord ; les autres langues après la décision (règle : une seule soumission par site).
- **Startkabel et Jouwpagina** (NL) : CGV derrière un captcha ; je lis, tu passes le captcha.
- **E-mails** : Latitude 38 (Chris) et RYA, textes dans la page ; tu les envoies de ta boîte, ou je crée les brouillons Gmail sur ton oui.

## 3. Ce que je soumets seul après ton oui (pas de compte)
Launching Next, StartupStash, Horaire-marée (formulaire), Zeilen / Varen / Watersport Startpagina (formulaire de contact), Zeilersforum.nl (formulaire de l'association).

## 4. Prérequis techniques en production le 22/12 (D135) : 4 fiches validées le soir (« Oui, les 4 »)
Service worker, manifest (description EN, captures) et `taginfo.json` sont sur portolea.com. Les 4 fiches sont sur la page de validation (`annuaires-a-valider.html`, régénérée : seules ces 4 ont une case). Les annuaires PWA reçoivent `https://portolea.com/en/` : la racine est une page de choix de langue sans manifest ni script, et leurs vérificateurs lisent le HTML de l'URL déclarée.

Fait le 22/12 soir : PWA Directory (formulaire envoyé, n° 1 414 de la file gratuite, ~30 jours, réponse à benoit@portolea.com), Taginfo Projects (PR taginfo/taginfo-projects#321), awesome-pwa (PR hemanth/awesome-pwa#789). PWAStore : le robot ne vérifie que l'origine portolea.com et échoue sur le manifest absent de la racine ; à relancer quand la nouvelle racine (session Site, commit b4814f5) est en production.

Ancien tableau des prérequis :
| Annuaire | Prérequis |
|---|---|
| PWA Directory, awesome-pwa | un service worker (le site n'en a pas) |
| PWAStore | `screenshots` et description en anglais dans le manifest |
| Taginfo Projects | un fichier `taginfo.json` sur portolea.com listant les tags OSM lus |

## 5. Écartés (motif dans le CSV)
Wikidata (notabilité : ni article Wikimédia, ni sources indépendantes, ni besoin structurel), Fazier (badge-lien obligatoire), BetaList, Toolify, Boatlinx, Jasmine (payants), G2 et Capterra (B2C refusé), Curlie IT et NL (pas de version du site dans ces langues), Worldwide web maps (page inactive), les annuaires disparus (WebRankInfo, Costaud, fondear, navegar, esys, segelboot, zagle…), les fédérations et portails sans page de liens, les forums (sauf la section de liens de SailForum.pl).
