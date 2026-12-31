# Véracité des faits : recouper les sources, noter chaque fait, publier selon la note

Proposition du 23/12/2026 (D148, lots 1 et 2 faits le 29/12 sur le « Oui, lot 1 puis 2 » du fondateur, non commités). Déclencheur : les groupes Facebook du 22/12 (« your information is all crap »), voir `data/campagne/retours-facebook.md`. Test grandeur nature sur 12 fiches des Antilles : `data/review/veracite-test-antilles.csv` (290 faits) et `docs/veracite-test-antilles-notes.md`.

## 1. Constat : d'où viennent les faits affichés aujourd'hui

Mesure du 23/12 sur les 771 fiches des Antilles (20 555 attributs affichés, `outils/veracite/` pour refaire le calcul) :

| Origine réelle de l'attribut | Part | Ce que la fiche en dit |
|---|---|---|
| agent, une page web (une seule adresse) | 34 % | rien : affiché comme un fait du fondateur (D057) |
| agent, « connaissance » du modèle, aucune adresse | 31 % | rien : affiché comme un fait du fondateur |
| guide (texte de novembre 2026, lecture automatique) | 22 % | rien |
| fondateur, ou agent sans trace | 12 % | rien |
| encore marqué « à confirmer » | 0,1 % | « à confirmer » |

