# Campagne de lancement, étape 3 : contenus (2026-12-02)

Cibles et messages : `CAMPAGNE-LANCEMENT.md`. Contacts : `data/campagne/contacts-p1.csv` et `contacts-p2.csv`.
Rien ne part avant la mise en production.

## 0. À valider par le fondateur avant envoi
1. **Date de lancement** : remplace `{{date}}` partout.
2. **Compte entreprise gratuit** : confirmé par le fondateur le 02/12/2026, « pour le moment ». Les messages disent « gratuit » sans promettre que ça dure ; ne pas écrire « gratuit à vie ».
3. **Adresse d'envoi** : `benoit@portolea.com`. Réception par Cloudflare Email Routing vers Gmail (en place le 02/12/2026) ; envoi depuis Gmail par le SMTP de Resend (100 e-mails par jour), voir `DEPLOIEMENT.md`.
4. **Lien vers la fiche** : chaque port, marina, office ou centre reçoit le lien de sa propre fiche (`{{lien_fiche}}`).
   Un script rapproche les contacts des fiches ; rien n'est rédigé à la main.

Variables : `{{organisation}}`, `{{lieu}}`, `{{lien_fiche}}`, `{{date}}`. Lien générique : https://portolea.com/fr/ (FR),
/en/, /de/, /es/, /pl/.

**Pied de chaque e-mail (FR)** :
> Benoit Bouffard, fondateur de Portolea · portolea.com
> Vous recevez ce message parce que {{organisation}} figure dans le guide. Répondez « stop » et je ne vous écrirai plus.

**Footer (EN)** :
> Benoit Bouffard, founder of Portolea · portolea.com
> You are receiving this because {{organisation}} appears in the guide. Reply "stop" and I won't write again.

Règles d'écriture : 120 mots au plus par e-mail, un seul appel à l'action, vouvoiement en français, aucune comparaison
avec un concurrent, aucune mention de l'origine des notes. Les liens pointent vers la fiche du destinataire quand elle existe.

---

## 1. E-mails

### A1 · Loueurs (FR)
**Objet** : Vos clients arrivent à {{lieu}} avec leur programme

Bonjour,

Je navigue aux Antilles depuis vingt ans et je lance Portolea le {{date}} : un guide gratuit de plus de 700 ports et
mouillages, de Miami au Venezuela, en cinq langues.

Pour un loueur, l'outil utile est l'itinéraire. Votre client choisit ses dates, son rythme et son équipage ; le programme
part de votre base, tient compte des événements de la semaine et sort en livret PDF. Avec un compte entreprise gratuit,
vous l'envoyez à votre logo et à vos couleurs.

Je vous montre l'outil en quinze minutes, en visio ou à votre base. Quel jour vous arrange ?

### A1 · Charter companies (EN)
**Subject**: Your guests arrive at {{lieu}} with their plan ready

Hello,

I've sailed the Caribbean for twenty years, and on {{date}} I'm launching Portolea: a free guide to 700+ harbours and
anchorages from Miami to Venezuela, in five languages.

For a charter base, the useful part is the itinerary planner. Your guest picks dates, pace and crew; the plan starts
from your base, shows the week's events and prints as a PDF booklet. With a free business account you send it under
your own logo and colours.

I can walk you through it in fifteen minutes, online or at your base. Which day suits you?

### A2 · Plateformes de location (FR)
**Objet** : Partenariat : des croisières déjà préparées, prêtes à réserver

Bonjour,

Portolea ouvre le {{date}} : un guide gratuit des Antilles (plus de 700 ports et mouillages, cinq langues) avec un
générateur d'itinéraires. Nos visiteurs bâtissent leur semaine en mer avant d'avoir un bateau.

Je cherche une plateforme de location vers qui les envoyer au moment de réserver, sous forme de lien d'affiliation
signalé comme tel. Avez-vous un programme partenaires, et qui le gère chez vous ?

### A2 · Booking platforms (EN)
**Subject**: Partnership: sailors with a plan, ready to book a boat

Hello,

Portolea launches on {{date}}: a free Caribbean cruising guide (700+ harbours and anchorages, five languages) with an
itinerary planner. Our visitors build their week at sea before they have a boat.

I'm looking for a booking platform to send them to at that point, through a clearly labelled affiliate link. Do you
run a partner programme, and who looks after it?

