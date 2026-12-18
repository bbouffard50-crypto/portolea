-- 032 — Bourse aux équipiers, lot 5 (D120, docs/BOURSE-EQUIPIERS.md § 2.2, maquette « partage ») : chaque annonce publiée par
-- un profil vérifié (030) part aussi sur le canal Telegram de Portolea, par le robot du canal (API Bot de Telegram, gratuite).
-- Le message dit le trajet, les dates, le type d'annonce et le lien ; jamais le texte du membre ni son pseudo. Rien ne part tant
-- que reglages.telegram_jeton et reglages.telegram_canal ne sont pas remplis (le fondateur crée le robot et le canal). Le
-- partage dans les groupes Facebook, lui, reste fait par le membre (lecture seule côté Portolea) : voir equipiers.js.
-- Après 031. Tester avec db/essais/032_pglite.mjs. Tout ou rien.
BEGIN;

CREATE FUNCTION annonce_telegram() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE jeton text := reglage('telegram_jeton'); canal text := reglage('telegram_canal'); d text; r text; texte text;
BEGIN
  IF jeton IS NULL OR canal IS NULL OR jeton LIKE 'REMPLACER%' OR NOT membre_verifie(NEW.membre_id) THEN RETURN NEW; END IF;
  SELECT nom INTO d FROM lieux WHERE id = NEW.depart_id;
  SELECT nom INTO r FROM lieux WHERE id = NEW.arrivee_id;
  texte := '⛵ ' || CASE WHEN NEW.depart_cle = NEW.arrivee_cle THEN d ELSE d || ' → ' || r END
    || E'\n' || to_char(NEW.date_debut, 'DD/MM/YYYY') || ' → ' || to_char(NEW.date_fin, 'DD/MM/YYYY') || CASE WHEN NEW.dates_souples THEN ' (±)' ELSE '' END
    || E'\n' || CASE WHEN NEW.sens = 'equipiers'
         THEN 'Bateau cherche ' || NEW.places || ' équipier' || CASE WHEN NEW.places > 1 THEN 's' ELSE '' END || ' · Boat looking for ' || NEW.places || ' crew'
         ELSE 'Équipier cherche un bateau · Crew looking for a boat' END
    || E'\n' || reglage('site_url') || '/' || NEW.langue || '/equipiers/annonce/' || NEW.id || '/';
  PERFORM net.http_post(url := 'https://api.telegram.org/bot' || jeton || '/sendMessage',
    body := jsonb_build_object('chat_id', canal, 'text', texte, 'disable_notification', true),
    headers := jsonb_build_object('Content-Type', 'application/json'), timeout_milliseconds := 5000);
  RETURN NEW;
END $$;
CREATE TRIGGER annonce_telegram AFTER INSERT ON annonces FOR EACH ROW WHEN (NEW.statut = 'publiee') EXECUTE FUNCTION annonce_telegram();
REVOKE EXECUTE ON FUNCTION annonce_telegram() FROM public, anon, authenticated;

COMMIT;
