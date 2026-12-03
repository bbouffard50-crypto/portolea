# Registre des traitements (RGPD, art. 30) — usage interne

Responsable du traitement : Benoit Bouffard, éditeur non professionnel de portolea.com (contact : page Contact, benoit@portolea.com).
Pas de délégué à la protection des données (non obligatoire). Tenu à jour à chaque nouveau traitement ; la politique publique
(`site/pages/confidentialite.html`) en est le reflet pour les personnes. Dernière révision : 03/12/2026.

| # | Traitement | Personnes | Données | Finalité | Base légale | Durée | Sous-traitants |
|---|---|---|---|---|---|---|---|
| 1 | Mesure d'audience | visiteurs qui acceptent | pages vues, événements (recherches, clics, formulaires sans contenu, erreurs), identifiant de cookie | améliorer la navigation | consentement (bandeau, lien « Cookies ») | cookies 13 mois, données 14 mois | Google Analytics (US, DPF) |
| 2 | Recherches sans résultat | visiteurs | texte cherché, langue | savoir quels lieux ajouter | intérêt légitime | 1 an | Cloudflare (KV `RECHERCHES`) |
| 3 | Messages de contact | visiteurs | nom, e-mail, sujet, message | répondre | intérêt légitime | 1 an (effacement automatique) | Cloudflare (KV `CONTACTS`, Email Routing) |
| 4 | Compte membre | membres (15 ans et plus) | e-mail, nom (proposition de pseudo), pseudo, langue, unités, bateau, consentements (document, version, date) | faire fonctionner le compte | exécution des CGU | durée du compte | Supabase (UE, Paris) ; fournisseur de connexion choisi (Google, Meta, Microsoft, LinkedIn) |
| 5 | Lieux sauvegardés, itinéraires, liens de partage | membres | lieux, programmes, jetons de partage | service rendu | exécution des CGU | durée du compte ; lien jusqu'à expiration ou révocation | Supabase |
| 6 | Contributions et modération | membres | avis, photos (sans métadonnées), propositions, signalements, statut de modération | publier, modérer, prévenir les abus | CGU ; obligation légale (DSA) ; intérêt légitime | avis et photos tant que non retirés ; signalements 1 an après traitement | Supabase ; DeepL ou Anthropic (texte seul, traduction) ; Resend (alertes sans le texte) |
| 7 | E-mails aux membres | membres qui l'ont coché | e-mail, pseudo, statut de l'avis, escales d'un itinéraire | prévenir d'une publication, d'un refus, proposer de noter ses escales | consentement (retirable dans l'espace) | jusqu'au retrait | Resend (US, clauses types) |
| 8 | Compte entreprise | représentants d'entreprise | nom commercial, site, téléphone, e-mail, ville, logo, couleurs, équipe ; empreinte du code de vérification (15 min) | marque et vérification de l'entreprise | exécution des CGU ; consentement pour l'analyse du site | durée du compte | Supabase ; Resend ; GitHub (analyse du site, US) |
| 9 | Sauvegardes | toutes les personnes des traitements 4 à 8 | copie chiffrée de la base et des photos | reprise après incident | intérêt légitime (sécurité) | 30 jours | GitHub (artefacts, US) ; clé privée de déchiffrement sur le Mac du responsable seulement |
| 10 | Surveillance et journaux techniques | visiteurs | aucune donnée personnelle (contrôles du site par la sentinelle) ; journaux d'hébergement de Cloudflare et Supabase | disponibilité et sécurité | intérêt légitime | durées des hébergeurs | Cloudflare ; Supabase ; ntfy.sh (titres d'alerte, sans donnée personnelle) |
| 11 | Fréquentation AIS des mouillages | plaisanciers dont le navire émet en AIS | position arrondie à 10 m, catégorie et classe de taille ; jamais MMSI ni nom publiés | indicateur de fréquentation | intérêt légitime | relevé du jour (positions brutes non publiées, effacées au passage suivant) | aisstream.io ; Cloudflare (publication) |

## Transferts hors UE
Google, Meta, Microsoft, LinkedIn, Anthropic, GitHub (Microsoft) : Data Privacy Framework quand le prestataire est certifié,
sinon clauses contractuelles types de leurs conditions. Resend et Cloudflare : clauses types (DPA en ligne). Supabase : données
hébergées dans l'UE (eu-west-3), société à Singapour (clauses types).

## Sécurité (art. 32)
Règles d'accès ligne par ligne (RLS) sur toutes les tables ; clé de service seulement côté serveur (fonctions Pages, GitHub Actions) ;
double authentification sur les comptes d'administration (à vérifier par le fondateur : Cloudflare, GitHub, Supabase, Google, Meta,
Resend) ; en-têtes HSTS, CSP ; sauvegardes chiffrées et restaurées chaque nuit à l'essai ; photos débarrassées de leurs métadonnées
dans le navigateur. Violation de données : procédure dans `docs/EXPLOITATION.md` (notification CNIL sous 72 h si risque).

## Droits des personnes
Export (bouton « Exporter mes données »), suppression du compte (espace membre, cascade en base), rectification dans l'espace ;
autres demandes par la page Contact, réponse sous un mois. Réclamation : CNIL.
