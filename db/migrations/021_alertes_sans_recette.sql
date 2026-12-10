-- 10/12/2026 : le robot de recette dépose un avis, une photo et un signalement `[recette]` à chaque passage, puis les supprime.
-- Le fondateur recevait pour eux « avis à valider » alors qu'il n'y avait rien à relire. Les contenus du compte de test
-- « recette » (docs/RECETTE.md) ne déclenchent plus d'alerte ; le reste de alerter_moderation() est celui de 020.
BEGIN;

INSERT INTO reglages (cle, valeur) VALUES ('compte_recette', 'bbouffard50+recette@gmail.com')
  ON CONFLICT (cle) DO UPDATE SET valeur = EXCLUDED.valeur;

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
  IF NOT urgent AND e.dernier_envoi > now() - interval '1 hour' THEN   -- déjà prévenu il y a moins d'une heure : on compte
    UPDATE alertes_etat SET en_attente = en_attente + 1 WHERE id;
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
    UPDATE alertes_etat SET dernier_envoi = now(), en_attente = 0 WHERE id;
  END IF;
  RETURN NEW;
END $$;

COMMIT;