### A3 · Skippers, croisières à la cabine (FR)
**Objet** : Votre programme de la semaine en deux minutes

Bonjour,

Je lance Portolea le {{date}}, un guide gratuit des ports et mouillages des Antilles. Il contient un générateur
d'itinéraires : vous entrez le départ, les dates et le rythme, il propose les étapes, les heures de route et les
événements du moment, puis sort un livret PDF.

Avec un compte entreprise gratuit, vos clients le reçoivent à votre nom. Essayez-le sur votre prochaine semaine :
{{lien}}. Vos retours de skipper m'intéressent.

### A3 · Skippers, cabin cruises (EN)
**Subject**: Your week's programme in two minutes

Hello,

I'm launching Portolea on {{date}}, a free guide to Caribbean harbours and anchorages. It includes an itinerary planner:
you enter start point, dates and pace, it suggests legs, sailing times and local events, then prints a PDF booklet.

With a free business account your guests receive it under your name. Try it on your next charter week: {{lien}}.
I'd like a skipper's feedback.

### B1 · Offices de tourisme français (FR)
**Objet** : {{lieu}} présenté aux plaisanciers en cinq langues

Bonjour,

Portolea ouvre le {{date}} : un guide nautique gratuit des Antilles, en français, anglais, allemand, espagnol et
polonais. Les ports et mouillages de {{lieu}} y ont leur fiche : {{lien_fiche}}

Deux choses m'aideraient. Vérifier ce que nous écrivons de votre territoire, et m'envoyer le calendrier de vos
événements, que les plaisanciers voient aux dates de leur croisière.

Un relais dans votre lettre aux professionnels serait aussi le bienvenu.

### B2 · Caribbean tourism boards (EN)
**Subject**: {{lieu}} for visiting yachts, in five languages

Hello,

Portolea launches on {{date}}: a free cruising guide to the Caribbean in English, French, German, Spanish and Polish.
The harbours and anchorages of {{lieu}} already have their pages: {{lien_fiche}}

Could your yachting or media team check what we say, and send us your events calendar? Sailors see events on the
dates of their cruise when they plan it. German and Polish crews charter here every winter and find little in their
own language.

### B3 · Agences de voyage, tour-opérateurs (FR)
**Objet** : Un programme de croisière à remettre à vos clients

Bonjour,

Quand vous vendez une semaine de voilier aux Antilles, votre client demande « on s'arrête où ? ». Portolea, ouvert le
{{date}}, répond en deux minutes : étapes, heures de route, mouillages, événements, livret PDF, en cinq langues.

Avec un compte entreprise gratuit, le programme part à votre logo, par un lien privé. Je vous le montre en quinze
minutes quand vous voulez.

### B3 · Reiseveranstalter (DE)
**Betreff**: Ein Törnplan für Ihre Karibik-Kunden, auf Deutsch

Guten Tag,

am {{date}} startet Portolea, ein kostenloser Revierführer für die Karibik mit über 700 Häfen und Ankerplätzen, auch
auf Deutsch. Der Törnplaner schlägt Etappen, Fahrzeiten und Veranstaltungen vor und erstellt ein PDF-Bordbuch.

Mit einem kostenlosen Firmenkonto erhalten Ihre Kunden den Plan mit Ihrem Logo. Ich zeige es Ihnen gern in fünfzehn
Minuten per Video.

### B3 · Biura podróży (PL)
**Temat**: Plan rejsu po Karaibach dla Państwa klientów, po polsku

Dzień dobry,

{{date}} startuje Portolea, bezpłatny przewodnik po ponad 700 portach i kotwicowiskach Karaibów, również po polsku.
Planer rejsu proponuje etapy, czas żeglugi i lokalne wydarzenia, a potem tworzy książeczkę PDF.

Z bezpłatnym kontem firmowym klient dostaje plan z Państwa logo. Chętnie pokażę narzędzie w piętnaście minut online.

### C1-C3 · Marinas, capitaineries, mouillages organisés (FR)
**Objet** : La fiche de {{organisation}} sur Portolea : pouvez-vous la vérifier ?

Bonjour,

Portolea, guide nautique gratuit des Antilles, ouvre le {{date}}. Votre port a sa fiche : {{lien_fiche}}

Elle indique vos services, votre VHF, vos places et, si vous en avez une, un lien vers votre réservation en ligne. Si une information est
fausse ou datée, une réponse à ce message me suffit pour la corriger.

