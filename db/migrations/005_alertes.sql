-- 005 — Alertes de modération (D042, docs/AVIS.md §6) : à chaque contribution, et chaque matin un récapitulatif, la base
-- écrit elle-même à l'admin par Resend (D083) : aucun site en ligne n'est nécessaire. Après 004_avis.sql. Tout ou rien.
-- Après l'exécution, dans l'éditeur SQL et jamais dans le dépôt : UPDATE reglages SET valeur = '…' WHERE cle = 'resend_cle'
-- (et 'alerte_email'). Tant que la clé vaut REMPLACER…, rien ne part. 'ntfy_sujet' (facultatif) ajoute une notification ntfy.
-- Anti-rafale : au plus un e-mail par heure, sauf signalement (DSA) et récapitulatif ; ce qui arrive entre-temps est compté et
-- annoncé dans l'envoi suivant. Jamais le texte de l'avis : le genre, le numéro, le lieu.
-- Extensions : pg_net (requêtes HTTP depuis la base) et pg_cron (planificateur), incluses dans l'offre gratuite Supabase.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pg_net;
CREATE EXTENSION IF NOT EXISTS pg_cron;

-- Réglages lus par les fonctions ; jamais lisibles depuis le site (RLS sans règle, aucun droit pour anon ni authenticated).
CREATE TABLE reglages (
  cle    text PRIMARY KEY,
  valeur text NOT NULL
);
ALTER TABLE reglages ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON reglages FROM anon, authenticated;
INSERT INTO reglages (cle, valeur) VALUES
  ('resend_cle', 'REMPLACER-PAR-LA-CLE-RESEND'),
  ('expediteur', 'Portolea <notifications@portolea.com>'),       -- domaine vérifié chez Resend
  ('alerte_email', 'REMPLACER-PAR-L-ADRESSE-DE-L-ADMIN'),
  ('admin', 'Administrer Portolea.command → À valider');         -- où relire, cité dans chaque alerte

