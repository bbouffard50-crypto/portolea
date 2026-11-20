Catalogue de toutes les icônes : 54 types de lieux en six familles de marqueurs, 14 icônes de données et 103 icônes d’interface.

- **Lieux : une famille, une forme ; un type, un pictogramme.** Mouillages, Ports, Mer et plongée, Services à terre, Découverte, Règles et dangers. Voir `Marqueur` pour les formes.
- Dans une famille, deux types n’ont jamais le même pictogramme. Un même pictogramme peut servir dans deux familles (le navire pour « Port » et pour « Navette »), car la forme les distingue.
- **Interface : une action, une icône, partout la même.** Se connecter, partager, signaler ou télécharger gardent leur icône sur le site, dans l’application et dans l’admin.
- Une icône est toujours accompagnée de son nom dans les listes, les filtres, les menus et la légende. Seule exception : les gestes universels (retour, fermer, rechercher), avec un `aria-label`. Sur la carte, le nom du lieu apparaît au toucher.
- Icônes Lucide (licence ISC), trait de 1,75px, 2px dans les marqueurs. Jamais remplies ni recolorées à la main : la couleur vient du texte ou du marqueur.
- Les fichiers SVG sont dans `design-system/icons/` et sont posés tels quels dans la page. Aucun script externe : tout fonctionne hors ligne.
- Pour ajouter une icône : l’ajouter dans `icones.json` avec un nom Lucide, puis lancer `design-system/build_icones.py`. Le script télécharge le fichier, vérifie les doublons et régénère cette planche. Ne pas créer une septième famille de lieux sans revoir les formes.
- Choisir le pictogramme le plus littéral. Quand aucun ne convient (bouée de mouillage, masque de plongée), prendre un signe simple plutôt qu’une image trompeuse : la bouée de sauvetage ne désigne pas un champ de bouées.
- Version du site : les familles Mouillages, Ports, Mer et plongée et Règles ouvrent la première version ; Services et Découverte suivent.
