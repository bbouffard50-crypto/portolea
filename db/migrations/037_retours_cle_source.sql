-- 037 — Retours relevés sur nos posts Facebook (D146) : une clé par commentaire, pour qu'un second relevé n'ajoute rien.
-- cle_source = « facebook:<identifiant du commentaire> », unique ; vide pour un retour saisi à la main (autant de lignes sans
-- clé qu'on veut). La page de l'admin n'écrit pas cette colonne : seul admin/retours.py (collecter) la pose, et la base écarte
-- le doublon (INSERT … ON CONFLICT (cle_source) DO NOTHING). Un retour relevé arrive avec la nature « à classer », que le
-- fondateur remplace en l'ouvrant. Tester avec db/essais/037_pglite.mjs. Tout ou rien.
BEGIN;

ALTER TABLE retours_recus ADD COLUMN cle_source text UNIQUE CHECK (cle_source ~ '^[a-z]+:[0-9A-Za-z_-]{1,80}$');

ALTER TABLE retours_recus DROP CONSTRAINT retours_recus_nature_check;
ALTER TABLE retours_recus ADD CONSTRAINT retours_recus_nature_check
  CHECK (nature IN ('information', 'critique', 'question', 'encouragement', 'autre', 'a_classer'));

COMMIT;

NOTIFY pgrst, 'reload schema';