Sur les seuls champs de décision (clearance, profondeur, tirant d'eau, interdictions, amarrage, prix, marée) : 42 % une page web, 22 % connaissance du modèle, 22 % guide, 14 % fondateur.

Trois défauts de structure : (1) un fait n'a jamais qu'une source, jamais deux ; (2) `accepter_tout` (D057) copie les propositions de l'agent dans les colonnes du fondateur, et la fiche perd la mention « à confirmer » et l'adresse ; (3) le guide est tenu pour vrai (« le web complète, ne contredit jamais les guides »), alors que c'est lui que les navigateurs contestent.

## 2. Test Antilles : 12 fiches très documentées, 290 faits, 4 vérificateurs indépendants

Le Marin, Bas-du-Fort, Deshaies, Pain de Sucre (Saintes), Rodney Bay, Bequia, Prickly Bay, English Harbour, Simpson Bay, Gustavia, Prince Rupert Bay, Clifton. Chaque vérificateur a extrait 20 à 27 faits par fiche (priorité aux faits de décision), cherché au moins deux sources indépendantes (sites officiels d'abord, par curl ; 93 recherches web en tout ; Navily, Noonsite, NoForeignLand interdits), puis noté le fait.

| Verdict sur le fait publié | n | % |
|---|---|---|
| confirmé | 154 | 53 |
| partiel (vrai mais incomplet, ou périmé) | 77 | 27 |
| contredit | 24 | 8 |
| introuvable (aucune source) | 29 | 10 |
| non vérifiable (opinion, déduction) | 6 | 2 |

Par catégorie, les faits contredits : profondeur et tirant d'eau 6/22 (27 %), nombre de places 2/11, clearance 5/29 (17 %), contacts et horaires 4/32, amarrage et bouées 3/23. Les services et l'abri sont rarement faux mais souvent incomplets. 137 faits sur 290 (47 %) n'ont qu'une seule source trouvable.

La grille de confiance (§3) prédit l'erreur : grade A, 2 faux sur 83 (2 %) ; B, 0 sur 54 ; C, 6 sur 99 (6 %) plus 43 partiels ; X, 16 sur 21. Donc : ce qu'on publie en A ou B tient, ce qu'on publie en C doit porter sa réserve, ce qui est X ne doit pas être publié comme un fait.

Ce qui s'est vu en passant : trois fiches se contredisent elles-mêmes (Prickly Bay : « douane sur place » dans le texte, `clearance = non` en attribut ; Pain de Sucre : picto ancre et « ancrage interdit » ; Clifton : clearance « à l'aéroport » et « place centrale ») ; au moins 6 valeurs affichées « fondateur » viennent de Navily ou Noonsite via l'agent (sources interdites) ; la lecture automatique du guide crée des services à partir de négations (« pas de pompe sur l'eau » → carburant sur place à Deshaies) ; des faits datés ont vieilli sans que la fiche le dise (bureau de clearance de Simpson Bay déménagé le 9/11/2026, vitesse 5 nœuds à Gustavia depuis le 1/12/2026, Clifton après Béryl : trois commerces cités n'existent plus).

Coût du test : 4 agents, ≈ 1,05 M jetons, 70 min, soit ≈ 90 000 jetons et 8 recherches par fiche.

## 3. Règles proposées

**Un fait** = (lieu, champ ou affirmation, valeur) et **autant de lignes de source qu'on en trouve**, chacune typée et datée. Les textes des sources ne sont jamais conservés (empreinte, adresse, date, type, concorde oui/non).

**Types de sources**, du plus sûr au moins sûr :
- O officiel : État, douane, autorité portuaire, préfecture, arrêté, SHOM, parc marin ; un communiqué d'autorité reproduit intégralement par la presse locale compte O.
- E exploitant : marina, chantier, opérateur de bouées, association professionnelle (SMMTA, ABYMA, MAYAG), registre d'incidents de première main (CSSN).
- P publication nautique : Doyle, Imray, magazines, OCC, Cruising Association, ARC.
- D données ouvertes : OpenStreetMap, Wikidata, Wikipédia (et les calculs qu'on en tire : distances).
- C communauté : forum public, blog ou vidéo datés, commentaire Facebook relevé.
- M membre Portolea : un avis ou une correction de membre (D072), avec sa date.
- Ne comptent jamais : la connaissance d'un modèle (ligne `connaissance` ou `gemini` sans adresse), le guide Portolea lui-même, Navily, Noonsite, NoForeignLand, Active Captain, Waterway Guide (règle CLAUDE.md §6).

**Indépendance** : deux pages d'un même domaine = une source ; une page qui recopie une autre = une source. **Fraîcheur** : pour un fait périssable (prix, horaires, téléphone, nombre de bouées, règle de clearance, bureau), une source de plus de 24 mois ne compte pas, sauf page officielle encore en ligne qui présente la règle comme en vigueur.

**Grade d'un fait** :
- A : deux sources indépendantes concordent, dont une O ou E.
- B : une seule source O ou E ; ou deux sources indépendantes et récentes P, D, C ou M concordantes.
- C : une seule source P, D, C ou M ; ou une O/E trop ancienne pour un fait périssable.
- X : contradiction non résolue entre sources comparables, ou fait contredit par une source O/E plus récente, ou **fiche incohérente avec elle-même** (attribut contre texte).
- 0 : aucune source (connaissance du modèle, guide seul, déduction de l'agent).
Un fait X, quand une source O/E plus récente tranche, prend la valeur de celle-ci et devient B ou A : c'est la règle de résolution des contradictions.

**Publication selon le grade** (c'est la décision produit à prendre) :
- Faits de décision (clearance, port d'entrée, profondeur, tirant d'eau, longueur max, interdictions, zones, amarrage, bouées, prix, horaires, contacts) : A et B publiés tels quels avec la date de la source la plus récente ; C publié avec « à confirmer » et la date ; X : les deux valeurs et leurs sources, ou « sources divergentes, se renseigner à la capitainerie » ; 0 : non publié (« se renseigner »).
- Autres faits (services, à terre, ambiance) : A, B publiés ; C « à confirmer » ; X et 0 non publiés.
- Jamais un nombre calculé par l'agent (221 places visiteurs = 253 − 32), jamais une négation sans source (« pas de pompage »).
- Le classement et le Portolea score ne comptent que les faits A et B (prolonge D137).
- Hors du site (posts, réponses), un fait se cite avec son grade et sa source : « d'après la douane SVG (déc. 2026) », jamais « vérifié ».

## 4. Mise en œuvre, par lots

1. **Correction des 12 fiches du test** (sans code) : les 24 faits contredits et 21 X, par la recette `fix-a-fiche-fact` ; sources officielles trouvées ajoutées à `sources-reference.csv` (≈ 40 adresses listées dans les notes), 5 adresses mortes retirées (dont `reservenaturellestbarth.com`, domaine squatté, et `moorsafegrenada.com`). C'est aussi la condition posée le 22/12 pour revenir dans les groupes anglophones.
2. **Table des sources et grade par code, sans LLM** : `data/review/faits-sources.csv` (lieu ; champ ; valeur ; type ; url ; date ; vu_le ; concorde) et `site/veracite.py` qui calcule le grade. Amorçage automatique : les adresses des lignes `attributs-ia` (type déduit du domaine via `sources-reference.csv`), les adresses entre parenthèses des guides (une par cellule), OSM = D, avis des membres = M. Les lignes `connaissance` retombent en 0 : sur les Antilles, environ 6 300 attributs redeviennent « à confirmer » ou disparaissent. Les lignes issues de sources interdites sont purgées. Page d'admin « Véracité » : par fiche, les faits par grade, les X à arbitrer. Mesure avant/après sur les 771 fiches.
3. **Affichage** sur la fiche selon §3 (libellés à traduire en EN/DE/ES/PL), cohérence interne vérifiée par code (amarrage/statut, texte/attribut, négations) et comptée X.
4. **Recoupement automatique** des faits de décision en C ou 0 : un agent cherche une deuxième source, sites de référence par curl d'abord, recherche web ensuite, et écrit des lignes de sources (pas de valeur nouvelle sans source). Modèle petit pour la recherche, fort pour trancher un X. Antilles d'abord : ≈ 3 400 faits de décision à une seule source d'agent ; au coût du test, ≈ 15 à 20 M jetons en commençant par la clearance et les profondeurs.
5. **Vie du système** : la surveillance D107 et le mail du lundi (D126) montrent les X et les faits périmés ; un avis de membre ajoute une ligne M ; un fait A dont la source officielle change repasse X jusqu'à arbitrage.

## 5. Ce que la grille note encore mal (à trancher avec le fondateur)
Une source O exacte mais ancienne sur un fait durable (balisage, règlement) doit compter, la règle des 24 mois ne vise que les faits périssables. Un désaccord entre deux pages officielles (horaires du Marin : exploitant 16 h 30, douane 17 h) mérite l'affichage des deux plutôt qu'un X muet. Un fait vrai dont l'objet a disparu (commerce fermé) a besoin d'un verdict « périmé ». « L'exploitant ne publie pas » n'est pas « introuvable » : prévoir la mention.

## 6. État au 29/12/2026
Lot 1 fait : 12 fiches corrigées (guides, colonnes du fondateur, lignes d'agents retirées ou re-sourcées, réécritures D036 et descriptions refaites, traductions relancées), 56 sources officielles ajoutées, 2 domaines morts écartés. Lot 2 fait : `data/review/faits-sources.csv` amorcé (11 121 lignes : 1 334 O, 3 588 E, 779 P, 936 D, 4 474 C, 10 M, dont 46 vérifiées à la main pour le lot 1) et `site/veracite.py` ; vue « Véracité » de l'admin. Écarts : les lignes d'agents venues de sources interdites ne sont pas effacées des CSV d'agents (elles gardent la trace de l'origine d'une valeur copiée chez le fondateur) mais ne donnent aucune source ; une adresse d'une cellule de guide vaut pour tous les champs de la cellule (A gonflés sur les fiches très sourcées, jusqu'au lot 4). Mesure du 29/12 après les lots 1 et 2 (`python3 site/veracite.py mesurer`), Antilles, 771 fiches, 20 991 faits affichés : A 267 (1 %), B 1 911 (9 %), C 4 241 (20 %), X 46, 0 14 526 (69 %) ; faits de décision : A 98, B 755, C 1 126, X 34, 0 4 169 ; 1 843 valeurs affichées viennent d'une source interdite (Noonsite surtout) et n'ont donc aucune source. Le 23/12, 65 % des attributs n'avaient aucune page derrière eux (connaissance 31 %, guide 22 %, fondateur 12 %) : l'ordre de grandeur se confirme.

Lot 3 fait le 29/12 : publication selon le grade par `veracite.publier` (A/B tels quels, C « à confirmer » hors du score, X de décision « Sources divergentes, se renseigner sur place », autres X et 0 retirés), incohérences internes comptées X par code. Écarts : pas de date par fait sur la fiche (date D076 de la fiche), un X ne montre pas les deux valeurs. Effet mesuré sur les Antilles (29/12) : 404 mouillages, le Portolea score passe de 336 à 10 fiches notées et les pictos « En bref » de 1 284 à 424, 2 023 faits restent affichés « à confirmer » (C), 44 faits de décision en X ; 367 ports, score de 104 à 9, pictos de 2 145 à 1 249, 2 215 « à confirmer », 29 X. L'abri du vent, le roulis et la tenue viennent presque toujours du seul guide, donc en 0 : le score tombe. Décision à prendre par le fondateur au vu des fiches : garder cette règle stricte, ou compter les faits C dans le score avec une confiance plafonnée.

**Règle transitoire choisie par le fondateur le 29/12** (« Règle transitoire », jusqu'au lot 4) : un fait sans aucune source vaut C et non 0 (le guide et les colonnes du fondateur sont une source propre mais unique), sauf s'il vient d'une source interdite ou d'une proposition d'agent non relue (0) ; les faits C comptent dans le Portolea score, dont la confiance plafonne alors à « moyenne » et qui dit « dont n à confirmer ». Mesure Antilles : 320/404 mouillages et 75/367 ports gardent un score (336 et 104 avant le lot), aucune confiance « élevée » ne subsiste, 10 709 faits de mouillage et 6 157 de port s'affichent « à confirmer », 73 faits de décision en X. Deux précisions posées le même jour : un fait de sécurité (statut restrictif et son détail, bouées, consigne cyclonique) n'est jamais retiré, il reste « à confirmer » (Anse Chastanet perdait « Bouées obligatoires » parce que l'agent citait Noonsite) ; une valeur que le guide donne aussi reste C même si un agent l'a aussi prise à une source interdite. Restent retirés les faits que seule une source interdite portait : Gran Roque perd sa clearance, 139 mouillages leur type d'amarrage, la piste Los Roques de l'itinéraire n'est plus « vérifiée » (test_los_roques) ; le lot 4 les resource.

**Lot 4 (30/12, « lot 4 » du fondateur, fait le même jour, non commité)** : `etl/recouper_faits.py`, deux étapes, tout par code sauf la lecture. Étape 1 `lire` : pour chaque lieu des Antilles qui a des faits de décision en C ou 0 (758 lieux, 5 295 faits au départ), les pages qu'on connaît déjà de lui (sites de référence du lieu, de l'île, de la douane du pays ; adresses de la table des sources et des propositions d'agents ; 5 + 2 + 2 au plus) sont relues par curl (robots.txt, 2 s entre deux requêtes, PDF lus par PDFKit), réduites aux phrases qui parlent des faits en jeu — près du nom du lieu quand la page décrit plusieurs lieux de la zone — et soumises à Haiku, qui dit fait par fait confirme / contredit / absent. Garde-fous par code : un nombre doit être dans les passages soumis, un nombre compris dans la plage affichée confirme, la page doit nommer le lieu (sauf la liste officielle des points de clearance, qui tranche la clearance et, si elle nomme le port, le port d'entrée le plus proche), une adresse interdite ne donne rien. Chaque verdict devient une ligne de `faits-sources.csv` avec `vu_le` (elle survit au ré-amorçage) et `concorde` relu, que `grade` suit désormais avant la comparaison par code (une relecture peut dire qu'un texte libre contredit la fiche). Étape 2 `chercher` : pour les faits prioritaires encore sans deuxième source (clearance, profondeurs, statut, bouées, amarrage…), Sonnet avec recherche web cherche des pages, chaque adresse est relue et passe les mêmes garde-fous. Essai sur 12 mouillages de Martinique : 28 pages lues, 0,07 $, 8 faits confirmés, 7 contredits (dont la clearance des Anses-d'Arlet : la liste de la douane nomme le bourg, la fiche disait non) ; recherche web 0,11 à 0,18 $ par lieu pour une ligne par lieu. Au passage, les annuaires de ports (marinelink, marinas.com) passent d'exploitant à communauté : 543 faits, surtout des ports bretons dont c'était la seule source, de B à C. Passage complet des Antilles le 30/12 : 759 lieux, 1 400 pages lues par Haiku pour 3,67 $, 944 confirmations et 244 contradictions ; la relecture d'un échantillon en montrait la moitié fausses (arrondis, pieds et mètres, « reservation » pour « oui », marina voisine décrite à la place du mouillage), d'où deux garde-fous de plus par code (une valeur à 10 % près ou dans une autre unité, une catégorie englobante ou « reservation » ne contredisent pas ; une profondeur impossible est rejetée), qui les ramènent à 200 sans nouvel appel (réponses en cache), puis l'étape 3 `arbitrer` : Sonnet relit chaque contradiction restante avec la page et la classe — 92 contradictions réelles (gardées, grade X, à arbitrer par le fondateur dans l'admin), 36 compatibles (devenues confirmations), 72 hors sujet (lignes retirées) ; 6,51 $. Faits de décision des Antilles en X : 210 avant l'arbitrage, 116 après. Étape 2 le même jour, 6 fils : 690 lieux, 70,75 $ (≈ 0,10 $ par lieu), 765 confirmations et 211 contradictions, 461 adresses rejetées parce que la page ne se relit pas ou ne porte pas le nombre ; puis second arbitrage (303 contradictions en tout : 163 gardées, 43 compatibles, 97 hors sujet). Bilan du lot sur les Antilles : 1 893 lignes vérifiées (1 730 confirmations, 163 contradictions), faits de décision en C ou 0 de 5 295 à 5 005, en X de 73 à 178 (118 lieux ; surtout tirant d'eau aux postes, port d'entrée le plus proche, longueur maximale, type d'amarrage), 88,82 $ en tout (pages 3,38, recherche 70,75, arbitrage 14,68). Les X restants sont au fondateur, dans la vue « Véracité » de l'admin. Admin en ligne : la nuit (surveillance-sources.yml) écrit `veracite/veracite.json` sur `donnees`, le Worker le sert sur `/api/veracite` (instantané du déploiement à défaut) ; un arbitrage fait sur la fiche n'y paraît que le lendemain. Journal des appels et de leur coût : `data/review/recoupement.csv`. Les textes des pages ne sont gardés qu'en cache local (`data/raw/veracite/`, hors Git).
