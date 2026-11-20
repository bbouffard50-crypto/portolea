# Décisions d'architecture

## D001 — Zone pilote Antilles (2026-11-20)
Le MVP cible les Antilles plutôt que la Méditerranée ou la Bretagne : le fondateur y a 20 ans de navigation et dispose déjà d'un corpus vérifié (649 points GPS, guides par zone). Provenance conservée en interne, attribution OSM/GeoNames sur une page Crédits globale, pas sur chaque fiche.

## D002 — Schéma lieux, zones et import idempotent (2026-11-20)
Chaque `place` est rattaché à une `zone` hiérarchique générique (pays › région › archipel › île › commune), valable aux Antilles comme en Méditerranée (France › PACA › Cannes) ; le pays ISO est porté par la zone. Le rattachement des points Antilles vient de `data/raw/caraibes/zones-points.csv`, relu par le fondateur. Clé d'import stable `ext_key` + `source_hash` : un réimport sans changement n'écrit rien. Géométrie `geometry(Point, 4326)` nullable avec `coord_status` ('ok'/'nc') pour créer un lieu avant de le géoréférencer. Pas de blocage par licence : mouillages et ports sont des faits ; `source` facultative, utilisée seulement pour la page Crédits (attribution OSM/GeoNames).

## D003 — Arborescence et URL multilingues (2026-11-20, proposé, à valider)
Un domaine, un sous-dossier par langue (`/fr/`, `/en/`…), chemin `/{lg}/{pays}/{zone}/{spot}/` à profondeur fixe, plus des hubs `/{lg}/{bassin}/` et `/{lg}/{pays}/{zone}/{type}/`. Pays, zones à exonyme et segments de type sont traduits ; le nom propre du spot ne l'est pas. Slugs ASCII (translittération pour les alphabets non latins), chemins stockés par langue avec 301 depuis les anciens. Une langue n'est publiée que traduite ; `hreflang` réciproque + `x-default` anglais, `canonical` vers soi, aucune redirection automatique par IP. Détails dans `docs/ARBORESCENCE.md`.
