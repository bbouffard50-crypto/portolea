-- 011 — Avis et photos publiés lisibles sans compte (D042). Après 004. Tout ou rien.
-- Les règles de lecture d'avis et de photos appellent est_moderateur(), donc mon_role(), qui lit profils : anon n'a aucun
-- droit sur profils, et toute ligne non publiée faisait échouer la requête entière (« permission denied for table profils »).
-- mon_role() s'exécute désormais avec les droits de son propriétaire ; elle ne rend que le rôle de la personne connectée.
BEGIN;

CREATE OR REPLACE FUNCTION mon_role() RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT role FROM profils WHERE id = auth.uid();
$$;

COMMIT;
