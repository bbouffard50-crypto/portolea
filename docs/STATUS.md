# État du projet

- 2026-11-20 : dépôt initialisé. Données brutes Antilles importées dans `data/raw/caraibes/` (649 points GPS + 11 guides). Zone pilote MVP = Antilles.
- 2026-11-20 : schéma `db/migrations/001_init_places.sql` (zone hiérarchique + place) + `etl/import_points_gps.py` (upsert sur `ext_key`, hash source) + 9 tests (1 d'intégration ignoré sans base). Dry-run : 649 lieux, 29 pays, 229 îles, 22 points rattachés à un archipel ou une région seulement. 11 points de provenance corrigés en « Fondateur ». SQL non encore exécuté sur un vrai PostGIS.
- 2026-11-20 : `etl/georef_osm.py` rapproche les 155 escales des guides Guadeloupe/Grenadines des objets OSM (cache `data/raw/osm/`, ODbL) → `data/raw/caraibes/georef-guadeloupe-grenadines.csv` : 79 auto, 57 à vérifier (bourg seul ou homonymes), 19 sans correspondance. 10 tests. Arborescence multilingue proposée (D003, `docs/ARBORESCENCE.md`).
- 2026-11-20 : l'import intègre les 155 escales Guadeloupe/Grenadines (statut `approx` pour les positions OSM à vérifier). Dry-run : 804 lieux, 30 pays, 242 îles, 57 approximatifs, 23 sans coordonnées. 22 tests. Pas de PostgreSQL sur la machine (ni Homebrew) : migration toujours non exécutée.
- Prochaine étape : base PostGIS (Postgres.app ou Supabase) pour appliquer la migration et lancer le test d'intégration ; relire les deux CSV ; valider D003.