CREATE FUNCTION reglage(p_cle text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT valeur FROM reglages WHERE cle = p_cle;
$$;
REVOKE ALL ON FUNCTION reglage(text) FROM public;

-- Un e-mail texte par Resend, sans attendre la réponse (pg_net est asynchrone ; journal : net._http_response).
CREATE FUNCTION envoyer_courriel(p_a text, p_objet text, p_texte text) RETURNS void LANGUAGE plpgsql SECURITY DEFINER
SET search_path = public AS $$
BEGIN
  IF p_a IS NULL OR p_a NOT LIKE '%@%' OR coalesce(reglage('resend_cle'), 'REMPLACER') LIKE 'REMPLACER%' THEN RETURN; END IF;
  PERFORM net.http_post(
    url := 'https://api.resend.com/emails',
    body := jsonb_build_object('from', reglage('expediteur'), 'to', jsonb_build_array(p_a), 'subject', p_objet, 'text', p_texte),
    headers := jsonb_build_object('Content-Type', 'application/json', 'Authorization', 'Bearer ' || reglage('resend_cle')),
    timeout_milliseconds := 5000);
END $$;
REVOKE ALL ON FUNCTION envoyer_courriel(text, text, text) FROM public;

CREATE FUNCTION alerter_admin(p_objet text, p_texte text) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  corps text := p_texte || E'\n\nÀ relire dans l''admin : ' || coalesce(reglage('admin'), 'l''admin');
BEGIN
  PERFORM envoyer_courriel(reglage('alerte_email'), p_objet, corps);
  IF reglage('ntfy_sujet') IS NOT NULL THEN
    PERFORM net.http_post(url := 'https://ntfy.sh/',   -- publication JSON de ntfy : le sujet va dans le corps
      body := jsonb_build_object('topic', reglage('ntfy_sujet'), 'title', p_objet, 'message', corps), timeout_milliseconds := 5000);
  END IF;
END $$;
REVOKE ALL ON FUNCTION alerter_admin(text, text) FROM public;

-- Anti-rafale : une seule ligne, l'heure du dernier e-mail et ce qui est arrivé depuis.
CREATE TABLE alertes_etat (
  id            boolean PRIMARY KEY DEFAULT true CHECK (id),
  dernier_envoi timestamptz,
  en_attente    integer NOT NULL DEFAULT 0
);
ALTER TABLE alertes_etat ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON alertes_etat FROM anon, authenticated;
INSERT INTO alertes_etat DEFAULT VALUES;

CREATE FUNCTION alerter_moderation() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  r jsonb := to_jsonb(NEW);
  urgent boolean := TG_TABLE_NAME = 'signalements';
  genre text := CASE TG_TABLE_NAME WHEN 'avis' THEN 'avis' WHEN 'photos' THEN 'photo' WHEN 'suggestions' THEN 'suggestion' ELSE 'signalement' END;
  sous text := coalesce(r ->> 'genre', r ->> 'motif');
  lieu text := left(coalesce(r ->> 'ext_key', (r ->> 'objet') || ' ' || (r ->> 'objet_id'), r ->> 'nom'), 120);
  e alertes_etat;
  ligne text;
BEGIN
  IF r ->> 'statut' IS DISTINCT FROM (CASE WHEN urgent THEN 'a_traiter' ELSE 'en_relecture' END) THEN RETURN NEW; END IF;
  SELECT * INTO e FROM alertes_etat FOR UPDATE;
  IF NOT urgent AND e.dernier_envoi > now() - interval '1 hour' THEN   -- déjà prévenu il y a moins d'une heure : on compte
    UPDATE alertes_etat SET en_attente = en_attente + 1;
    RETURN NEW;
  END IF;
  ligne := genre || ' ' || NEW.id || coalesce(' (' || left(sous, 40) || ')', '') || coalesce(' — ' || lieu, '');
  IF urgent THEN
    PERFORM alerter_admin('Portolea : signalement à traiter', ligne);
  ELSE
    IF e.en_attente > 0 THEN
      ligne := ligne || E'\n' || e.en_attente || CASE WHEN e.en_attente > 1 THEN ' autres entrées' ELSE ' autre entrée' END || ' depuis une heure.';
    END IF;
    PERFORM alerter_admin('Portolea : ' || genre || ' à valider'
      || CASE WHEN e.en_attente > 0 THEN ' (+' || e.en_attente || ' depuis une heure)' ELSE '' END, ligne);
    UPDATE alertes_etat SET dernier_envoi = now(), en_attente = 0;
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
CREATE FUNCTION recapitulatif_moderation() RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  n_avis integer := (SELECT count(*) FROM avis WHERE statut = 'en_relecture');
  n_photos integer := (SELECT count(*) FROM photos WHERE statut = 'en_relecture');
  n_suggestions integer := (SELECT count(*) FROM suggestions WHERE statut = 'en_relecture');
  n_signalements integer := (SELECT count(*) FROM signalements WHERE statut = 'a_traiter');
  total integer := n_avis + n_photos + n_suggestions + n_signalements;
  ancien timestamptz := (SELECT min(cree_le) FROM (
      SELECT cree_le FROM avis WHERE statut = 'en_relecture'
      UNION ALL SELECT cree_le FROM photos WHERE statut = 'en_relecture'
      UNION ALL SELECT cree_le FROM suggestions WHERE statut = 'en_relecture'
      UNION ALL SELECT cree_le FROM signalements WHERE statut = 'a_traiter') t);
  lignes text[] := '{}';
BEGIN
  IF n_avis > 0 THEN lignes := lignes || (n_avis || ' avis'); END IF;
  IF n_photos > 0 THEN lignes := lignes || (n_photos || CASE WHEN n_photos > 1 THEN ' photos' ELSE ' photo' END); END IF;
  IF n_suggestions > 0 THEN lignes := lignes || (n_suggestions || CASE WHEN n_suggestions > 1 THEN ' suggestions' ELSE ' suggestion' END); END IF;
  IF n_signalements > 0 THEN lignes := lignes || (n_signalements || CASE WHEN n_signalements > 1 THEN ' signalements' ELSE ' signalement' END); END IF;
  IF total = 0 THEN lignes := ARRAY['Rien en attente.']; END IF;
  IF ancien IS NOT NULL THEN lignes := lignes || ('Le plus ancien attend depuis le ' || to_char(ancien, 'YYYY-MM-DD') || '.'); END IF;
  PERFORM alerter_admin(CASE WHEN total > 0 THEN 'Portolea : ' || total || ' à valider ce matin' ELSE 'Portolea : rien à valider ce matin' END,
    array_to_string(lignes, E'\n'));
END $$;
REVOKE ALL ON FUNCTION recapitulatif_moderation() FROM public;
SELECT cron.schedule('portolea-recapitulatif-moderation', '0 12 * * *', 'SELECT recapitulatif_moderation()');

COMMIT;
