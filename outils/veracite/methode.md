# Méthode de recoupement — test Antilles (brouillon à calibrer)

## But
Mesurer, fait par fait, ce que vaut l'information publiée sur une fiche Portolea quand on la confronte à plusieurs sources
indépendantes, et noter chaque fait selon la grille ci-dessous. Le résultat sert à écrire les règles définitives.

## Ce qu'est un « fait »
Une affirmation précise et vérifiable, réécrite pour être comprise seule (nomme le lieu) : un nombre (places, bouées, VHF,
téléphone, horaires, profondeur, tirant d'eau, longueur max, prix, distance), une règle (clearance obligatoire/conseillée, port
d'entrée ou non, interdiction de mouiller, zone protégée, zone de baignade), un service (carburant, eau, douane sur place…), une
caractéristique d'abri (secteurs abrités, houle, roulis), une nature de fond. Ambiance, paysage, « joli » : pas un fait, ignorer.

## Types de sources, du plus sûr au moins sûr
- O  officiel : État, douane, port autonome, préfecture, arrêté, SHOM/GAN, parc marin, Notice to Mariners, site .gouv/.gov.
- E  exploitant : site ou document de la marina, du chantier, de l'association de bouées, de l'opérateur (ex. Gren-Moor, PAYS, TCMP).
- P  publication nautique : guide de croisière publié (pages libres de Doyle Guides, Imray, « Cruising Guide » en accès libre),
     magazine nautique, association de croisiéristes (OCC, SSCA, Caribbean Safety and Security Net), ARC/World Cruising.
- D  données ouvertes : OpenStreetMap/OpenSeaMap, Wikidata, Wikipédia, GeoNames.
- C  communauté : forum public (Cruisers Forum, Sailing Anarchy, Hisse et Oh), blog de navigateur daté, vidéo datée.
- G  guide Portolea lui-même (data/raw/caraibes/guides) : ce n'est PAS une source, c'est la chose à vérifier.
- L  « connaissance » d'un modèle (ligne attributs-ia source=connaissance ou gemini sans url) : ne compte jamais comme source.
Interdits : Navily, NoForeignLand, Noonsite (payant), Waterway Guide, Active Captain, tout agrégateur d'avis concurrent (règle
projet). Facebook n'est pas accessible ici.

## Indépendance
Deux pages du même domaine = une source. Une page qui recopie visiblement une autre (même phrase, même chiffre
avec même formulation) = une seule source. Un article non daté ou daté d'avant 2022 est noté mais ne compte pas pour un prix,
un horaire, un téléphone, un nombre de bouées ni une règle de clearance (faits périssables).

## Grille de confiance d'un fait (à tester)
- A  deux sources indépendantes ou plus concordent, dont au moins une O ou E.
- B  une seule source, mais O ou E, datée ≤ 24 mois pour un fait périssable.
- C  une seule source P, D ou C ; ou deux sources C seulement ; ou source O/E trop ancienne.
- X  contradiction non résolue entre sources de niveau comparable, ou le fait publié est contredit par une source O/E plus récente.
- 0  aucune source trouvée (introuvable).

## Verdict sur le fait publié
confirme (la valeur publiée est celle des sources), contredit (valeur différente ; donner la valeur juste), partiel (vrai mais
incomplet, ou vrai à une date ancienne), introuvable, non_verifiable (fait d'opinion ou trop vague).

## Procédure par lieu
1. Lis le dossier. Extrais au plus 25 faits publiés, dans cet ordre de priorité : clearance/port d'entrée, profondeur/tirant d'eau/
   longueur max, interdictions/statut/zones, amarrage/bouées (nombre, opérateur, prix), prix d'escale, VHF/téléphone/horaires,
   nombre de places, services (carburant, eau, douane sur place), abri (secteurs, houle, roulis), fond. Note l'origine affichée.
   Attention : l'origine « fondateur » couvre aussi les propositions de l'agent acceptées automatiquement (D057) ; quand une ligne
   « Propositions de l'agent » porte la même valeur, l'origine réelle est l'agent (web + url, connaissance, gemini) : note-le.
2. Pour chaque fait, cherche d'abord dans les sites de référence du dossier (curl -sL --max-time 20 -A "PortoleaBot/0.1 (guide nautique ; vérification de faits)" URL | sed 's/<[^>]*>/ /g' | tr -s ' \n' | grep -i -C1 MOTCLE), puis WebSearch
   (budget : 40 recherches au plus pour tes trois lieux ; privilégie les requêtes qui vérifient plusieurs faits d'un coup :
   « <marina> VHF places tirant d'eau », « <pays> yacht clearance SailClear 2026 »). Python urllib échoue en TLS ici : curl seulement.
   Lis les pages avec curl ou WebFetch, jamais en gardant leur texte au-delà d'une citation courte (≤ 15 mots) dans ta justification.
3. Pour chaque fait, écris UNE ligne CSV (séparateur « ; », pas de « ; » dans les champs, guillemets si besoin) :
   lieu_slug;categorie;fait_publie;origine_affichee;origine_reelle;verdict;grade;nb_sources_indep;sources;valeur_trouvee;date_source_recente;justification
   - categorie ∈ clearance, profondeur, statut, amarrage, prix, contact, places, services, abri, fond, autre
   - sources : liste « TYPE:url » séparés par « | » (TYPE ∈ O E P D C)
   - date_source_recente : AAAA-MM ou AAAA ou « nd »
   - justification : ≤ 200 caractères, en français, factuelle.
4. Termine par un bloc « ## Notes » : ce qui t'a surpris, les faits que la grille note mal (cas limites), les sources O/E que le dossier
   ignorait et qu'il faudrait ajouter à sources-reference.csv, et pour chaque lieu une phrase : « un navigateur local dirait… ».

## Honnêteté
Ne devine pas. « introuvable » vaut mieux qu'un « confirme » sans source. Si une recherche échoue (site bloqué, 403), note-le.
Ne modifie aucun fichier du projet : tout va dans le dossier de sortie indiqué.
