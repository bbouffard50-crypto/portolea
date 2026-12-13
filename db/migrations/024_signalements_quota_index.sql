-- 024 — Audit technique du 13/12/2026 (docs/AUDIT-2026-12.md) : signalements sous quota, alerte « urgente » sous anti-rafale,
-- index des clés étrangères lues par le site et l'admin. Après 021. Tout ou rien.
--
-- 1. Un visiteur (anon) pouvait insérer des signalements sans limite (policy WITH CHECK (true), aucun quota dans
--    signalements_avant) et chaque ligne envoyait aussitôt un e-mail « signalement à traiter » (Resend : 100 par jour gratuits).
--    Le signalement sans compte reste possible (DSA, notice & action) : au plus 3 par adresse e-mail et par heure, 20 anonymes
--    par heure en tout ; un membre : 10 par heure. Et au plus un e-mail urgent par quart d'heure ; le reste est compté et
--    annoncé dans l'envoi suivant, comme pour les avis.
-- 2. Les colonnes filtrées par compte.js, l'admin et les quotas (photos.membre_id, photos.avis_id, suggestions.membre_id,
--    signalements.membre_id, signalements (objet, objet_id)) et les clés vers profils des modérateurs n'avaient pas d'index :
--    la suppression d'un compte ou la page « Mes contributions » parcouraient les tables entières.
BEGIN;

ALTER TABLE signalements ADD CONSTRAINT signalements_email_longueur CHECK (email IS NULL OR char_length(email) <= 120);

CREATE OR REPLACE FUNCTION signalements_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  depuis timestamptz := now() - interval '1 hour';
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF NOT est_moderateur() THEN RAISE EXCEPTION 'reserve_aux_moderateurs'; END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN NEW.modere_par := auth.uid(); NEW.modere_le := now(); END IF;
    RETURN NEW;
  END IF;
  IF auth.uid() IS NOT NULL THEN NEW.membre_id := auth.uid(); NEW.email := NULL; ELSE NEW.membre_id := NULL; END IF;
  NEW.email := nullif(lower(btrim(NEW.email)), '');
  IF NEW.membre_id IS NOT NULL THEN
    IF (SELECT count(*) FROM signalements WHERE membre_id = NEW.membre_id AND cree_le > depuis) >= 10 THEN
      RAISE EXCEPTION 'quota_signalements';
    END IF;
  ELSE
    IF (SELECT count(*) FROM signalements WHERE email = NEW.email AND cree_le > depuis) >= 3
       OR (SELECT count(*) FROM signalements WHERE membre_id IS NULL AND cree_le > depuis) >= 20 THEN
      RAISE EXCEPTION 'quota_signalements';
    END IF;
  END IF;
  NEW.texte := nullif(btrim(NEW.texte), '');
  NEW.statut := 'a_traiter'; NEW.reponse := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL; NEW.cree_le := now();
  RETURN NEW;
END $$;

ALTER TABLE alertes_etat
  ADD COLUMN IF NOT EXISTS dernier_urgent timestamptz,
  ADD COLUMN IF NOT EXISTS urgents_en_attente integer NOT NULL DEFAULT 0;

-- Même fonction que 021, avec l'anti-rafale des signalements (15 min) ; les autres contributions gardent l'heure.
CREATE OR REPLACE FUNCTION alerter_moderation() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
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
  IF lower(coalesce(r ->> 'email', '')) = lower(reglage('compte_recette'))
     OR EXISTS (SELECT 1 FROM auth.users u WHERE u.id = (r ->> 'membre_id')::uuid AND lower(u.email) = lower(reglage('compte_recette'))) THEN
    RETURN NEW;                                                        -- contenu du robot de recette : pas d'alerte
  END IF;
  SELECT * INTO e FROM alertes_etat FOR UPDATE;
  ligne := genre || ' ' || NEW.id || coalesce(' (' || left(sous, 40) || ')', '') || coalesce(' — ' || lieu, '');
  IF urgent THEN
    IF e.dernier_urgent > now() - interval '15 minutes' THEN            -- déjà prévenu il y a moins d'un quart d'heure : on compte
      UPDATE alertes_etat SET urgents_en_attente = urgents_en_attente + 1 WHERE id;
      RETURN NEW;
    END IF;
    IF e.urgents_en_attente > 0 THEN
      ligne := ligne || E'\n' || e.urgents_en_attente || CASE WHEN e.urgents_en_attente > 1 THEN ' autres signalements' ELSE ' autre signalement' END || ' depuis un quart d''heure.';
    END IF;
    PERFORM alerter_admin('Portolea : signalement à traiter'
      || CASE WHEN e.urgents_en_attente > 0 THEN ' (+' || e.urgents_en_attente || ')' ELSE '' END, ligne);
    UPDATE alertes_etat SET dernier_urgent = now(), urgents_en_attente = 0 WHERE id;
    RETURN NEW;
  END IF;
  IF e.dernier_envoi > now() - interval '1 hour' THEN                   -- déjà prévenu il y a moins d'une heure : on compte
    UPDATE alertes_etat SET en_attente = en_attente + 1 WHERE id;
    RETURN NEW;
  END IF;
  IF e.en_attente > 0 THEN
    ligne := ligne || E'\n' || e.en_attente || CASE WHEN e.en_attente > 1 THEN ' autres entrées' ELSE ' autre entrée' END || ' depuis une heure.';
  END IF;
  PERFORM alerter_admin('Portolea : ' || genre || ' à valider'
    || CASE WHEN e.en_attente > 0 THEN ' (+' || e.en_attente || ' depuis une heure)' ELSE '' END, ligne);
  UPDATE alertes_etat SET dernier_envoi = now(), en_attente = 0 WHERE id;
  RETURN NEW;
END $$;

-- Index des clés étrangères et des colonnes filtrées (compte.js « Mes contributions », quotas, admin/membres.py, cascades).
CREATE INDEX IF NOT EXISTS photos_membre_idx ON photos (membre_id, cree_le DESC);
CREATE INDEX IF NOT EXISTS photos_avis_idx ON photos (avis_id);
CREATE INDEX IF NOT EXISTS suggestions_membre_idx ON suggestions (membre_id, cree_le DESC);
CREATE INDEX IF NOT EXISTS signalements_membre_idx ON signalements (membre_id, cree_le DESC);
CREATE INDEX IF NOT EXISTS signalements_email_idx ON signalements (email, cree_le DESC) WHERE email IS NOT NULL;
CREATE INDEX IF NOT EXISTS signalements_objet_idx ON signalements (objet, objet_id);
CREATE INDEX IF NOT EXISTS avis_modere_par_idx ON avis (modere_par);
CREATE INDEX IF NOT EXISTS photos_modere_par_idx ON photos (modere_par);
CREATE INDEX IF NOT EXISTS suggestions_modere_par_idx ON suggestions (modere_par);
CREATE INDEX IF NOT EXISTS signalements_modere_par_idx ON signalements (modere_par);

COMMIT;
