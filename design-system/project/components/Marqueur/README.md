Repère d’un lieu sur la carte : la forme et le fond disent la famille, l’icône dit le type précis, le contour dit la fiabilité de la position.

| Famille | Forme | Fond | Icône | Classe |
|---|---|---|---|---|
| Mouillages | rond | `large` | `surface` | `n-marqueur` |
| Ports | carré arrondi | `encre` | `surface` | `n-marqueur--port` |
| Mer et plongée | losange | `lagon` | `surface` | `n-marqueur--plongee` |
| Services à terre | disque plus petit | `surface` | `encre` | `n-marqueur--service` |
| Découverte | disque plus petit | `sable` | `encre` | `n-marqueur--decouverte` |
| Règles et dangers | disque cerclé | `surface`, contour `reglement` | `reglement` | `n-marqueur--regle` |
| Repère (île, pointe) | petit point | `encre-douce` | aucune | `n-marqueur--repere` |

- Les trois familles **sur l’eau** sont pleines et sombres : ce sont elles qu’on cherche d’abord. Les familles **à terre** sont claires et plus petites, pour ne pas leur faire concurrence.
- La famille se reconnaît à la forme et à la clarté du fond, jamais à la teinte seule.
- La liste complète des types et de leurs icônes est dans `Icones` ; sa source est `icones.json`.
- `n-marqueur--approx` ajoute un contour en tirets `alerte` : la position est provisoire (statut `approx` en base). Un lieu sans coordonnées n’a pas de marqueur.
- `n-marqueur--actif` agrandit et cercle le lieu sélectionné, dont la fiche s’ouvre dans la feuille basse.
- Au dézoom, regrouper les marqueurs voisins en un rond `surface` portant leur nombre en `encre`. Les services et la découverte n’apparaissent qu’à partir du zoom d’une baie.
- `n-marqueur--petit` sert de pictogramme de type dans les listes.
- Un marqueur est un repère, pas un point d’approche : le rappeler sur chaque fiche (voir Alerte).