Je peux aussi vous déposer une petite affiche avec un QR code pour l'accueil de la capitainerie.

### C1-C3 · Marinas, harbour offices (EN)
**Subject**: {{organisation}} on Portolea: could you check your page?

Hello,

Portolea, a free Caribbean cruising guide, launches on {{date}}. Your marina has its page: {{lien_fiche}}

It lists your services, VHF channel, berths and, if you have one, a link to your online booking. If anything is wrong or out of date,
just reply to this email and I'll fix it.

I can also send a small QR-code poster for your office counter.

### C4 · Chantiers, hivernage (FR / EN)
**Objet** : Les plaisanciers qui cherchent où sortir leur bateau
Bonjour, Portolea, guide gratuit des Antilles, ouvre le {{date}}. Votre chantier figure sur la fiche de {{lieu}} :
{{lien_fiche}}. Avant la saison cyclonique, les équipages y comparent levage, tirant d'eau et gardiennage. Pouvez-vous
vérifier vos chiffres ? Une réponse suffit.

**Subject**: Sailors looking for a place to haul out
Hello, Portolea, a free Caribbean cruising guide, launches on {{date}}. Your yard appears on the {{lieu}} page:
{{lien_fiche}}. Before hurricane season crews compare lift capacity, draft and storage there. Could you check our
figures? A reply is enough.

### D1-D2 · Fédérations, ligues, clubs (FR)
**Objet** : Un guide gratuit pour vos licenciés qui naviguent aux Antilles

Bonjour,

Je lance le {{date}} Portolea, un guide gratuit des ports et mouillages des Antilles. Chaque fiche rappelle les zones
réglementées et que nos informations ne remplacent ni les cartes ni les bulletins officiels.

Vos régates peuvent figurer dans le calendrier que les plaisanciers voient en préparant leur croisière : envoyez-moi
les dates. Et si l'outil vous paraît utile, un mot dans votre lettre aux licenciés m'aiderait.

### D2 · Sailing associations, yacht clubs (EN)
**Subject**: Put your regattas in front of cruising sailors

Hello,

On {{date}} I'm launching Portolea, a free guide to Caribbean harbours and anchorages. Sailors planning a cruise see the
local events on their dates. Send me your regatta calendar and it goes in, free.

If you find the guide useful for visiting yachts, a line in your newsletter would help.

### D3 · Associations de croisiéristes (FR / EN)
**Objet** : Un guide des Antilles fait par un navigateur, ouvert à vos membres
Bonjour, je navigue aux Antilles depuis vingt ans et j'ouvre Portolea le {{date}} : plus de 700 ports et mouillages,
gratuit, en cinq langues. Vos membres peuvent noter chaque mouillage et corriger une fiche. Je vous propose un court
article pour votre bulletin ; dites-moi le format et la longueur.

**Subject**: A Caribbean guide written by a sailor, open to your members
Hello, I've sailed the Caribbean for twenty years and on {{date}} I'm opening Portolea: 700+ harbours and anchorages,
free, in five languages. Your members can rate each anchorage and correct a page. I'd like to offer a short piece for
your bulletin; tell me the format and length you need.

### D4 · Deutscher Segler-Verband (DE)
**Betreff**: Kostenloser Karibik-Revierführer auf Deutsch, für Ihre Mitglieder

Guten Tag,

am {{date}} startet Portolea: ein kostenloser Führer zu über 700 Häfen und Ankerplätzen der Karibik, von Miami bis
Venezuela, auf Deutsch. Jede Seite nennt Sperrgebiete und verweist auf amtliche Seekarten und Wetterberichte.

Viele deutsche Crews chartern im Winter in der Karibik. Ein Hinweis in Ihrem Newsletter oder in der Zeitschrift würde
ihnen helfen. Gern schicke ich Text und Bilder.

### D4 · Polski Związek Żeglarski (PL)
**Temat**: Bezpłatny przewodnik po Karaibach po polsku, dla Państwa członków

Dzień dobry,

{{date}} startuje Portolea: bezpłatny przewodnik po ponad 700 portach i kotwicowiskach Karaibów, od Miami do Wenezueli,
po polsku. Każda strona wskazuje strefy zakazane i odsyła do oficjalnych map i prognoz.

