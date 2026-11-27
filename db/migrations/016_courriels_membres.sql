-- 016 — E-mails aux membres (D083), envoyés par la base comme les alertes de 005 (Resend) : après 005, 006 et 012. Tout ou rien.
-- 1. Avis publié ou refusé : à l'auteur, s'il l'a demandé (profils.alertes_email, opt-in de 002). Jamais le texte de l'avis.
-- 2. Après un voyage : le lendemain de la date de fin d'un itinéraire enregistré en son nom, une invitation à noter ses escales,
--    à tout membre qui ne s'est pas désinscrit (profils.courriels_voyage, décision du fondateur ; lien de désinscription dans
--    chaque e-mail). Un e-mail par membre et par jour, une seule fois par itinéraire ; pas pour un itinéraire au nom d'une
--    entreprise (l'auteur n'est pas le voyageur), ni sans dates choisies, ni pour un voyage fini depuis plus de 14 jours.
-- reglages.site_url : adresse du site dans les liens (localhost tant que le site n'est pas en ligne, puis https://portolea.com).
BEGIN;

INSERT INTO reglages (cle, valeur) VALUES ('site_url', 'http://localhost:8000');

ALTER TABLE profils ADD COLUMN courriels_voyage boolean NOT NULL DEFAULT true;   -- « M'écrire après mes voyages » (Profil)
GRANT UPDATE (courriels_voyage) ON profils TO authenticated;

-- Itinéraires déjà relancés (table à part : écrire dans itineraires toucherait modifie_le).
CREATE TABLE itineraires_relances (
  itineraire_id uuid PRIMARY KEY REFERENCES itineraires(id) ON DELETE CASCADE,
  envoye_le     timestamptz NOT NULL DEFAULT now()
);
ALTER TABLE itineraires_relances ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON itineraires_relances FROM anon, authenticated;

-- Pied commun : pourquoi cet e-mail, et comment ne plus le recevoir.
CREATE FUNCTION pied_courriel(p_en boolean, p_raison text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT E'\n\n' || CASE WHEN p_en THEN 'Fair winds,' || E'\n' || 'The Portolea team' ELSE 'Bon vent,' || E'\n' || 'L''équipe Portolea' END
    || E'\n\n--\n' || p_raison || E'\n'
    || CASE WHEN p_en THEN 'To stop these e-mails, untick the matching box in your profile: ' ELSE 'Pour ne plus en recevoir, décochez la case correspondante dans votre profil : ' END
    || reglage('site_url') || '/fr/compte/#profil';
$$;
REVOKE ALL ON FUNCTION pied_courriel(boolean, text) FROM public;

CREATE FUNCTION prevenir_auteur_avis() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  p profils;
  a text;
  en boolean;
  lieu text := regexp_replace(NEW.ext_key, '^.*/', '');   -- « caraibes-gps/3.40/Champagne Beach » → « Champagne Beach »
  lien text := reglage('site_url') || '/fr/compte/#avis';
  objet text;
  corps text;
BEGIN
  SELECT * INTO p FROM profils WHERE id = NEW.membre_id;
  IF NOT FOUND OR NOT p.alertes_email THEN RETURN NEW; END IF;
  SELECT email INTO a FROM auth.users WHERE id = NEW.membre_id;
  en := p.langue <> 'fr';
  IF NEW.statut = 'publie' THEN
    objet := CASE WHEN en THEN 'Your review of ' || lieu || ' is published' ELSE 'Votre avis sur ' || lieu || ' est publié' END;
    corps := CASE WHEN en
      THEN 'Hello ' || p.pseudo || E',\n\nThank you! Your review of ' || lieu || ' has been checked and published: other sailors can now read it.'
           || E'\n\nYour reviews: ' || lien
      ELSE 'Bonjour ' || p.pseudo || E',\n\nMerci ! Votre avis sur ' || lieu || ' a été relu et publié : les autres marins peuvent maintenant le lire.'
           || E'\n\nVos avis : ' || lien END;
  ELSE
    objet := CASE WHEN en THEN 'Your review of ' || lieu || ' was not published' ELSE 'Votre avis sur ' || lieu || ' n''a pas été publié' END;
    corps := CASE WHEN en
      THEN 'Hello ' || p.pseudo || E',\n\nYour review of ' || lieu || ' was not published.'
           || coalesce(E'\nModerator''s reason: ' || NEW.motif_refus || '.', '') || E'\n\nYour reviews: ' || lien
      ELSE 'Bonjour ' || p.pseudo || E',\n\nVotre avis sur ' || lieu || ' n''a pas été publié.'
           || coalesce(E'\nMotif du modérateur : ' || NEW.motif_refus || '.', '') || E'\n\nVos avis : ' || lien END;
  END IF;
  PERFORM envoyer_courriel(a, objet, corps || pied_courriel(en, CASE WHEN en
    THEN 'You receive this e-mail because you asked to be told when your reviews are published or refused.'
    ELSE 'Vous recevez cet e-mail parce que vous avez demandé à être prévenu quand vos avis sont publiés ou refusés.' END));
  RETURN NEW;
END $$;
-- Publié d'emblée (contributeur de confiance), publié ou refusé par le modérateur ; pas quand l'avis est retiré.
CREATE TRIGGER avis_auteur_publie AFTER INSERT ON avis FOR EACH ROW
  WHEN (NEW.statut = 'publie') EXECUTE FUNCTION prevenir_auteur_avis();
CREATE TRIGGER avis_auteur_decision AFTER UPDATE OF statut ON avis FOR EACH ROW
  WHEN (OLD.statut IS DISTINCT FROM NEW.statut AND NEW.statut IN ('publie', 'refuse')) EXECUTE FUNCTION prevenir_auteur_avis();

-- Itinéraires dont le voyage s'est fini hier ou dans les 14 jours, pas encore relancés. La date de fin est celle du dernier
-- jour du programme enregistré ; elle est absente quand l'utilisateur n'a pas choisi de dates (datesSupposees).
CREATE FUNCTION voyages_a_relancer() RETURNS TABLE (id uuid, auteur_id uuid, cree_le timestamptz, fin date)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT i.id, i.auteur_id, i.cree_le, f.fin
  FROM itineraires i
  JOIN profils p ON p.id = i.auteur_id
  CROSS JOIN LATERAL (SELECT CASE WHEN i.resultat -> 'jours' -> -1 ->> 'date' ~ '^\d{4}-\d{2}-\d{2}$'
                                  THEN (i.resultat -> 'jours' -> -1 ->> 'date')::date END AS fin) f
  WHERE i.entreprise_id IS NULL AND p.courriels_voyage
    AND f.fin BETWEEN current_date - 14 AND current_date - 1
    AND NOT EXISTS (SELECT 1 FROM itineraires_relances r WHERE r.itineraire_id = i.id);
$$;
REVOKE ALL ON FUNCTION voyages_a_relancer() FROM public;

CREATE FUNCTION relancer_voyages() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  v record;
  n integer := 0;
  en boolean;
  escales text;
BEGIN
  IF coalesce(reglage('resend_cle'), 'REMPLACER') LIKE 'REMPLACER%' THEN RETURN 0; END IF;   -- sans clé : rien n'est marqué envoyé
  FOR v IN
    SELECT DISTINCT ON (r.auteur_id) r.id, r.fin, i.titre, i.resultat, p.pseudo, p.langue, u.email
    FROM voyages_a_relancer() r
    JOIN itineraires i ON i.id = r.id JOIN profils p ON p.id = r.auteur_id JOIN auth.users u ON u.id = r.auteur_id
    ORDER BY r.auteur_id, r.cree_le DESC            -- plusieurs variantes du même voyage : la dernière enregistrée
  LOOP
    -- Les nuits passées dans un lieu qui a sa fiche, dans l'ordre du voyage, dix au plus.
    SELECT string_agg('- ' || (v.resultat -> 'lieux' -> k.cle ->> 'n') || ' : ' || reglage('site_url')
                      || (v.resultat -> 'lieux' -> k.cle ->> 'u') || '#avis', E'\n' ORDER BY k.o)
      INTO escales
    FROM (SELECT j ->> 'nuit' AS cle, min(o) AS o FROM jsonb_array_elements(v.resultat -> 'jours') WITH ORDINALITY AS t(j, o)
          WHERE j ->> 'nuit' IS NOT NULL GROUP BY j ->> 'nuit' ORDER BY min(o) LIMIT 10) k
    WHERE v.resultat -> 'lieux' -> k.cle ->> 'u' ~ '^/[a-z]{2}/' AND v.resultat -> 'lieux' -> k.cle ->> 'n' IS NOT NULL;
    IF escales IS NULL THEN CONTINUE; END IF;
    en := v.langue <> 'fr';
    PERFORM envoyer_courriel(v.email,
      CASE WHEN en THEN 'How was your trip?' ELSE 'Comment s''est passé votre voyage ?' END,
      CASE WHEN en
        THEN 'Hello ' || v.pseudo || E',\n\nYour itinerary "' || v.titre || '" ended on ' || to_char(v.fin, 'YYYY-MM-DD')
             || E'. How were your stops?\nYour review helps other sailors choose where to anchor. A rating is enough, the text is optional:\n\n'
        ELSE 'Bonjour ' || v.pseudo || E',\n\nVotre itinéraire « ' || v.titre || ' » s''est terminé le ' || to_char(v.fin, 'DD/MM/YYYY')
             || E'. Comment se sont passées vos escales ?\nVotre avis aide les autres marins à choisir leur mouillage. Une note suffit, le texte est facultatif :\n\n' END
      || escales || pied_courriel(en, CASE WHEN en
        THEN 'You receive this e-mail because you saved this itinerary on Portolea.'
        ELSE 'Vous recevez cet e-mail parce que vous avez enregistré cet itinéraire sur Portolea.' END));
    n := n + 1;
  END LOOP;
  INSERT INTO itineraires_relances (itineraire_id) SELECT r.id FROM voyages_a_relancer() r ON CONFLICT DO NOTHING;
  RETURN n;
END $$;
REVOKE ALL ON FUNCTION relancer_voyages() FROM public;
-- Chaque matin à 9 h aux Antilles (13 h UTC), une heure après le récapitulatif de modération.
SELECT cron.schedule('portolea-relance-voyages', '0 13 * * *', 'SELECT relancer_voyages()');

COMMIT;
