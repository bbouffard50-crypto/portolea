# Test de véracité Antilles, 23/12/2026 : notes des quatre vérificateurs

Faits ligne à ligne : `data/review/veracite-test-antilles.csv` (290 faits, 12 fiches). Méthode : `outils/veracite/methode.md`. Proposition : `docs/VERACITE.md`.
Chaque bloc liste ce qui a surpris, les cas limites de la grille, les sources officielles à ajouter à `sources-reference.csv`, et « ce qu'un navigateur local dirait » de chaque fiche : c'est la liste des corrections à faire.

# Lot A — Le Marin, Marina Bas-du-Fort, Deshaies

## Notes

### Ce qui a surpris
- Les trois exploitants/autorités publient l'essentiel en clair, mais pas là où le dossier regardait : au Marin, le canal VHF 09 n'est que sur le plan PDF du port (image, lu par OCR), pas dans les pages HTML ; à Bas-du-Fort, les faits durs (VHF, station 7h-19h, 4 carburants, élévateur, téléphone zone technique) sont sur `/services` et `/contact`, pages absentes du dossier qui ne citait que l'accueil, `/tarifs` et `/présentation`.
- La liste officielle des points de clearance (douane, 15/12/2025) est la meilleure source unique du lot : elle donne pour chaque point le prestataire, le téléphone, le mail et les horaires. Elle contredit directement la fiche Deshaies (Le Pélican n'est plus le point agréé : c'est le service portuaire de la mairie) et donne des horaires différents de ceux du Marin publiés par l'exploitant.
- Les horaires sont le point faible généralisé : au Marin, trois versions coexistent (fiche 14h-17h en haute saison, exploitant 14h-16h30 toute l'année, douane 8h-17h), et la station carburant a deux horaires (exploitant 8h-17h15, douane 7h30-13h/14h-17h). Aucune n'est falsifiable sans appel téléphonique.
- Bas-du-Fort : la fiche dit « environ 1 000 places » et « 60 m », l'exploitant dit 1 260 places + 50 bouées (à l'îlet Cochon, hors bassin) et 50 m au quai d'honneur. Le 60 m vient de Dockwalk, repris par l'agent.
- Les « Propositions de l'agent » acceptées en origine « fondateur » (D057) ont pour sources réelles, sur ces trois fiches : Boatcible (article commercial du 13/11/2026, qui recopie lui-même Figaro Nautisme et des « fiches port » non sourcées), Noonsite et Navily (interdits), Yachtbooker (loueur), Dockwalk. Quand la seule source trouvée pour un fait est l'article qui l'a produit, je l'ai noté « introuvable, 0 source » : une origine n'est pas une vérification (prix du Marin 0,72 €/pied, places visiteurs 200, longueur max 15 m à Deshaies, aide à l'amarrage au Marin).
- Deshaies : trois attributs « guide (auto) » contredisent le texte de la même fiche (svc_eaux_noires = sur_place alors que le texte dit « aucune installation » ; svc_toilettes_tarif = gratuit contre « petite participation » ; svc_essence/svc_gazole = sur_place contre « pas de pompe sur l'eau »). L'extraction automatique des services depuis le texte produit des faux positifs sur les négations.
- Le nombre de bouées de Deshaies (45) ne correspond à rien : 32 bouées (dont 4 pro) et un projet de 50 selon l'interview de la commune (Figaro Nautisme, 08/2025). Le 22-25 € est en fait 20-25 €.

### Cas limites de la grille
- Deux publications nautiques indépendantes (Yachting Monthly 2018, Cruising Club of America 2024) qui concordent restent en C faute de source O/E : pour un mouillage communal sans site web (Deshaies), la grille plafonne mécaniquement à C sauf pour ce que la douane publie. Proposer : « deux P indépendantes et datées concordantes = B ».
- Un fait publié « vrai » mais dont la valeur correcte est plus favorable (tirant d'eau 4 m publié, 4,80 m réel ; pharmacie « proximité » alors qu'elle est sur le port) : j'ai noté « partiel » ou « confirme » selon que l'écart touche la sécurité ou non. La grille ne distingue pas sous-estimation prudente et erreur.
- Désaccord entre O et E récents (horaires du Marin, station carburant) : X est sévère pour un fait que seul un appel tranche ; peut-être un grade « X-horaire » ou simplement afficher les deux valeurs avec leur source.
- Source O ancienne mais sur un fait durable (balisage de la baie du Marin, communiqué préfectoral 2017 ; règlement ZMEL 2021) : j'ai compté la source, la règle « avant 2022 ne compte pas » ne devrait viser que les faits périssables, ce qu'elle dit déjà, à garder.
- Sites bloqués (403 au curl et au WebFetch) : figaronautisme.meteoconsult.fr (toutes pages, y compris le bloc-marine qui donne VHF, places, travel-lift), politique.pappers.fr (PV du conseil municipal de Deshaies du 30/10/2025 sur le budget « Port et Plaisance »), yachtinsidersguide.com. Les contenus Figaro n'ont été lus que via les extraits de recherche et la reprise Boatcible : notés P mais fragiles.
- PDF : pas de pdftotext ni poppler sur la machine ; PDFKit via `swift` extrait le texte, et le framework Vision (OCR) lit les PDF-images (plans du Marin, arrêté ZMEL scanné). Recette réutilisable dans `work/pdf.swift` et `work/ocr.swift` du scratchpad.
- Origine « connaissance » du modèle (svc_huiles, langues, saison…) : quand E ou O la confirment (huiles au Marin, wifi à Bas-du-Fort), la grille la note A, ce qui est juste, mais la fiche devrait alors changer d'origine.

### Sources O/E à ajouter à sources-reference.csv
- Le Marin : `https://www.sudnautique.fr/fr/port-de-plaisance/6/4` (clearance, eaux noires, wifi, Cruisers Net VHF 8 à 8h15), `/9/4` (station : gasoil, gasoil détaxé, 8h-17h15), `/19/4` (urgences : VHF 16, douane, PAF, gendarmerie), `/5/4` (horaires, plans), `https://sudnautique.fr/download/7_792_05afccd1f2fae78a3129005ad6856192.pdf` (plan du port avec « Canal VHF 09 », zones de mouillage A/B/C), `https://sudnautique.fr/download/9_526_27dbfd23da5c911af8e4456fa3500548.pdf` (tarifs wifi), `https://www.dm.martinique.developpement-durable.gouv.fr/IMG/pdf/20210409_ap_regl_police_zmel_baie_du_marin.pdf` (règlement de police ZMEL : ancre interdite dans la zone, bouées blanches, amarrage à couple interdit, pêche interdite), `https://www.martinique.gouv.fr/index.php/contenu/telechargement/16867/118049/file/Note%20synthese%20DM.pdf` (ZMEL 160 bouées, trous à cyclone interdits sauf alerte, AP 18/07/2018), `https://www.dm.martinique.developpement-durable.gouv.fr/IMG/pdf/rapport_ports_2017_-_partie_plaisance.pdf` (rapport DM 2017, référence historique), `https://www.martinique.gouv.fr/index.php/contenu/telechargement/9765/75962/file/CP%20Nouveau%20balisage%20maritime%20de%20la%20baie%20du%20Marin.pdf`. Les deux PDF « vérifiés » du dossier (7_381 et 7_792) sont des plans en image : à marquer comme tels.
- Bas-du-Fort : `https://www.marinaguadeloupe.com/services` (VHF 9, service marin 7h-20h, station 7h-19h et 4 carburants, zone technique et téléphone), `/contact` (horaires et VHF), `/infospratiques` (numéros d'urgence, pharmacie, médecins), `/services-6` (eaux grises 15 €, conciergerie). La liste douane donne aussi le portable 0690 35 19 19 et `info@marinaguadeloupe.com`.
- Deshaies : la liste douane (`liste-points-clearance-agrees-mise-a-jour.pdf`) est la seule source O vivante : service portuaire de la mairie, `alefort@villededeshaies.fr`, 0690 25 37 80. `villededeshaies.fr` ne contient rien sur le port (pages tourisme vides). À chercher hors ligne : la délibération tarifaire du budget annexe « Port et Plaisance » (PV du 30/10/2025, sur pappers, bloqué) et l'arrêté préfectoral 2018/116 (activités nautiques, bande des 300 m). Publication utile : `https://cruisingclub.org/sites/default/files/files/Guadeloupe%20Cruise%20Final.pdf` (CCA, 03/2024 : bureau douane en conteneur, horaires, ponton).
- Bloqués, à ne plus tenter en automatique : figaronautisme.meteoconsult.fr, politique.pappers.fr, yachtinsidersguide.com.

### Un navigateur local dirait…
- Le Marin : « Appelle le 09 avant la passe, mais ne te fie pas aux horaires de la fiche : la capitainerie ferme à 16h30, et la clearance se fait au comptoir jusqu'à 16h30 tous les jours. Il n'y a pas d'essence à la station du port, seulement du gasoil. Les tarifs visiteurs ne sont pas en ligne, demande-les à la réservation. Dans la baie, l'ancre est interdite dans la ZMEL et dans les trous à cyclone hors alerte. »
- Bas-du-Fort : « C'est 1 260 places, pas 1 000, et la clearance à la capitainerie coûte 5 €. Le sans-plomb et le gasoil sont à la station en face de la capitainerie, 7h-19h tous les jours. Si tu es en catamaran, compte 1,5 fois le tarif. Les bouées sont à l'îlet Cochon, pas dans le port. »
- Deshaies : « Le Pélican, c'est fini depuis 2024 : la douane est dans le conteneur blanc sur le parking, le matin en semaine, et la mairie gère les bouées (0690 25 37 80). Compte 32 bouées, pas 45, souvent prises par les locaux, 20-25 € ; mouille à l'ancre sur le sable hors du chenal avec beaucoup de chaîne, le vent descend des mornes en rafales. Pas de carburant sur l'eau, pas d'eau sur bouée. »

---

## Notes — lot B (Pain de Sucre, IGY Rodney Bay Marina, Port Elizabeth/Bequia)

### Ce qui a surpris
- **Bequia, horaires de douane** : la fiche dit « lun–ven 8 h–16 h, réduits le week-end » ; la douane SVG (customs.gov.vc/contact) publie **lun–sam 8 h 30–18 h, dim 9–12 h et 15–18 h**. C'est l'erreur la plus coûteuse du lot : un équipage peut renoncer à une clearance du soir ou du dimanche pourtant possible.
- **Rodney Bay, longueur max 80,8 m** : l'exploitant, un guide superyacht et un hôtel voisin donnent **285 ft = 86,8 m**. Faute de frappe probable, passée au travers de la relecture « fondateur ».
- **Pain de Sucre, attribut `amarrage = ancre;bouee`** alors que `statut_detail` dit « ancrage interdit ». Contradiction interne visible sur la fiche (pictogramme ancre).
- **Sources interdites en origine réelle** : `longueur_max = 45` (Bequia) vient de Navily, `prix_montant = 60` et `prix_detail` (Bequia) de Noonsite, `affluence = plein` (Saintes) d'un rapport Noonsite de **2014**. Les trois sont affichés « fondateur » (D057). Aucune source autorisée ne confirme le 45 m ni le 60 XCD.
- **Daffodil VHF 67** (Bequia) : aucune occurrence nulle part ; les sources disent canal 16 (OCC, ancien) ou 68 (canal local). **Belmont Shoal** : toponyme introuvable, et bequia.travel dit « pas de haut-fond dans le chenal principal » ; le danger connu est Devil's Table au nord. **« Bequia Express » barge carburant** : c'est une compagnie de ferries, probable confusion du rédacteur.
- **Pain de Sucre, 12 bouées** : exact dans le dossier ZMEL de mars 2022, mais **6 bouées supplémentaires** étaient demandées (zone 2, bateaux < 18 m) : le total 2026 peut être 18. Le ZMEL dit aussi : protégé de la houle d'Est, **ouvert au Nord et à l'Ouest**, fond sable et blocs, 0 à –25 m, Pain de Sucre en site classé.
- Rodney Bay : fiche globalement solide (18 confirmés / 27) parce que l'exploitant publie une fiche technique. Les deux trous : horaires carburant (7 h 30–17 h 30, aucune source autorisée) et tension 110/220 V (non publiée par IGY, sites tiers contradictoires).

### Cas limites de la grille
- **Deux ou trois sources P/C concordantes sans O/E** (barge Daffodil : Cruising World 2024 + OCC + bequia.travel ; eau par bateau-citerne ; abri/roulis Bequia) plafonnent à **C** comme une source P isolée. Un cran intermédiaire (« B- » : ≥ 2 P/C indépendantes et récentes) distinguerait mieux ces faits des vrais faits à source unique.
- **Source O exacte mais ancienne pour un fait périssable** (12 bouées, ZMEL 2022) : la grille donne C alors que la valeur était juste à sa date ; « partiel » + C est défendable mais perd l'information « officiellement vrai en 2022 ».
- **Faits déduits** (221 places visiteurs = 253 − 32) : ni vrai ni faux, « non_verifiable » ; la grille devrait interdire d'afficher un nombre calculé par l'agent comme un fait.
- **Contradiction interne de la fiche** (ancre/bouée) : aucune case de la grille ; j'ai mis X.
- **Négations** (pas de pompage eaux noires, pas de services nautiques dans l'anse) : quasi toujours « introuvable » ; elles devraient porter une origine explicite ou disparaître.
- Un fait dont la **seule** source est une page gouvernementale scannée illisible (AP 329/2023 herbiers) : j'ai compté le titre officiel comme source O ; à trancher.

### Sources O/E à ajouter à sources-reference.csv
- Guadeloupe/Saintes : `https://www.douane.gouv.fr/sites/default/files/2026-01/30/liste-points-clearance-agrees-mise-a-jour.pdf` (points de clearance agréés, 15/12/2025, LSM 3 rue Jean Calot, +590 590 815 357) ; `https://www.guadeloupe.developpement-durable.gouv.fr/IMG/pdf/cerfa_annexe_7_analyse_environnementale.pdf` et `…/cerfa_annexe_8_coordonnees_des_mouillages.pdf` (ZMEL Terre-de-Haut : zones, nombre et coordonnées des bouées) ; `https://www.dm.guadeloupe.developpement-durable.gouv.fr/arrete-sur-la-protection-des-herbiers-a462.html` (AP 329/2023) ; la page réglementation DM cite un **arrêté 2026-226 du 05/06/2026** (navigation et mouillage dans la bande littorale) à lire ; `https://www.ctmdeher.com/` (ferries). Le site de la mairie ne contient rien sur le mouillage (page « la mer » vide).
- Sainte-Lucie : `https://www.stlucia.org/en/plan-your-saint-lucia-trip/navigation-clearance/` est déjà là et vaut de l'or (24 h, frais heures sup, ports d'entrée, 253 places) ; ajouter `https://worldcruising.com/` (ARC), `https://www.islandwaterworld.com/about` (E), `https://www.tyha.co.uk/marina-details/rodney-bay-marina` (P). customs.gov.lc est une appli JS vide en curl.
- SVG/Bequia : `https://customs.gov.vc/contact` (horaires Bequia, téléphone) ; `https://discoversvg.com/what-to-do/yachting/` (ports d'entrée, cruise tax) ; `https://thecssn.org/incidents/…` (CSSN, P, incidents datés) ; `https://bequia.travel/sailors.html` (C, utile) ; `https://www.svgyachtservices.com/` (agent, page JS). bequiatourism.com ne parle pas de plaisance.

### Faits absents des fiches, trouvés en passant
- Saintes : LSM VHF 08 et capitainerie VHF 12, téléphone LSM, clearance dématérialisée (imprimer l'attestation), ~80 bouées dans toute la baie, 30 bouées supplémentaires… (Boatcible 2026, C).
- Rodney Bay : horaires douane/immigration sur place lun–ven 8 h 30–13 h et 14 h–16 h (IGY), heures sup EC$10/15, Port Health avant la douane, 30 bouées dans le lagon (Bay Gardens).
- Bequia : cruise tax EC$35/personne/mois (discoversvg via recherche), téléphone douane, agression signalée 10/05/2025 et vols d'annexes à l'eau fin 2025–2026 (CSSN), marina à quai jusqu'à 160 ft.

### Sites bloqués ou muets
figaronautisme.meteoconsult.fr (403 curl et WebFetch), cruiserswiki.org (403), onboardonline.com (403), doyleguides.com (pages libres = intro seulement), customs.gov.lc (JS), svgyachtservices.com et sailspo.com (JS), PDF IGY 2021 (image). Les PDF gouv.fr ont été lus via Quartz (JXA) faute de pdftotext.

### « Un navigateur local dirait… »
- **Pain de Sucre** : « prends une bouée, il n'y a que ça, appelle LSM sur le 8 ou la capitainerie sur le 12, et ne t'attends pas à 13 € — demande le tarif ; par houle de nord ça roule. »
- **Rodney Bay** : « VHF 16, ils t'attendent au ponton, tout le monde est dans le même bâtiment (santé, douane, immigration), 253 places, 4 m, et fais-toi préciser la tension avant de brancher. »
- **Bequia** : « la douane est ouverte tard et le dimanche, face au quai des ferries ; mouille sur sable hors chenal, vérifie la tenue, et remonte l'annexe la nuit — c'est elle qu'on vole. »

---

# Lot C — Prickly Bay (Grenade), English Harbour (Antigua), Simpson Bay (Sint Maarten)

72 faits, 25 recherches WebSearch sur 40, HTTP via curl + WebFetch. Fichier : lot-C.csv (72 lignes + en-tête).

## Notes

### Ce qui a surpris
- **Prickly Bay : la fiche se contredit.** Le texte du guide dit « douane et immigration à Prickly Bay Marina, tous les jours », l'attribut dit `clearance = non ; bureau fermé depuis le Covid`. La Grenada Ports Authority (O) liste Prickly Bay parmi ses 7 ports d'entrée (« port of entry for yachts only ») et la Grenada Tourism Authority (O) dit que la marina héberge douane, immigration et santé 7 j/7. Réserve : la page Sailing de puregrenada.com ne liste Prickly Bay que comme point de sortie, et les pages O se contredisent donc entre elles. La version « fermé depuis le Covid » est une rumeur de 2022 jamais réactualisée.
- **Prickly Bay : chiffres pris chez Navily.** « Env. 50 bouées, longueur max 20 m, VHF 68 » est exactement la fiche Navily (le résumé de recherche l'a montré). Aucun exploitant ne publie ces trois chiffres. Le domaine moorsafegrenada.com (opérateur Moorsafe) est parqué ; Gren-Moor (cité dans le brief) est à Grand Anse, pas à Prickly Bay.
- **Prickly Bay : aéroport.** L'agent place l'aéroport Maurice-Bishop à Pearls (nord-est) ; il est à Point Salines, 2,6 km du repère. `svc_aeroport = absent` est faux (seuil 3 km).
- **English Harbour : tirant d'eau 6 m** contredit la profondeur 4–5 m de la même fiche ; l'agent l'avait noté « faible », l'auto-acceptation D057 l'a publié quand même. Le téléphone +1 268 460 1053 n'existe dans aucune source ; la NPA publie 481 5021/22. Les horaires officiels sont lun–sam (pas dimanche).
- **English Harbour : eSeaClear obligatoire** est vrai (customs.gov.ag : « Each vessel must prepare an eSeaclear notification prior to their arrival »), alors que la plupart des guides le présentent comme facultatif. Bon point pour la fiche.
- **English Harbour : carburant.** La fiche renvoie à Falmouth ; Antigua Slipway, dans English Harbour même, a un quai à carburant (gazole détaxé, essence, eau).
- **Simpson Bay : le bureau de clearance a déménagé.** Ponton de police fermé le 7/10/2026 ; SLAC + immigration au Ferry Dock de l'aéroport PJIA depuis le 9/11/2026 pour 2–3 mois. Toute fiche qui dit « poste de police à l'ouest du pont » est fausse cet hiver.
- **Simpson Bay : profondeur 5–12 m** n'est soutenue par personne (SMMTA 3–4,5 m, guide 5–10 m, blog 3–6 m). La SLAC publie le droit de clearance (5/10/20 $ selon GT) : « montants non publiés » est partiellement faux.
- **Horaires du pont** : la sortie de 16 h passe à 15 h le 10/12/2026 (SMMTA et SLAC concordent) — fait périssable à surveiller.
- Les séries CSSN continuent en 2026 à Prickly Bay (16/06/2026) et Simpson Bay (10 incidents févr. 2025–juin 2026) : les `surete_note` datées 2024 / janv. 2025 vieillissent.

### Cas limites que la grille note mal
- **CSSN (thecssn.org)** est classé P par la grille → un fait de sûreté confirmé par le registre de référence ne dépasse pas C. Il faudrait le traiter comme E (registre d'incidents de première main, daté).
- **Associations professionnelles** (SMMTA, ABYMA, MAYAG) : classées E ici, mais la grille ne les nomme pas. À trancher.
- **Faits géométriques** (distance aéroport calculée depuis Wikidata/Wikipédia) : une seule source D → C, alors que le calcul est certain.
- **Faits « l'exploitant ne publie pas »** (nombre de places à Clarkes Court, places à Prickly Bay Marina) : « introuvable » est correct mais un lecteur conclura « à vérifier » alors que l'exploitant refuse simplement de publier.
- **Fait vrai puis périmé** (bureau SLAC) : verdict `partiel` + grade `X` est le seul encodage possible ; prévoir un verdict `perime`.
- **Chiffres concordants mais tous de 2023** (bouée 20 $/115/230) : C par la règle des 24 mois, bien que deux sources indépendantes concordent. Correct, mais la fiche devrait afficher « 2023 » en clair (elle le fait).
- **Sources O qui se contredisent** (puregrenada Sailing vs puregrenada PBM vs grenadaports) : la grille n'a pas de case « O contre O ».
- Pages officielles périmées : grenadaports.com cite encore un travelift de 35 t pour Spice Island (70 t aujourd'hui) ; le site PBM affiche des horaires de bar, pas de marina.

### Sources O/E à ajouter à sources-reference.csv
- Grenade : `https://www.puregrenada.com/prickly-bay-marina/` (GTA, douane sur place) ; `https://www.spiceislandmarine.com/services` et `/pricing` (travelift 70 t, tarifs 2026) ; `https://www.clarkescourtmarina.com/` (242 t, tél) ; `https://pricklybaymarina.com/` (tél, Moorsafe) ; `https://thecssn.org/?s=Prickly+Bay` ; `https://www.theca.org.uk/news/captains-mate-of-the-month-prickly-bay` (P, 2024). Retirer `moorsafegrenada.com` (domaine parqué) ; `customs.gov.gd` en 522, `mayag.gd` injoignable, `edcard.gov.gd` en 429.
- Antigua : `https://customs.gov.ag/page/temporary-importation` (ports d'entrée légaux, eSeaClear obligatoire) ; `https://abyma.ag/yachting/...` (ports-of-entry, yacht-entry-and-clearance-procedures, marinas, anchorages ; abma.ag redirige vers abyma.ag) ; `https://www.nationalparksantigua.com/marina/` (services, tél, horaires) ; `https://www.antiguaslipway.com/services-2` et `/faq` (rail 265 t, 61 m, quai carburant) ; `https://www.antigua-marina.com/` (Falmouth Harbour Marina) ; `https://www.eseaclear.com/`. Barème des droits de mouillage NPA : introuvable en ligne hors sources interdites.
- Sint Maarten : `https://yachtingstmaarten.com/clearance-regulations/` et `/bridge-times-anchorage/` (SMMTA, à jour au jour près) ; `https://yachtingstmaarten.com/simpson-bay-lagoon-authority-relocates-to-temporary-office-at-airport-ferry-dock/` ; `https://portstmaarten.com/slac/` lisible seulement via WebFetch (403 en curl) ; `https://thecssn.org/?s=Simpson+Bay` ; `https://www.sintmaartengov.org/news/...KPSM...` (O, vols 12/2024). `sxmbridge.com` injoignable.

### Blocages
- 403 en curl : portstmaarten.com (tout le site), cruiserswiki.org, antiguanice.com, yachting-pages.com. WebFetch passe pour portstmaarten.com.
- Doyle Guides : PDF Grenade 2021-2022 téléchargé (5 Mo) mais texte non extractible sans pdftotext.
- Les résumés WebSearch citent massivement Noonsite/Navily/NoForeignLand ; rien n'en a été retenu, mais trois attributs de la fiche en proviennent (Antigua `approche`, Sint Maarten `surete`/`surete_note` via noonsite ; Grenade `bouees` identique à Navily).

### « Un navigateur local dirait… »
- Prickly Bay : « Tu peux clearer ici, à l'étage de la marina, même le dimanche avec surtaxe ; prends une bouée Moorsafe par téléphone ou mouille au sud par 10 m, et remonte l'annexe la nuit. »
- English Harbour : « Fais ton eSeaClear avant d'arriver, va au bureau du Dockyard (fermé le dimanche), compte 4 m d'eau, pas 6, et le fuel est au Slipway, pas seulement à Falmouth. »
- Simpson Bay : « Cet hiver la clearance et la SLAC sont au ferry dock de l'aéroport, pas au poste de police ; mouille par 4–5 m de sable, ça roule, et la sortie du pont est passée à 15 h. »

---

# Lot D — Gustavia, Prince Rupert Bay, Clifton Harbour : notes de vérification (23/12/2026)

Bilan : 68 faits (Gustavia 24, Prince Rupert Bay 21, Clifton 23). 25 recherches WebSearch sur 40, le reste en curl.
Résultats Noonsite remontés par le moteur ont été ignorés comme sources (règle projet) ; seules les pages ouvertes sont citées.

## Notes

### Ce qui a surpris
- Gustavia : le site officiel du port se contredit lui-même. Le bandeau de toutes ses pages dit « vitesse limitée à 3 nœuds dans le chenal »,
  mais la note de la direction du port du 15/11/2026 et l'interview du directeur (radar verbalisant depuis le 1/12/2026) disent 5 nœuds
  dans toute la zone portuaire. La fiche a copié le bandeau périmé.
- Gustavia : horaires publiés faux (lun–sam 7h30–12h / 14h–17h) alors que le port annonce 7 j/7, toute l'année, 7 h–18 h.
- Gustavia : le téléservice officiel de clairance (clairances.portdegustavia.fr) exige de confirmer la possession de la déclaration de sortie
  du port précédent signée et tamponnée. La fiche présente cette règle comme un témoignage de navigateurs : c'est une règle officielle.
- Gustavia : le règlement particulier de police (cité par Minted Yachts, PDF comstbarth.fr non récupérable : lien mort) dit
  « aucune réservation n'est possible », attribution par ordre d'arrivée. La fiche dit l'inverse (« réserver », « réservations confirmées »).
- Gustavia : nouvelle station carburant maritime sur l'Épi du port de commerce, 24 h/24, carte bancaire seule, depuis le 6/12/2026 ;
  local à déchets de l'Épi obligatoire pour tous les bateaux au mouillage dès le 1/12/2026 (« aucune tolérance »).
- Gustavia : la réserve marine et la baie de Colombier sont interdites aux navires ≥ 25 m (téléservice) ; absent de la fiche.
- Prince Rupert Bay : l'immigration (tampon passeport) se fait au poste de police du bourg, pas au quai de Cabrits où est la douane
  (trois sources dont un récit de février 2025). La fiche fusionne les deux.
- Prince Rupert Bay : le site de PAYS se nomme « Portsmouth Association of Yacht Security » ; il ne publie ni nombre de bouées ni tarif.
- Prince Rupert Bay : une marina de 150 places (Bell Hall, Portsmouth) est en chantier, livraison annoncée T1 2027 : « aucune marina » restera vrai peu de temps.
- Clifton : la fiche ne mentionne nulle part l'ouragan Béryl (1/7/2024, > 95 % des logements détruits). Le texte publié envoie encore la
  clearance à l'aéroport alors que l'attribut clearance_detail (fondateur) dit « près de la place centrale » : la fiche se contredit.
  Réalité 2025 : douane et immigration derrière le restaurant Bougainvilla (Doyle, Acquera) ; douane SVG : bureau du port lun–ven 8 h–16 h,
  tél. 485 8294 (le 458 8360 publié est le bureau douane de l'aéroport).
- Clifton : Captain Gourmet fermé (Doyle), Erika's parti à Bequia puis devenu agent Acquera basé à Canouan, Anchorage Yacht Club rasé.
  Trois noms de la fiche désignent des services disparus ou déplacés.
- Clifton : nouveau terminal ferry + marché ouverts le 11/10/2025 ; aéroport opérationnel (rouvert le 28/5/2026 après travaux de piste).
- Clifton : CSSN documente en 2024 une annexe « retrouvée » contre 500 US$ et des menaces de mort par un vendeur de bouées ;
  « surete = vols » est en dessous de la réalité (extorsion, menaces).

### Faits que la grille note mal (cas limites)
- Deux ou trois sources P concordantes sans O/E (ex. Clifton clearance derrière Bougainvilla : Doyle + Acquera ; Portsmouth immigration au
  poste de police : SYSG + CC + récit) ne peuvent dépasser C. La grille devrait prévoir « A- » ou « B » pour ≥ 2 P indépendantes et récentes.
- Un communiqué officiel repris par la presse (note de la direction du port de Gustavia dans le Journal de Saint-Barth) : noté O ici
  (auteur = port) mais le domaine est un journal. À trancher : O si texte signé par l'autorité et reproduit intégralement.
- Un règlement officiel cité textuellement par une source P (Minted cite le règlement de police de Gustavia) : noté P. Même question.
- Grille TCMP officielle de janvier 2023 (35 mois) : O « trop ancienne » pour un prix → C seule, mais Doyle 2025 la confirme → A.
  Sans la confirmation P, un tarif officiel toujours en ligne tomberait à C : trop sévère quand la page de l'autorité le présente comme en vigueur.
- Conversions arithmétiques (60 XCD = 22,22 US$) : « confirme A » hérite des sources du fait source ; la grille ne prévoit pas ce cas.
- Fait exact mais incohérent à l'intérieur de la fiche (Prince Rupert Bay : « ancre 4–10 m » dans le texte, « 5–12 » en attribut ;
  Clifton : clearance aéroport vs place centrale) : la grille n'a pas de verdict « incohérent ». Noté « partiel » ou « contredit ».
- Fait vrai dont l'objet a disparu (Erika's à Clifton, AYC) : « partiel » est flou ; un verdict « périmé » serait plus juste.
- « introuvable » avec une source négative (Acquera : front de mer rasé) : noté 0 avec nb_sources = 1. À clarifier.
- Noms d'origine : « fondateur » recouvre ici au moins 12 valeurs proposées par l'agent (connaissance ou figaronautisme, page jamais ouverte, HTTP 403).

### Sources O/E ignorées par les dossiers, à ajouter à sources-reference.csv
- Gustavia : https://clairances.portdegustavia.fr/home.php?ins=plaisance.php (téléservice, règle des 25 m, certificat de sortie) ;
  https://portdegustavia.fr/port-plaisance-gustavia/horaires-ouv-port-plaisance , .../services-port-plaisance , .../contacts-port-plaisance ;
  Journal de Saint-Barth rubrique port (notes officielles du port, nouveautés, bilan annuel) ;
  règlement particulier de police du port : le lien comstbarth.fr/iso_album/reglement_police_port.pdf est mort, à retrouver.
  À retirer : reservenaturellestbarth.com (domaine squatté, contenu sans rapport) ; Figaro Nautisme (HTTP 403 systématique).
- Prince Rupert Bay : https://www.domports.daspa.dm/ (autorité portuaire : ferries, Cabrits) ; https://www.forestry.gov.dm/units/national_parks/
  (réserve marine de Cabrits) ; https://paysdominica.com/services , /faqs , /contact ; annuaire gouvernemental dominica.gov.dm/government-directory
  (douane Portsmouth 266 4340) ; https://edcard.dominica.gov.dm/ (formulaire d'immigration en ligne). customs.gov.dm est une application JS sans contenu yachts lisible.
- Clifton : https://customs.gov.vc/contact (bureaux Union Island port et aéroport, horaires, téléphones) ; https://www.tobagocays.org/regulations-fees/
  et le PDF New-Fees-TCMP ; https://doyleguides.com/windward-updated-guides/ (mises à jour post-Béryl, gratuites) ; gov.vc (communiqués ports,
  terminal ferry) ; https://www.safetyandsecuritynet.org/ (incidents) ; https://www.acquerayachting.com/update-grenadines-dominica/ (état des lieux nov. 2025).
  Bougainvilla et Tenuta Resort (agent clearance à Chatham Bay, 100 EC$, WhatsApp +1 784 433 9685) à documenter.

### « Un navigateur local dirait… »
- Gustavia : « Appelle le 12 avant d'entrer, garde ta sortie tamponnée de Saint-Martin, 5 nœuds dans la rade (le radar flashe), et n'espère
  pas réserver : c'est premier arrivé, premier servi, les gros yachts au quai de Gaulle. La capitainerie est ouverte tous les jours 7 h–18 h. »
- Prince Rupert Bay : « Appelle PAYS sur le 16, prends une bouée (12 US$), fais la douane au quai de Cabrits puis le tampon au poste de police
  en ville. Le week-end ça coûte plus cher. Ne laisse pas ton annexe traîner au sud de la baie. »
- Clifton : « Depuis Béryl, la douane c'est derrière le Bougainvilla, pas à l'aéroport. Bouée du parc 60 EC$, ancre sur le sable sinon.
  Ferme ton annexe à clé et ne cède pas aux vendeurs de bouées agressifs. Captain Gourmet et l'AYC n'existent plus ; le marché a rouvert en octobre 2025. »
