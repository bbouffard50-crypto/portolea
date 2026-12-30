# Classement des mouillages (D045)

Le Portolea score (`docs/ALGORITHME-SCORE.md`) donne une note sur 10 à chaque mouillage. Le classement en tire un rang
et un badge « Top mouillage », calculés par `site/classement.py` à chaque construction du site, sans LLM.

## Règles
- **Classés** : les mouillages publiés dont la note existe, non interdits, à confiance moyenne ou élevée (au moins la moitié des poids
  connus). Une note « estimée » (D036, dès 25 %) s'affiche mais n'entre pas dans le classement et ne porte jamais de badge. Le palmarès « Les meilleurs spots » d'une zone (D091) liste d'abord les classées (leurs rangs), puis les notes estimées du mieux noté au moins bon, marquées « estimée » et sans numéro.
- **Usage avéré (D137)** : une halte de jour déclarée (champ `nuit` ou texte du guide) ou un amarrage seulement supposé (« bouee? ») n'entre ni au
  classement ni au palmarès ; la note reste sur la fiche. On ne classe que des mouillages où l'on passe réellement la nuit.
- **Zone de référence** : l'ancêtre le plus proche de niveau île, archipel ou pays qui compte au moins 10 mouillages classés
  (Martinique, Guadeloupe, Saint-Vincent-et-les-Grenadines…) ; sinon le bassin Antilles. Jamais une sous-zone (Côte sud, Bequia) :
  un « top 10 » sur 6 mouillages n'aurait pas de sens.
- **Rang** : par note, puis part des poids connus (confiance), puis nom. Même note et même part : rang partagé, « ex æquo ».
- **Badge « Top mouillage »** : rangs 1 à 3 ; rangs 1 à 10 quand la zone de référence compte au moins 30 classés.
- **Champs de bouées** (30/12/2026, fondateur : « classés ensemble, dit clairement ») : ils gardent leur rang parmi les mouillages, sous leur nom :
  « N° 2 sur 33 mouillages et champs de bouées classés · … », badge « Top champ de bouées », chapô « 177 mouillages et 13 champs de bouées classés ».
  Aucun rang ne change ; traductions dérivées sans modèle (`etl/traduire_comptes.py --classement --ecrire`).
- **Neutralité** : rien d'affilié n'entre dans le rang ; le badge n'est pas une recommandation de navigation (avertissement du site).
- Pas de données structurées `aggregateRating` tant qu'il n'existe pas d'avis de membres : une note calculée n'est pas un avis.
- Les ports et marinas ont leur propre classement depuis D052 (26/11) : `classement.calculer(d, scores, "port")`, mêmes règles, badge « Top port »,
  rang « sur n ports classés » qui mène au hub des ports du bassin ; ils n'entrent jamais dans les listes de mouillages (palmarès des zones, accueil).
  On parle toujours de « mouillages » ou de « ports », jamais d'« escales ».

## Affichage
1. **Fiche** (fait) : badge sous le titre pour les tops (lien vers le classement de la zone) ; dans le bloc score, la ligne de rang pour
   tout mouillage classé (« N° 7 sur 33 mouillages classés · Martinique ») ; la note des voisins dans la liste et les bulles de la carte ;
   `tp` (rang des tops) dans l'index de recherche.
2. **Hub « Les mouillages de X »** (fait) : la page de classement, du mieux noté au moins bien, note, libellé, confiance, points forts (groupes
   à 8 et plus), badge des tops ; puis « Les autres mouillages » (pas assez renseignés) par sous-zone. Le hub du bassin classe les 74, puis liste tout pays par pays.
3. **Pages de zone** (fait) : note dans chaque pilule, « Les mieux notés » (5 dès 5 classés, lien vers le hub), note dans les bulles de la carte.
4. **Accueil** (fait) : « Les mouillages les mieux notés des Antilles » (top 10 du bassin), « Mieux noté » dans les îles phares.
5. **Recherche** (fait) : badge dans la ligne de résultat ; filtre « Top mouillages » de la page de résultats (les tops, du mieux noté au
   moins bien sans saisie, sinon la recherche parmi eux).
6. Plus tard : classements par usage (nuit, snorkeling, famille), itinéraire qui privilégie les tops, tops par île dans `llms.txt`.
