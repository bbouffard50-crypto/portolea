# Référencement : moteurs de recherche et assistants d'IA (D084)

## Ce que disent les sources (relevé du 27/11/2026)
- **Google** ([AI features and your website](https://developers.google.com/search/docs/appearance/ai-features)) : rien de spécial pour AI Overviews et AI Mode. Il faut une page indexée, qui peut s'afficher avec un extrait, un contenu en texte, des liens internes et des données structurées qui correspondent au texte visible. Ni llms.txt ni balisage particulier. Les clics des réponses IA sont comptés dans Search Console (type « Web »).
- **Google, FAQ** : depuis le 7/5/2026, plus aucun résultat enrichi FAQ. Le balisage `FAQPage` reste valide, sans effet d'affichage.
- **Google, « scaled content abuse »** (mars 2024) : les pages produites en série sans valeur propre sont sanctionnées, quel que soit leur auteur (humain ou IA). C'est notre risque principal (705 fiches × 5 langues). Ce qui nous en protège : des faits vérifiés et chiffrés, et la connaissance terrain.
- **ChatGPT** : sa recherche s'appuie surtout sur l'index de Bing. En 2025, Seer Interactive a trouvé que 87 % des citations correspondaient au haut des résultats Bing. D'où Bing Webmaster Tools et IndexNow.
- **Étude GEO** (Princeton, KDD 2024, [arXiv 2311.09735](https://arxiv.org/abs/2311.09735)) : citer ses sources, donner des chiffres et des citations rend une page plus visible dans les réponses génératives, jusqu'à environ +40 %. C'est un maximum obtenu dans une configuration donnée, pas une règle générale.
- **llms.txt** : sur 137 000 sites étudiés par Ahrefs (mai 2026), 97 % des fichiers n'ont jamais été lus. On le garde parce qu'il ne coûte rien, sans en attendre d'effet.
- **Multilingue** (Search Engine Land, janvier 2026) : une page traduite qui n'apporte rien de local est rarement reprise. `hreflang` reste utile pour la recherche classique. Une traduction automatique doit être relue.

## Stratégie
1. **Base technique** (vérifiée par l'audit) : HTML statique lisible sans JavaScript ; `hreflang` réciproque sur 5 langues plus `x-default` ; `canonical` vers la page elle-même ; un sitemap par langue ; JSON-LD Organization, WebSite, BreadcrumbList, Place (géo), FAQPage et Event ; un seul `h1` par page ; `alt` sur toutes les images ; robots.txt ouvert à tous les robots.
2. **Contenu digne d'être cité** : des faits précis et datés (prix, VHF, profondeurs, horaires, formalités), la réponse dans la première phrase, des questions fréquentes visibles, l'expérience du fondateur. C'est ce qu'un résumé générique ne peut pas offrir, et c'est ce que Google et les IA reprennent.
3. **Confiance** : une seule date de mise à jour par fiche (celle affichée, celle du JSON-LD et celle du sitemap), un éditeur identifié (Organization et fondateur), une page « Qui sommes-nous » et l'avertissement de navigation.
4. **Langues** : une page n'est publiée dans une langue que si elle y est traduite (D003). Les noms locaux sont gardés.
5. **Présence ailleurs** : les IA citent surtout les domaines déjà cités par d'autres. Il faut donc des mentions sur des sites tiers (associations de plaisanciers, offices de tourisme, presse nautique, forums de croisière), obtenues par des liens vrais et jamais achetés.
6. **Mesure** : Search Console et Bing Webmaster ; dans GA4, les visites venues de chatgpt.com, perplexity.ai, gemini.google.com et copilot.microsoft.com ; chaque mois, 20 questions types posées aux 4 assistants (« où mouiller à Carriacou ? »), en notant si Portolea est cité.

## Audit du 27/11/2026 (5 145 pages, script d'audit hors dépôt)
Corrigé :
- en espagnol, Saint-Martin et Sint Maarten donnaient la même adresse (`/es/san-martin/`) : la page de Saint-Martin était écrasée. Quand deux pays portent le même nom dans une langue, ils gardent maintenant leur segment français (`i18n.chemins_zones`) ;
- la date du JSON-LD (`dateModified`) et celle du sitemap (`lastmod`) reprennent la date « Fiche mise à jour le » (`maj_fiches`, `build.plan_du_site`) ;
- les « À voir » ne renvoient plus vers une fiche qui n'existe pas (les repères n'en ont pas) : 10 liens cassés ;
- deux zones homonymes d'un même pays ont maintenant des titres distincts : « Great Guana Cay (Abacos, Bahamas) », « Eleuthera (île, Bahamas) ».

Lot 2 (27/11, à valider) :
- **descriptions des fiches** tirées de leurs faits vérifiés (`page_lieu.description_faits`) : « Lower Bay (Bequia), mouillage. Fond de sable ; amarrage : ancre ; abrité des secteurs NE, E, SE. » 584 fiches sur 705 ; celles qui ont moins de deux faits gardent la phrase type, et les fiches rédigées gardent leur texte ;
- **descriptions des zones** sans préposition et avec leurs chiffres : « Bahamas : 19 mouillages et 64 ports, avec abri… » ;
- **image de partage** : une zone prend la photo de sa galerie, et une page sans photo celle de l'accueil (jamais la photo d'une autre baie) ;
- **titres de section** avec le nom du lieu (« Services · Tyrrel Bay ») : le nom est marqué `<bdi>`, et `i18n` le garde tel quel, si bien qu'une seule traduction par titre sert pour toutes les fiches ;
- **145 zones sans escale ni texte** (Redonda, Maria Islands…) : `noindex, follow` et hors sitemap jusqu'à leur première escale, parce qu'une page faite seulement du gabarit, multipliée par 5 langues, est ce que Google sanctionne.

Lot 3 (27/11) :
- **titres trop longs** : au-delà de 60 caractères, « | Portolea » saute (`i18n.titre_court`, après la traduction, pour que les clés restent valables) ;
- **llms.txt** : les lignes de destination restées en français sont retraduites ;
- **IndexNow** : `etl/indexnow.py` et une étape de `construire.yml`, en prod seulement.

Décisions du fondateur :
- **robots d'entraînement** (GPTBot, Google-Extended, CCBot) : autorisés aujourd'hui. Les bloquer n'enlève rien à la présence dans les réponses, qui passent par OAI-SearchBot, Googlebot et PerplexityBot, mais rend la marque moins connue des modèles ;
- **The Baths** (BVI, 1k–10k) : fiche créée (3/12, champ de bouées de jour). Faits tirés du National Parks Trust (archives web de janvier et février 2026 : bouées de jour, 90 min, mouillage interdit, permis à la douane, entrée du parc 3 US$/2 US$) et de 3 vidéos YouTube repérées par le fondateur, 5 langues.

## Mots-clés (Planificateur Google Ads, 27/11/2026, recherches mensuelles en fourchettes)
- **Les noms de lieux font le volume, dans toutes les langues** : « tobago cays », « bequia », « le marin martinique », « marigot bay », « the baths bvi » (1k–10k). Les requêtes du type « mouillage martinique » ou « bvi anchorages » restent à 10–100. Les titres commencent donc par le nom du lieu, suivi de l'île ou du pays que l'on tape : une région de Martinique (« Côte sud ») prend le nom « Martinique » (`fiche_auto.ou_chercher`).
- **FR** (France, Martinique, Guadeloupe) : mouillage 1k–10k ; clearance martinique 100–1k, alors que « formalités douane bateau » ne fait aucune recherche, d'où le titre « Accès, clearance et formalités » ; marina martinique 100–1k contre 10–100 pour port de plaisance ; corps mort bateau 100–1k ; « ancrage » et « ancre » relèvent du matériel.
- **EN** (US, UK, CA) : mooring ball = mooring buoy (1k–10k) ; port of entry 1k–10k ; personne ne tape « clearing in » ni « check in by boat ». Le glossaire ne change pas.
- **DE** (DE, AT, CH) : Ankerplatz 10k–100k, Yachthafen 1k–10k, einklarieren 100–1k. Glossaire confirmé ; « port de plaisance » s'y traduit maintenant par « Yachthafen ».
- **ES** (ES, MX, PR) : boya de fondeo 100–1k contre 10–100 pour boya de amarre, d'où le changement de glossaire et des traductions ; puerto deportivo 1k–10k ; fondeadero 100–1k (« fondeo » veut aussi dire « financement » au Mexique) ; « despacho de aduanas » ne fait aucune recherche, « puerto de entrada » 100–1k.
- **PL** : kotwicowisko et boja cumownicza 100–1k (confirmés) ; port jachtowy et przystań jachtowa 1k–10k ; rejs po karaibach 1k–10k ; « port wejścia » ne fait aucune recherche (gardé faute de mieux).
- **Contenu manquant** : The Baths (BVI, 1k–10k) n'avait pas de fiche (créée le 3/12). Google Trends s'est révélé inutilisable à ce niveau (trop peu de données, pages qui ne s'affichent pas dans un onglet caché).
- **À refaire après le lancement** avec les vraies requêtes de Search Console. Six plans « Brouillon » sont restés dans le compte Google Ads, sans aucun coût.

## Au lancement
`PORTOLEA_URL=https://portolea.com` ; Search Console et Bing Webmaster (sitemaps soumis) ; IndexNow : une clé, et la tâche de nuit envoie les adresses des fiches dont la date a changé.
