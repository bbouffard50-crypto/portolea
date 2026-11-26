Portolea est un guide nautique collaboratif : mouillages, ports et spots de plongée, consultés d’abord sur un téléphone, souvent en mer, parfois sans réseau. L’interface est claire et calme. Elle emprunte son vocabulaire visuel à la carte marine, pas au décor de bord de mer.

## Principes

1. **La donnée d’abord.** Un marin ouvre une fiche pour décider d’une escale. Profondeur, fond, abri et règles passent avant les images et avant tout habillage.
2. **Lisible au soleil comme de nuit.** Contrastes forts, texte de 16px minimum, deux thèmes complets : Jour et Nuit.
3. **Fait pour le pouce.** Tout ce qui se touche mesure au moins `cible-tactile` (48px). Les actions principales sont en bas de l’écran.
4. **Hors ligne est normal.** L’absence de réseau est un état calme, jamais une erreur. On affiche la date des données et on garde ce que l’utilisateur saisit.
5. **Nautique par le sens.** Pas d’ancres décoratives, de cordages, de rayures marinières ni de dégradés d’océan. Le thème vient des conventions de la carte marine : teinte des petits fonds, teinte de la terre, magenta réglementaire, noms d’eau en italique.
6. **Rien de trop.** Un seul filet plutôt qu’une ombre, une seule action principale par écran, une seule couleur vive à la fois.

## Voix et contenu

- Écrire comme un marin compétent parle à un autre : direct, précis, sans jargon inutile. Vouvoiement en français.
- Dire ce qui est : « Fond de sable, bonne tenue par 6 m. » Pas de superlatifs, pas de promesse (« mouillage idyllique »).
- Les boutons sont des verbes qui disent ce qui se passe : « Publier l’avis », « Télécharger la zone ».
- Une erreur dit ce qui ne va pas et comment corriger, sans s’excuser : « La latitude va de −90 à 90. »
- Une donnée inconnue s’écrit « Non confirmé ». Jamais une case vide ni un tiret.
- Majuscule à la première lettre seulement, pour les titres comme pour les boutons. Pas d’emoji.
- Unités marines : profondeur en mètres, distance en milles nautiques (M), vent en nœuds, coordonnées en degrés et minutes décimales (12°27,42′ N). Espace insécable avant l’unité.
- Le nom d’un lieu garde sa langue d’origine (« Tyrrel Bay ») ; tout le reste est traduit.
- Chaque fiche rappelle une fois que les coordonnées sont un repère, pas un point d’approche.

## Couleur

Peu de couleur, beaucoup de neutres froids. Les neutres tirent légèrement vers le bleu de `large`.

- Fond de page en `fond`, blocs en `surface`, séparés par un filet `trait`. Texte en `encre`, texte secondaire en `encre-douce`.
- `large` est la seule couleur de marque : action principale, liens, élément actif. Texte posé dessus en `sur-large`.
- `haut-fond` marque ce qui est sélectionné ou informatif. `sable` est réservé à la terre sur les cartes et au bandeau hors ligne.
- `reglement` (magenta) signale uniquement une règle ou une restriction, comme sur une carte marine. Ne jamais l’employer pour décorer ou promouvoir.
- États : `succes`, `alerte`, `danger`, chacun avec son fond (`succes-fond`…). Le texte reste en `encre` ; l’icône porte la couleur. Un état a toujours une icône ou un mot, jamais la couleur seule.
- `succes` tire vers le bleu-vert et `danger` vers le rouge-orangé : ils restent distincts pour les personnes daltoniennes.
- Contraste : 4,5:1 pour tout texte, 3:1 pour les contours de contrôle, icônes et marqueurs, dans les deux thèmes. `design-system/build_tokens.py` le vérifie.
- En thème Nuit, `large` devient clair et le texte posé dessus devient sombre : toujours passer par `sur-large`, jamais par du blanc en dur.

## Typographie

- **Commissioner** (`font-display`) pour les titres, **Source Sans 3** (`font-texte`) pour tout le reste. Les deux couvrent le latin étendu, le cyrillique et le grec ; les autres écritures retombent sur la police du système.
- Titres `t-display`, `t-h1`, `t-h2`, `t-h3` ; texte `t-lead`, `t-corps`, `t-petit` ; `t-etiquette` en capitales pour nommer une donnée ; `t-donnee` en chiffres tabulaires pour toute valeur mesurée.
- `t-hydro` : sur la carte, le nom d’une étendue d’eau est en italique et en `large`, le nom d’une terre en romain et en `encre`.
- `t-corps` (16px) est le plancher du texte courant et la taille des champs de saisie. `t-petit` (14px) pour le secondaire. `t-etiquette` (12px) ne porte jamais une phrase.
- Paragraphes limités à `mesure` (65 caractères). Titres équilibrés sur deux lignes, jamais en capitales.
- Mêmes tailles sur mobile et sur grand écran, sauf `t-display` et `t-h1` qui peuvent monter d’un cran au-delà de 900px.
- Les polices sont hébergées avec le site et mises en cache pour le hors-ligne. Aucun appel à un serveur de polices tiers en production.