Wiele polskich załóg czarteruje zimą na Karaibach. Wzmianka w Państwa biuletynie bardzo by im pomogła. Chętnie
prześlę tekst i zdjęcia.

### D4 · Real Federación Española de Vela (ES)
**Asunto**: Guía gratuita del Caribe en español para sus federados

Buenos días:

El {{date}} abre Portolea, una guía gratuita de más de 700 puertos y fondeaderos del Caribe, de Miami a Venezuela, en
español. Cada ficha señala las zonas reguladas y remite a las cartas y partes oficiales.

Una mención en su boletín ayudaría a las tripulaciones que navegan allí en invierno. Puedo enviarles texto e imágenes.

### E1 · Centres de plongée (FR / EN)
**Objet** : Les plaisanciers au mouillage de {{lieu}} vous cherchent
Bonjour, Portolea, guide gratuit des Antilles, ouvre le {{date}}. La carte de la fiche {{lien_fiche}} montre les centres
de plongée proches du mouillage, tirés d'OpenStreetMap. Pouvez-vous vérifier que le vôtre y figure au bon endroit, avec
vos horaires ? Sinon, je l'ajoute.

**Subject**: Sailors anchored at {{lieu}} are looking for you
Hello, Portolea, a free Caribbean cruising guide, launches on {{date}}. The map on {{lien_fiche}} shows dive centres
near the anchorage, taken from OpenStreetMap. Could you check that yours is there, in the right place, with your hours?
If not, I'll add it.

### F1-F2 · Shipchandlers, services, associations professionnelles (FR / EN)
**Objet** : Les bateaux de passage à {{lieu}}
Bonjour, Portolea, guide gratuit des Antilles, ouvre le {{date}}. Les équipages y préparent leurs escales et la carte
de {{lieu}} montre les commerces utiles aux bateaux. Vérifiez la vôtre : {{lien_fiche}}. Je dépose aussi des affiches
QR dans les magasins qui le veulent. Pour une association : un relais à vos membres m'aiderait.

**Subject**: Boats passing through {{lieu}}
Hello, Portolea, a free Caribbean cruising guide, launches on {{date}}. Crews plan their stops there, and the {{lieu}}
map shows the businesses boats need. Check yours: {{lien_fiche}}. I can also drop off QR posters for your counter.
For associations: a line to your members would help.

### G1-G2 · Presse nautique et locale : voir §6 (communiqué).

### G3 · Créateurs (FR / EN, message privé Instagram ou e-mail ; regarder l'épisode cité avant d'écrire)
**FR** : Bonjour, j'ai vu votre passage à {{lieu}}. Je lance Portolea le {{date}}, un guide gratuit des Antilles qui
transforme un itinéraire en film 3D (le bateau suit sa route au-dessus du relief). Je vous offre le film de votre
prochaine croisière, à partager comme vous voulez. Ça vous tente ?

**EN**: Hi, I watched your {{lieu}} episode. On {{date}} I'm launching Portolea, a free Caribbean guide that turns an
itinerary into a 3D film (the boat follows its track over the terrain). I'd like to make the film of your next passage
for you to share however you like. Interested?

### H1 · Parcs et aires marines (FR / EN)
**Objet** : Vos règles de mouillage affichées pour les plaisanciers
Bonjour, Portolea, guide nautique gratuit des Antilles, ouvre le {{date}}. Les fiches de votre secteur ({{lien_fiche}})
indiquent les zones réglementées, les bouées et les interdictions de mouillage. Pouvez-vous vérifier ce que nous
écrivons et me signaler les changements à venir ? Je cite vos documents officiels en lien.

**Subject**: Your anchoring rules, shown to visiting yachts
Hello, Portolea, a free Caribbean cruising guide, launches on {{date}}. Pages in your area ({{lien_fiche}}) show
restricted zones, moorings and no-anchoring areas. Could you check what we say and let me know of upcoming changes?
We link to your official documents.

---

## 2. Relance (une seule, à J+7, sans réponse)
**FR** : Bonjour, je reviens vers vous au sujet de Portolea ({{lien_fiche}}). Une réponse d'une ligne me suffit, même
pour dire que ce n'est pas le moment.
**EN**: Hello, following up on Portolea ({{lien_fiche}}). A one-line reply is plenty, even if it's "not now".

---

## 3. LinkedIn

