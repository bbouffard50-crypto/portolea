-- 031 — Bourse aux équipiers, lot 4 (D120, docs/BOURSE-EQUIPIERS.md § 2.2 A4) : alertes par trajet. Un membre enregistre un
-- départ et, s'il veut, une arrivée (un point et un rayon en milles, repris de sa recherche), des dates et le type d'annonce ;
-- à chaque annonce publiée qui correspond, la base lui écrit tout de suite (e-mail, sans le texte de l'annonce), au plus dix
-- e-mails d'alerte par jour et par membre. Dix alertes au plus par membre ; une alerte sans date de fin s'arrête après un an.
-- Après 030. Tester avec db/essais/031_pglite.mjs. Tout ou rien.
BEGIN;

CREATE TABLE alertes_trajets (
  id             bigserial PRIMARY KEY,
  membre_id      uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  sens           text CHECK (sens IN ('equipiers', 'embarquement')),          -- NULL : les deux
  depart_nom     text NOT NULL CHECK (char_length(depart_nom) BETWEEN 1 AND 120),
  depart_lat     double precision NOT NULL CHECK (depart_lat BETWEEN -90 AND 90),
  depart_lon     double precision NOT NULL CHECK (depart_lon BETWEEN -180 AND 180),
  arrivee_nom    text CHECK (char_length(arrivee_nom) BETWEEN 1 AND 120),
  arrivee_lat    double precision CHECK (arrivee_lat BETWEEN -90 AND 90),
  arrivee_lon    double precision CHECK (arrivee_lon BETWEEN -180 AND 180),
  rayon_nm       integer NOT NULL DEFAULT 25 CHECK (rayon_nm BETWEEN 5 AND 300),
  du             date,
  au             date,
  langue         text NOT NULL DEFAULT 'fr' CHECK (langue IN ('fr', 'en', 'de', 'es', 'pl', 'it')),
  cree_le        timestamptz NOT NULL DEFAULT now(),
  CHECK ((arrivee_nom IS NULL) = (arrivee_lat IS NULL) AND (arrivee_lat IS NULL) = (arrivee_lon IS NULL)),
  CHECK (au IS NULL OR du IS NULL OR au >= du)
);
CREATE INDEX alertes_trajets_membre_idx ON alertes_trajets (membre_id);

-- Envois faits : une annonce n'est jamais signalée deux fois au même membre ; le quota du jour se compte ici.
CREATE TABLE alertes_envois (
  membre_id  uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  annonce_id bigint NOT NULL REFERENCES annonces(id) ON DELETE CASCADE,
  envoye_le  timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (membre_id, annonce_id)
);
ALTER TABLE alertes_envois ENABLE ROW LEVEL SECURITY;
REVOKE ALL ON alertes_envois FROM anon, authenticated;

-- Distance en milles nautiques (grand cercle).
CREATE FUNCTION milles_entre(la1 double precision, lo1 double precision, la2 double precision, lo2 double precision) RETURNS double precision
LANGUAGE sql IMMUTABLE AS $$
  SELECT 3440.065 * 2 * asin(least(1, sqrt(sin(radians(la2 - la1) / 2) ^ 2 + cos(radians(la1)) * cos(radians(la2)) * sin(radians(lo2 - lo1) / 2) ^ 2)));
$$;

CREATE FUNCTION alerte_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF TG_OP = 'INSERT' THEN
    IF (SELECT count(*) FROM alertes_trajets WHERE membre_id = NEW.membre_id) >= 10 THEN RAISE EXCEPTION 'quota_alertes'; END IF;
    NEW.cree_le := now();
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER alerte_avant BEFORE INSERT ON alertes_trajets FOR EACH ROW EXECUTE FUNCTION alerte_avant();
REVOKE EXECUTE ON FUNCTION alerte_avant() FROM public, anon, authenticated;

ALTER TABLE alertes_trajets ENABLE ROW LEVEL SECURITY;
CREATE POLICY alertes_lire ON alertes_trajets FOR SELECT TO authenticated USING (membre_id = auth.uid());
CREATE POLICY alertes_ajouter ON alertes_trajets FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY alertes_supprimer ON alertes_trajets FOR DELETE TO authenticated USING (membre_id = auth.uid());
GRANT SELECT, DELETE ON alertes_trajets TO authenticated;
GRANT INSERT (membre_id, sens, depart_nom, depart_lat, depart_lon, arrivee_nom, arrivee_lat, arrivee_lon, rayon_nm, du, au, langue)
  ON alertes_trajets TO authenticated;
GRANT USAGE ON SEQUENCE alertes_trajets_id_seq TO authenticated;

-- À la publication d'une annonce : les alertes qui la couvrent (sauf celles de son auteur), une fois par membre.
CREATE FUNCTION annonce_alertes() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  d lieux; r lieux; x record; a text; en boolean; lien text; trajet text;
BEGIN
  SELECT * INTO d FROM lieux WHERE id = NEW.depart_id;
  SELECT * INTO r FROM lieux WHERE id = NEW.arrivee_id;
  trajet := CASE WHEN NEW.depart_cle = NEW.arrivee_cle THEN d.nom ELSE d.nom || ' → ' || r.nom END;
  FOR x IN
    SELECT DISTINCT ON (t.membre_id) t.membre_id, t.langue, p.pseudo
      FROM alertes_trajets t JOIN profils p ON p.id = t.membre_id
     WHERE t.membre_id <> NEW.membre_id
       AND (t.sens IS NULL OR t.sens = NEW.sens)
       AND t.cree_le > now() - interval '1 year'
       AND (t.au IS NULL OR t.au >= current_date)
       AND milles_entre(t.depart_lat, t.depart_lon, d.lat, d.lon) <= t.rayon_nm
       AND (t.arrivee_lat IS NULL OR milles_entre(t.arrivee_lat, t.arrivee_lon, r.lat, r.lon) <= t.rayon_nm)
       AND (t.du IS NULL OR NEW.date_fin >= t.du - CASE WHEN NEW.dates_souples THEN 7 ELSE 0 END)
       AND (t.au IS NULL OR NEW.date_debut <= t.au + CASE WHEN NEW.dates_souples THEN 7 ELSE 0 END)
       AND NOT EXISTS (SELECT 1 FROM alertes_envois e WHERE e.membre_id = t.membre_id AND e.annonce_id = NEW.id)
       AND (SELECT count(*) FROM alertes_envois e WHERE e.membre_id = t.membre_id AND e.envoye_le > now() - interval '1 day') < 10
     ORDER BY t.membre_id, t.id
  LOOP
    INSERT INTO alertes_envois (membre_id, annonce_id) VALUES (x.membre_id, NEW.id);
    SELECT email INTO a FROM auth.users WHERE id = x.membre_id;
    CONTINUE WHEN a IS NULL;
    en := x.langue <> 'fr';
    lien := reglage('site_url') || '/' || x.langue || '/equipiers/annonce/' || NEW.id || '/';
    PERFORM envoyer_courriel(a,
      CASE WHEN en THEN 'New listing on your route: ' || trajet ELSE 'Nouvelle annonce sur votre trajet : ' || trajet END,
      CASE WHEN en
        THEN 'Hello ' || x.pseudo || E',\n\nA new crew listing matches your alert: ' || trajet || ', from ' || NEW.date_debut || ' to ' || NEW.date_fin
             || CASE WHEN NEW.sens = 'equipiers' THEN ' (a boat looking for crew).' ELSE ' (a sailor looking for a boat).' END || E'\n\nRead it: ' || lien
        ELSE 'Bonjour ' || x.pseudo || E',\n\nUne nouvelle annonce correspond à votre alerte : ' || trajet || ', du ' || to_char(NEW.date_debut, 'DD/MM/YYYY')
             || ' au ' || to_char(NEW.date_fin, 'DD/MM/YYYY')
             || CASE WHEN NEW.sens = 'equipiers' THEN ' (un bateau cherche des équipiers).' ELSE ' (un équipier cherche un bateau).' END || E'\n\nLa lire : ' || lien END
      || pied_courriel(en, CASE WHEN en THEN 'You receive this e-mail because you set a route alert. Delete it in your account, under « My listings ».'
                           ELSE 'Vous recevez cet e-mail parce que vous avez créé une alerte de trajet. Supprimez-la dans votre espace, onglet « Mes annonces ».' END));
  END LOOP;
  RETURN NEW;
END $$;
CREATE TRIGGER annonce_alertes AFTER INSERT ON annonces FOR EACH ROW WHEN (NEW.statut = 'publiee') EXECUTE FUNCTION annonce_alertes();
REVOKE EXECUTE ON FUNCTION annonce_alertes() FROM public, anon, authenticated;

-- Export des données (RGPD art. 20) : 030 plus les alertes.
CREATE OR REPLACE FUNCTION mes_donnees() RETURNS jsonb
LANGUAGE sql SECURITY INVOKER STABLE SET search_path = public AS $$
  SELECT jsonb_build_object(
    'profil', (SELECT to_jsonb(p) FROM profils p WHERE p.id = auth.uid()),
    'consentements', (SELECT coalesce(jsonb_agg(to_jsonb(c)), '[]') FROM consentements c WHERE c.membre_id = auth.uid()),
    'listes', (SELECT coalesce(jsonb_agg(jsonb_build_object('nom', l.nom, 'lieux',
                 (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM lieux_sauvegardes s WHERE s.liste_id = l.id))), '[]')
               FROM listes l WHERE l.membre_id = auth.uid()),
    'avis', (SELECT coalesce(jsonb_agg(to_jsonb(a)), '[]') FROM avis a WHERE a.membre_id = auth.uid()),
    'photos', (SELECT coalesce(jsonb_agg(to_jsonb(p)), '[]') FROM photos p WHERE p.membre_id = auth.uid()),
    'suggestions', (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM suggestions s WHERE s.membre_id = auth.uid()),
    'signalements', (SELECT coalesce(jsonb_agg(to_jsonb(g)), '[]') FROM signalements g WHERE g.membre_id = auth.uid()),
    'entreprise', (SELECT jsonb_build_object('nom', e.nom, 'role', m.role, 'depuis', m.ajoute_le)
                   FROM entreprise_membres m JOIN entreprises e ON e.id = m.entreprise_id WHERE m.membre_id = auth.uid()),
    'itineraires', (SELECT coalesce(jsonb_agg(jsonb_build_object('titre', i.titre, 'langue', i.langue, 'message', i.message,
                      'parametres', i.parametres, 'cree_le', i.cree_le, 'entreprise', i.entreprise_id IS NOT NULL)), '[]')
                    FROM itineraires i WHERE i.auteur_id = auth.uid()),
    'retours_itineraires', (SELECT coalesce(jsonb_agg(to_jsonb(r) - 'membre_id'), '[]') FROM itineraire_retours r
                            WHERE r.membre_id = auth.uid()),
    'bateaux', (SELECT coalesce(jsonb_agg(to_jsonb(b) - 'membre_id' - 'entreprise_id' - 'lieu_id'), '[]') FROM flotte b
                WHERE b.membre_id = auth.uid()),
    'annonces', (SELECT coalesce(jsonb_agg(to_jsonb(a) - 'membre_id' - 'depart_id' - 'arrivee_id'), '[]') FROM annonces a
                 WHERE a.membre_id = auth.uid()),
    'equipier', (SELECT to_jsonb(e) - 'membre_id' FROM equipiers e WHERE e.membre_id = auth.uid()),
    'messages', (SELECT coalesce(jsonb_agg(jsonb_build_object('conversation', m.conversation_id, 'texte', m.texte, 'cree_le', m.cree_le)), '[]')
                 FROM messages m WHERE m.auteur_id = auth.uid()),
    'avis_equipage', (SELECT coalesce(jsonb_agg(to_jsonb(v) - 'auteur_id' - 'cible_id'), '[]') FROM avis_equipage v
                      WHERE v.auteur_id = auth.uid()),
    'alertes', (SELECT coalesce(jsonb_agg(to_jsonb(t) - 'membre_id'), '[]') FROM alertes_trajets t WHERE t.membre_id = auth.uid()));
$$;

NOTIFY pgrst, 'reload schema';

COMMIT;