## Espacement, formes, relief

- Échelle `espace-1` à `espace-8`, sur une base de 4px. Marge latérale `espace-4` sur mobile, `espace-6` sur tablette ; contenu limité à `largeur-page`.
- Mise en page mobile d’abord, en une colonne. Deux colonnes à partir de 600px pour les listes, carte et liste côte à côte à partir de 900px.
- Rayons : `rayon-m` pour les contrôles, `rayon-l` pour les cartes et les feuilles, `rayon-pilule` pour filtres et badges. Ne pas tout arrondir pareil : le rayon dit la nature de l’objet.
- Un bloc posé sur la page a un filet `trait` et pas d’ombre. `ombre-1` est réservée à ce qui flotte sur la carte, `ombre-2` à la feuille basse.
- Pas de dégradés. Pas d’images de fond derrière du texte.
- Mouvement discret : 120 à 200 ms, pour confirmer un geste. Rien ne bouge seul. Respecter `prefers-reduced-motion`.

## Carte

- La carte est l’écran d’accueil de l’application. Recherche, filtres et bouton de localisation flottent dessus ; le lieu sélectionné se résume dans une feuille basse.
- Marqueurs : la forme dit la famille, l’icône dit le type, le contour en tirets dit qu’une position est approximative. Ce qui est sur l’eau est plein et sombre ; ce qui est à terre est clair et plus petit. Voir `Marqueur` et `Icones`.
- Le fond de carte reste pâle pour que les marqueurs ressortent : eau proche de `haut-fond`, terre proche de `sable`.
- Thème Nuit : fond de carte sombre assorti, mêmes marqueurs.

## États et retours

- Chaque contrôle a quatre états visibles : repos, survol ou pression, focus clavier (anneau `focus` de 2px décalé de 2px), désactivé.
- Chargement : silhouettes en `surface-creux` à la place du contenu, pas de roue qui tourne au milieu de l’écran.
- Liste vide : une phrase qui dit ce qui apparaîtra ici et comment l’obtenir.
- Confirmation d’un geste : message bref en bas de l’écran, au-dessus de la barre de navigation.
- Hors ligne : voir `HorsLigne`.

## Iconographie

- Icônes **Lucide** (licence ISC, open source), en trait de 1,75px, 20px dans le texte et 22px dans la navigation. Couleur héritée du texte.
- Une icône accompagne un mot ; elle ne le remplace que pour les gestes universels (retour, fermer, rechercher, partager), avec un `aria-label`.
- Lieux : six familles de marqueurs et 54 types, chacun avec son pictogramme. Le catalogue est dans `Icones`, sa source dans `icones.json`. Ne pas choisir une icône de lieu hors de ce catalogue.
- États : `circle-check`, `triangle-alert`, `circle-alert`, `shield` (règle), `wifi-off` (hors ligne).
- Les fichiers SVG sont dans `design-system/icons/` et sont posés tels quels dans la page : aucun script ni serveur d’icônes, donc rien à charger hors ligne. Pas d’emoji, pas d’illustrations figuratives.
- Interface : 103 icônes rangées par usage (navigation, compte et connexion, actions, contribution, carte, itinéraires, hors ligne, états, administration), dans `Icones`.
- Portolea n’a pas encore de logo : le nom s’écrit en Commissioner 650, en `encre`. Ne pas dessiner de symbole en attendant.

## Mise en œuvre

- Charger `tokens.css` (généré depuis `tokens.json`), puis `components/bundle.css`. Envelopper l’interface dans un élément `.n-scope`.
- Le thème suit le réglage du téléphone ; un choix explicite pose `data-theme="light"` ou `data-theme="dark"` sur `<html>`.
- Les composants sont de simples classes CSS préfixées `n-`, sans dépendance JavaScript : ils fonctionnent tels quels dans des pages statiques.
- Aucune couleur, taille ou rayon en dur dans le code du site : toujours un token.