### Post de lancement du fondateur (FR, version 3 du 03/12/2026 : écrite pour l'engagement)
Mode d'emploi pour la portée : publier avec la vidéo carrée en natif (pas de lien YouTube), un mardi, mercredi ou jeudi
vers 8 h ; lien portolea.com en premier commentaire ; répondre à chaque commentaire dans la première heure (c'est ce qui
pousse le post) ; pas plus de 3 hashtags en fin de post (#IA #Produit #Voile) ; ne pas modifier le post dans l'heure.
Calé sur le style de vos posts : un fait qui accroche en première ligne, des paragraphes courts, des chiffres réels,
une image, une question à la fin. Votre audience (4 131 abonnés) vient du produit, de l'IA et de la DSI : elle ne
navigue pas. Chiffres au 03/12, à recompter la veille du lancement. Jours : projet ouvert dans Claude Code le 20/11/2026 (dossier et 1re session à 16 h 15, 1er commit à 17 h 28) ; 14 jours au 03/12 en comptant le 20/11 et le jour de publication (date de publication − 19 novembre).

> Il y a 20 ans, ce projet demandait une équipe d'ingénieurs et un budget que je n'avais pas.
> Cette fois, il m'a pris 14 jours. Seul.
>
> En naviguant aux Antilles, je voyais toujours le même problème : les guides papier avaient un temps de retard.
> Une bouée posée, un ponton emporté par un cyclone, une baie devenue interdite au mouillage. Le livre ne le savait pas encore.
>
> J'ai voulu créer le guide qui se met à jour. J'ai fait le calcul : développeurs, cartographes, des mois de travail.
> J'ai rangé l'idée.
>
> Le 20 novembre, je l'ai ressortie : j'ai ouvert un projet dans Claude Code, l'agent de développement d'Anthropic.
> Sans aucun ingénieur.
>
> Aujourd'hui, Portolea est en ligne : le guide qui dit à un équipage où jeter l'ancre ce soir.
> → 753 ports et mouillages, de Miami au Venezuela
> → 5 langues
> → météo, douanes, parcs marins, fêtes et régates : les données publiques croisées et remises à jour chaque jour
> → 52 000 lignes de code, 5 386 pages
>
> Ce que j'en retiens, pour ceux qui font du produit :
>
> 1. Le coût d'essayer s'est effondré. Le coût de savoir quoi construire, non.
> Claude ignorait qu'un mouillage tient mal par houle de nord. Mes 20 ans de carnets de bord, eux, le savaient.
>
> 2. Le travail a changé de nature. J'ai passé ces 14 jours à décider : 86 décisions de produit et d'architecture,
> tranchées une par une, testées, corrigées.
>
> 3. Les données publiques valent de l'or dès qu'on peut les croiser. Tout existait déjà, éparpillé entre la NOAA,
> les douanes et OpenStreetMap. Il manquait le temps de les assembler.
>
> Il y a deux mois, j'écrivais ici que la distance entre un besoin et sa mise en production tend vers zéro.
> Pour ce besoin-là, elle aura été de 20 ans. Puis de 14 jours.
>
> Quel projet avez-vous rangé dans un tiroir faute d'équipe ?
> Dites-le en commentaire : je suis curieux de savoir combien verraient le jour aujourd'hui.
>
> (lien en premier commentaire)

À trancher par vous :
- **Outil nommé** : Claude Code (choix du fondateur, 03/12).
- **Le temps passé** : « seul » et « 14 jours » sont vrais au 03/12 ; ne rien ajouter sur les soirs ou les week-ends sans
  le confirmer.
- Mettre le lien en premier commentaire plutôt que dans le texte (LinkedIn réduit la portée des posts avec lien).
- Visuel : la vidéo de lancement (§3 bis), format carré.

### Version courte (recommandée)
> Il y a 20 ans, j'ai voulu créer un guide nautique des Antilles qui se mette à jour tout seul. Il fallait une équipe d'ingénieurs et un budget que je n'avais pas.
> Cette fois, il m'a pris 14 jours. Seul.
>
> Le constat de départ : les guides papier avaient toujours un temps de retard. Une bouée posée, un ponton emporté par un cyclone, une baie devenue interdite au mouillage. J'ai fait le calcul, et l'idée est partie dans les cartons.
>
> Le 20 novembre, je l'ai ressortie des cartons et je l'ai construite avec Claude Code, l'IA de développement d'Anthropic. Sans aucun ingénieur.
>
> Aujourd'hui, Portolea dit à un équipage où jeter l'ancre ce soir : 753 ports et mouillages, 5 langues, et toutes les données publiques (météo, douanes, parcs marins) croisées et remises à jour chaque jour.
>
> Ce que j'en retiens : le coût d'essayer s'est effondré. Le coût de savoir quoi construire, non. Claude ignorait qu'un mouillage tient mal par houle de nord. Mes carnets de bord, eux, le savaient.
>
> Et vous, quel projet avez-vous laissé dans les cartons faute d'équipe ?

### Note d'invitation (300 caractères au plus)
**FR** : Bonjour, je lance Portolea, guide gratuit des ports et mouillages des Antilles. {{organisation}} y figure ;
j'aimerais votre avis de professionnel. Benoit
**EN**: Hello, I'm launching Portolea, a free guide to Caribbean harbours and anchorages. {{organisation}} is in it and
I'd value a professional's view. Benoit

### Message après acceptation
Reprendre l'e-mail de la cible (§1), sans objet ni pied.

### Page Portolea, post n° 1 (03/12/2026, après celui du fondateur, publié le 03/12)
Avec la vidéo carrée. Lien en premier commentaire : « Le guide : https://portolea.com/fr/ ». 787 caractères.

> Où jeter l'ancre ce soir ?
>
> Portolea est en ligne : le guide nautique gratuit des Antilles, de Miami au Venezuela.
>
> Pour chacun des 750 ports et mouillages :
> → l'abri selon le vent, le fond, la tenue
> → les règles des parcs marins et la clearance
> → ce que vous trouvez à terre
> → la météo marine, rafraîchie toutes les 6 heures
>
> Le site croise les données publiques (OpenStreetMap, NOAA, douanes, parcs marins, fêtes et régates) et se met à jour chaque jour. Les équipages qui y passent notent les mouillages et corrigent les fiches.
>
> Pour préparer la croisière : un itinéraire jour par jour, à la mesure de votre bateau et de votre équipage, en livret PDF ou en film 3D.
>
> Gratuit, sans compte, en 5 langues.
>
> Chaque mouillage, cartographié ensemble.
>
> #Voile #Antilles #Caraïbes #Croisière

### Page Portolea : trois posts, un par semaine
1. La vidéo de lancement (§3 bis), « Où jeter l'ancre ce soir ? ».
2. Une fiche : Tyrrel Bay ou Le Marin, avec trois faits utiles (abri, clearance, services).
3. L'itinéraire : un programme de semaine aux Grenadines, avec 10 secondes du film 3D.

## 3 bis. Vidéo de lancement (36 s, produite le 03/12/2026)
Fichiers : `data/campagne/video/portolea-lancement-carre.mp4` et `-vert.mp4` (hors Git). Montage refaisable : `outils/video-lancement/`.
Légendes réelles : « 750 ports et mouillages, de Miami au Venezuela », « Abri selon le vent, fond, règles du parc marin »,
les sources (OpenStreetMap, météo NOAA toutes les 6 h, douanes, parcs marins, fêtes et régates, + vidéos, AIS, avis aux
voyageurs, « Le site se met à jour chaque jour »), « Et les équipages qui y passent le corrigent », « Votre croisière, jour
par jour », « … et en film 3D, au-dessus du relief », carte de fin : Portolea, « Chaque mouillage, cartographié ensemble », portolea.com (choix du fondateur, 03/12). Fiches filmées : Carlisle Bay (Barbade), Petite Grenade
(Martinique, 8,1/10), itinéraire « Les Grenadines » depuis Le Marin. Recompter « 750 » avant publication.

Scénario d'origine :
Le guide d'abord, les données ensuite, l'itinéraire à la fin ; le film 3D ne sert que de chute. Formats : carré 1:1
(LinkedIn, Facebook) et vertical 9:16 (Instagram, Reels). Sous-titres incrustés : la plupart des vidéos se regardent
sans le son. Captures du vrai site uniquement, aucune image inventée.

| Temps | Image | Texte à l'écran |
|---|---|---|
| 0-3 s | Carte des Antilles, les 753 repères s'allument du nord au sud | **Où jeter l'ancre ce soir ?** |
| 3-10 s | Zoom sur une baie (Anse Cochon ou Tyrrel Bay), la fiche s'ouvre : abri selon le vent, fond, houle, zone interdite au mouillage surlignée | 753 ports et mouillages, de Miami au Venezuela |
| 10-19 s | Les sources arrivent une à une dans la fiche : OpenStreetMap, météo NOAA à 7 jours, douanes, parc marin, bateaux au mouillage (AIS), fêtes et régates, vidéos | Toutes les données publiques, croisées sur une fiche · mises à jour chaque jour |
| 19-24 s | Un membre note le mouillage critère par critère, une correction apparaît | Et corrigé par les équipages qui y passent |
| 24-32 s | Formulaire d'itinéraire (dates, rythme, famille), programme jour par jour, puis 3 s de film 3D | Votre croisière, jour par jour |
| 32-35 s | Logo Portolea | Gratuit · 5 langues · portolea.com · *Informations indicatives, consultez les documents officiels* |

Honnêteté sur le « temps réel » : la météo se met à jour toutes les 6 heures, les bateaux au mouillage chaque jour
(seulement là où un récepteur AIS couvre la baie), les événements chaque semaine (workflow `meteo-ais.yml`, veille du lundi). Le texte dit donc « mises à jour chaque
jour », jamais « en direct ».

---

## 4. Facebook

### Page Portolea (FR / EN)
**FR** (avec la vidéo §3 bis) : Où jeter l'ancre ce soir ? Portolea répond pour 753 ports et mouillages des
Antilles : abri selon le vent, fond, règles du parc, services à terre. Le site croise toutes les données publiques
(météo, douanes, parcs, bateaux au mouillage, événements) et se met à jour chaque jour. Gratuit. Votre mouillage
préféré manque ? Proposez-le. portolea.com
**EN**: Portolea is live. 700+ Caribbean harbours and anchorages, free, with shelter by wind, services, park rules and
an itinerary you can watch as a 3D film. Is your favourite anchorage missing? Add it. portolea.com

### Message aux administrateurs de groupe (avant toute publication)
**FR** : Bonjour, je navigue aux Antilles depuis vingt ans et je lance un guide gratuit des mouillages. Puis-je le
présenter une fois dans le groupe ? Je respecterai vos règles et je répondrai aux questions.
**EN**: Hi, I've sailed the Caribbean for twenty years and I'm launching a free anchorage guide. May I post about it
once in the group? I'll follow your rules and answer questions.

### Post dans un groupe, après accord (un texte différent par groupe)
**FR, variante 1** : Je viens d'ouvrir un guide gratuit des mouillages des Antilles.
Pour le tester, j'ai besoin de marins qui connaissent {{lieu}} : la fiche dit-elle juste ? {{lien_fiche}}
**FR, variante 2** : Question aux habitués de {{lieu}} : quel abri par houle de nord ? Je compare avec ce que dit
Portolea, le guide gratuit que je viens d'ouvrir : {{lien_fiche}}. Corrections bienvenues.
**EN, variant 1**: I've just opened a free Caribbean anchorage guide. I need sailors
who know {{lieu}} to tell me if the page is right: {{lien_fiche}}
**EN, variant 2**: For anyone who knows {{lieu}}: how does it hold in a northerly swell? I'm checking it against
Portolea, the free guide I just opened: {{lien_fiche}}. Corrections welcome.

---

## 5. Forums, VHF, affiche

### Forums (Hisse et Oh, Cruisers Forum, YBW)
Même texte que la variante 1 des groupes, dans la section Antilles ou Caraïbes, en se présentant comme l'auteur.
Sail The World : annonces professionnelles réservées aux adhérents ; poster comme navigateur, sans lien commercial.

### Annonce au cruisers net du matin (30 secondes, rubrique « new arrivals » ou « general »)
**EN** : "Good morning, this is Benoit on {{bateau}}. I've put together a free online guide to Caribbean anchorages
and harbours, Portolea dot com. If you spot anything wrong for this bay, tell me on the radio or by email. Thanks,
{{bateau}} clear."
**FR (Le Marin)** : « Bonjour, ici Benoit sur {{bateau}}. J'ai fait un guide gratuit des mouillages des Antilles,
Portolea point com. Si vous voyez une erreur sur la baie, dites-le-moi. Merci, {{bateau}} terminé. »

### Affiche A5 (capitaineries, laveries, shipchandlers)
> **Où mouiller ce soir ?**
> 700 ports et mouillages des Antilles · abri par vent · services · règles du parc
> Gratuit · FR EN DE ES PL
> [QR code vers la fiche du lieu]  portolea.com
> Informations indicatives : consultez toujours les cartes et bulletins officiels.

---

## 6. Presse

### Communiqué (FR, presse nautique et locale)
**Titre** : Portolea, un guide gratuit des 700 escales des Antilles, ouvre le {{date}}

Benoit Bouffard navigue aux Antilles depuis vingt ans. Le {{date}}, il ouvre Portolea, un guide nautique gratuit qui
couvre plus de 700 ports, marinas et mouillages, de Miami au Venezuela, en français, anglais, allemand, espagnol et
polonais.

Chaque fiche donne l'abri selon le vent, les services du port, la clearance et les règles des parcs marins. Le
générateur d'itinéraires propose une croisière jour par jour selon le bateau, l'équipage et les événements locaux,
et la restitue en livret PDF ou en film 3D au-dessus du relief.

Les loueurs et agences peuvent envoyer ces itinéraires à leurs clients sous leur propre marque. Les plaisanciers notent
les mouillages et corrigent les fiches.

Portolea vit de la publicité et de liens affiliés signalés. Les informations restent indicatives et ne remplacent pas
les cartes et bulletins officiels.

Contact presse : Benoit Bouffard, benoit@portolea.com · portolea.com
Visuels : carte des Antilles, fiche du Marin, film 3D (lien de téléchargement à joindre).

### Press release (EN)
**Headline**: Portolea, a free guide to 700 Caribbean harbours and anchorages, opens on {{date}}

Benoit Bouffard has sailed the Caribbean for twenty years. On {{date}} he opens Portolea, a free cruising guide to more
than 700 harbours, marinas and anchorages from Miami to Venezuela, in English, French, German, Spanish and Polish.

Each page gives shelter by wind direction, harbour services, clearance and marine park rules. The itinerary planner
builds a day-by-day cruise around the boat, the crew and local events, and delivers it as a PDF booklet or a 3D film
over the terrain.

Charter companies and agencies can send these itineraries to their clients under their own brand. Sailors rate
anchorages and correct pages.

Portolea is funded by advertising and labelled affiliate links. Information is indicative and does not replace
official charts and forecasts.

Press contact: Benoit Bouffard, benoit@portolea.com · portolea.com

### Caribbean Compass (EN) : une info utile, pas une annonce
Proposer un article « How to read an anchorage's shelter before you get there » (houle, vent, fond, tenue), illustré
par trois mouillages, avec Portolea cité en une ligne dans la signature.

### Mot d'accompagnement aux rédactions (FR / EN / DE / PL)
**FR** : Bonjour, ci-joint le communiqué de lancement de Portolea. Je peux vous ouvrir un accès avant le {{date}} et
répondre à une interview.
**EN**: Hello, please find attached the launch release for Portolea. I can give you early access before {{date}} and
I'm available for an interview.
**DE**: Guten Tag, anbei die Pressemitteilung zum Start von Portolea. Gern gebe ich Ihnen vor dem {{date}} Zugang und
stehe für ein Interview bereit.
**PL**: Dzień dobry, w załączeniu informacja prasowa o starcie Portolea. Mogę udostępnić serwis przed {{date}} i chętnie
udzielę wywiadu.

---

## 7. Calendrier d'envoi
| Quand | Qui | Quoi |
|---|---|---|
| J-10 | Presse nautique et locale (G1, G2) | communiqué, accès en avant-première |
| J-7 | Marinas, offices, parcs (B1, B2, C, H1) | « vérifiez votre fiche » |
| J0 | Tous | post LinkedIn et page Facebook ; e-mails loueurs, plateformes, agences (A, B3) |
| J0 à J+14 | Groupes Facebook, forums | après accord des admins, un groupe par jour |
| J+3 | Fédérations, associations (D) | e-mail et proposition d'article |
| J+7 | Sans réponse | une relance, puis arrêt |
| Sur place | Le Marin, Bas-du-Fort, Rodney Bay, Grenade | affiches, nets VHF |

Textes allemand, polonais et espagnol à faire relire par un locuteur natif avant envoi.
