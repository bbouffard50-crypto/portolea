-- D082 : la vue publique des membres ne montre plus que les auteurs d'un avis publié (27/11/2026, accord du fondateur).
-- Avant, n'importe qui pouvait lister tous les membres. Les deux lecteurs (signature des avis dans avis.js, rôles des
-- auteurs dans etl/avis_membres.py) ne demandent que des auteurs d'avis publiés : rien ne change pour eux. Les photos
-- sont publiées sans nom d'auteur (D061). Mêmes colonnes, CREATE OR REPLACE garde le propriétaire et les droits.
CREATE OR REPLACE VIEW membres_publics AS
  SELECT p.id, p.pseudo, p.role, p.avatar_url FROM profils p
  WHERE EXISTS (SELECT 1 FROM avis a WHERE a.membre_id = p.id AND a.statut = 'publie');

-- Signalements traités ou rejetés effacés un an après leur traitement (politique de confidentialité, « Combien de temps »).
CREATE FUNCTION purger_signalements() RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
  DELETE FROM signalements WHERE statut IN ('traite', 'rejete') AND coalesce(modere_le, cree_le) < now() - interval '1 year';
$$;
REVOKE ALL ON FUNCTION purger_signalements() FROM public, anon, authenticated;
SELECT cron.schedule('portolea-purge-signalements', '30 3 * * *', 'SELECT purger_signalements()');
