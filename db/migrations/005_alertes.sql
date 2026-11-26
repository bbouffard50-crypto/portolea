-- 005 — Alertes de modération (D042, docs/AVIS.md §6) : la base prévient le site à chaque contribution et chaque matin.
-- Après 004_avis.sql. Avant d'exécuter : remplacer les deux valeurs de la table reglages (adresse du site, secret partagé
-- avec la fonction /api/moderation-alerte, variable ALERTE_SECRET côté Cloudflare). Tout ou rien.
-- Extensions : pg_net (requêtes HTTP depuis la base) et pg_cron (planificateur), incluses dans l'offre gratuite Supabase.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pg_net;
CREATE EXTENSION IF NOT EXISTS pg_cron;

-- Réglages lus par les déclencheurs ; jamais lisibles depuis le site (aucun droit pour anon ni authenticated).
CREATE TABLE reglages (
  cle    text PRIMARY KEY,
  valeur text NOT NULL
);
REVOKE ALL ON reglages FROM anon, authenticated;
INSERT INTO reglages (cle, valeur) VALUES
  ('alerte_url', 'https://nootic.pages.dev/api/moderation-alerte'),   -- à adapter au nom de domaine
  ('alerte_secret', 'REMPLACER-PAR-UN-SECRET-LONG');                  -- le même que ALERTE_SECRET sur Cloudflare

CREATE FUNCTION reglage(p_cle text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT valeur FROM reglages WHERE cle = p_cle;
$$;
REVOKE ALL ON FUNCTION reglage(text) FROM public;

-- Appel de la fonction du site, sans attendre la réponse (pg_net est asynchrone) ; jamais le texte de l'avis.
CREATE FUNCTION prevenir_moderation(p_corps jsonb) RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = public, net AS $$
  SELECT net.http_post(
    url := reglage('alerte_url'),
    body := p_corps,
    headers := jsonb_build_object('Content-Type', 'application/json', 'X-Nootic-Secret', reglage('alerte_secret')),
    timeout_milliseconds := 5000);
$$;
REVOKE ALL ON FUNCTION prevenir_moderation(jsonb) FROM public;

CREATE FUNCTION alerter_moderation() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF (TG_TABLE_NAME IN ('avis', 'photos', 'suggestions') AND NEW.statut = 'en_relecture')
     OR (TG_TABLE_NAME = 'signalements' AND NEW.statut = 'a_traiter') THEN
    PERFORM prevenir_moderation(jsonb_build_object('type', 'INSERT', 'table', TG_TABLE_NAME, 'record', jsonb_build_object(
      'id', NEW.id,
      'ext_key', CASE WHEN TG_TABLE_NAME = 'signalements' THEN NULL ELSE to_jsonb(NEW) ->> 'ext_key' END,
      'objet_id', CASE WHEN TG_TABLE_NAME = 'signalements' THEN to_jsonb(NEW) ->> 'objet_id' END,
      'genre', CASE WHEN TG_TABLE_NAME = 'suggestions' THEN to_jsonb(NEW) ->> 'genre' END,
      'motif', CASE WHEN TG_TABLE_NAME = 'signalements' THEN to_jsonb(NEW) ->> 'motif' END)));
  END IF;
  RETURN NEW;
END $$;
-- Un avis publié d'emblée (contributeur de confiance) n'alerte pas ; un avis modifié qui repasse en relecture, si.
CREATE TRIGGER avis_alerte AFTER INSERT OR UPDATE OF statut ON avis FOR EACH ROW
  WHEN (NEW.statut = 'en_relecture') EXECUTE FUNCTION alerter_moderation();
CREATE TRIGGER photos_alerte AFTER INSERT ON photos FOR EACH ROW EXECUTE FUNCTION alerter_moderation();
CREATE TRIGGER suggestions_alerte AFTER INSERT ON suggestions FOR EACH ROW EXECUTE FUNCTION alerter_moderation();
CREATE TRIGGER signalements_alerte AFTER INSERT ON signalements FOR EACH ROW EXECUTE FUNCTION alerter_moderation();

-- Récapitulatif chaque matin à 8 h aux Antilles (12 h UTC) : compte de ce qui attend et âge du plus ancien.
CREATE FUNCTION recapitulatif_moderation() RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path = public AS $$
  SELECT prevenir_moderation(jsonb_build_object(
    'type', 'recapitulatif',
    'avis', (SELECT count(*) FROM avis WHERE statut = 'en_relecture'),
    'photos', (SELECT count(*) FROM photos WHERE statut = 'en_relecture'),
    'suggestions', (SELECT count(*) FROM suggestions WHERE statut = 'en_relecture'),
    'signalements', (SELECT count(*) FROM signalements WHERE statut = 'a_traiter'),
    'plus_ancien', (SELECT min(cree_le)::text FROM (
        SELECT cree_le FROM avis WHERE statut = 'en_relecture'
        UNION ALL SELECT cree_le FROM photos WHERE statut = 'en_relecture'
        UNION ALL SELECT cree_le FROM suggestions WHERE statut = 'en_relecture'
        UNION ALL SELECT cree_le FROM signalements WHERE statut = 'a_traiter') t)));
$$;
REVOKE ALL ON FUNCTION recapitulatif_moderation() FROM public;
SELECT cron.schedule('nootic-recapitulatif-moderation', '0 12 * * *', 'SELECT recapitulatif_moderation()');

COMMIT;
