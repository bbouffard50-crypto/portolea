-- 034 — Bourse aux équipiers, lot 7 (D120, docs/BOURSE-EQUIPIERS.md § 2.2 n° 8 à 10, parcours P4, P5, M1, M2) : côté pro.
-- Un loueur, un propriétaire ou une entreprise publie une mission payée (convoyage, skipper, emploi à bord) : trajet ou port,
-- dates, rémunération indicative, diplômes demandés, date limite (validThrough du JobPosting). Les marins postulent depuis
-- leur profil d'équipier (030, le « CV de marin ») : profil vérifié, et chaque diplôme demandé lu sur l'appareil et pas
-- expiré. L'auteur reçoit un e-mail sans le texte de la candidature, lit les candidatures de ses missions, en retient une ou
-- en refuse ; les échanges continuent par la messagerie (030). Portolea n'encaisse rien (D120 : après le 31/10/2027, la
-- commission passe par une facture du pro). Contrôle du texte par règles, comme les annonces (029).
-- Après 033. Tester avec db/essais/034_pglite.mjs. Tout ou rien.
BEGIN;

CREATE TABLE missions (
  id               bigserial PRIMARY KEY,
  membre_id        uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  pour_entreprise  boolean NOT NULL DEFAULT false,                 -- publiée au nom de l'entreprise du membre (006)
  genre            text NOT NULL CHECK (genre IN ('convoyage', 'skipper', 'emploi')),
  poste            text NOT NULL CHECK (poste IN ('skipper', 'capitaine', 'second', 'matelot', 'hotesse', 'cuisinier', 'mecanicien', 'moniteur', 'convoyeur')),
  titre            text NOT NULL CHECK (char_length(titre) BETWEEN 5 AND 120),
  depart_cle       text NOT NULL, depart_id uuid REFERENCES lieux(id),
  arrivee_cle      text, arrivee_id uuid REFERENCES lieux(id),     -- un convoyage a une arrivée ; un poste à quai n'en a pas
  date_debut       date NOT NULL,
  date_fin         date,
  remuneration_min numeric(9, 2) CHECK (remuneration_min >= 0),
  remuneration_max numeric(9, 2) CHECK (remuneration_max >= 0),
  devise           text NOT NULL DEFAULT 'EUR' CHECK (devise IN ('EUR', 'USD', 'XCD', 'GBP', 'CHF', 'PLN')),
  unite            text NOT NULL DEFAULT 'jour' CHECK (unite IN ('jour', 'semaine', 'mois', 'mission')),
  contrat          text NOT NULL DEFAULT 'mission' CHECK (contrat IN ('mission', 'saison', 'cdd', 'cdi')),
  diplomes         text[] NOT NULL DEFAULT '{}' CHECK (diplomes <@ ARRAY['permis_cotier', 'permis_hauturier', 'crr', 'stcw', 'yachtmaster',
                     'premiers_secours', 'plongee']::text[]),
  texte            text NOT NULL DEFAULT '' CHECK (char_length(texte) <= 3000),
  langue           char(2) NOT NULL DEFAULT 'fr' CHECK (langue IN ('fr', 'en', 'de', 'es', 'pl', 'it')),
  valide_jusqu     date NOT NULL,
  statut           text NOT NULL DEFAULT 'ouverte' CHECK (statut IN ('ouverte', 'pourvue', 'retiree', 'suspendue')),
  cree_le          timestamptz NOT NULL DEFAULT now(),
  modifie_le       timestamptz NOT NULL DEFAULT now(),
  CHECK (date_fin IS NULL OR (date_fin >= date_debut AND date_fin <= date_debut + 366)),
  CHECK (remuneration_max IS NULL OR remuneration_min IS NULL OR remuneration_max >= remuneration_min),
  CHECK (valide_jusqu <= date_debut AND valide_jusqu <= current_date + 120),
  CHECK (genre <> 'convoyage' OR arrivee_cle IS NOT NULL)
);
CREATE INDEX missions_membre_idx ON missions (membre_id);
CREATE INDEX missions_ouvertes_idx ON missions (valide_jusqu) WHERE statut = 'ouverte';

CREATE FUNCTION mission_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE regle text;
BEGIN
  NEW.depart_id := (SELECT id FROM lieux WHERE ext_key = NEW.depart_cle);
  NEW.arrivee_id := CASE WHEN NEW.arrivee_cle IS NULL THEN NULL ELSE (SELECT id FROM lieux WHERE ext_key = NEW.arrivee_cle) END;
  IF NEW.depart_id IS NULL OR (NEW.arrivee_cle IS NOT NULL AND NEW.arrivee_id IS NULL) THEN RAISE EXCEPTION 'lieu_inconnu'; END IF;
  IF NEW.pour_entreprise AND NOT EXISTS (SELECT 1 FROM entreprise_membres WHERE membre_id = NEW.membre_id) THEN RAISE EXCEPTION 'sans_entreprise'; END IF;
  IF TG_OP = 'INSERT' OR NEW.texte IS DISTINCT FROM OLD.texte OR NEW.titre IS DISTINCT FROM OLD.titre THEN
    regle := annonce_controle(NEW.titre || ' ' || NEW.texte);
    IF regle IS NOT NULL THEN RAISE EXCEPTION 'annonce_refusee_%', regle; END IF;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.date_debut < current_date OR NEW.valide_jusqu < current_date THEN RAISE EXCEPTION 'annonce_passee'; END IF;
    IF (SELECT count(*) FROM missions WHERE membre_id = NEW.membre_id AND statut = 'ouverte') >= 20 THEN RAISE EXCEPTION 'quota_missions'; END IF;
    IF (SELECT count(*) FROM missions WHERE membre_id = NEW.membre_id AND cree_le > now() - interval '1 day') >= 10 THEN RAISE EXCEPTION 'quota_annonces_jour'; END IF;
    NEW.cree_le := now(); NEW.statut := 'ouverte';
  ELSIF NEW.statut = 'suspendue' AND OLD.statut <> 'suspendue' AND NOT est_moderateur() THEN
    RAISE EXCEPTION 'statut_reserve';
  ELSIF OLD.statut = 'suspendue' AND NOT est_moderateur() THEN
    RAISE EXCEPTION 'annonce_suspendue';
  END IF;
  NEW.modifie_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER mission_avant BEFORE INSERT OR UPDATE ON missions FOR EACH ROW EXECUTE FUNCTION mission_avant();
REVOKE EXECUTE ON FUNCTION mission_avant() FROM public, anon, authenticated;

ALTER TABLE missions ENABLE ROW LEVEL SECURITY;
CREATE POLICY missions_lire ON missions FOR SELECT TO authenticated USING (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY missions_ajouter ON missions FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY missions_changer ON missions FOR UPDATE TO authenticated USING (membre_id = auth.uid() OR est_moderateur())
  WITH CHECK (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY missions_supprimer ON missions FOR DELETE TO authenticated USING (membre_id = auth.uid());
GRANT SELECT, DELETE ON missions TO authenticated;
GRANT INSERT (membre_id, pour_entreprise, genre, poste, titre, depart_cle, arrivee_cle, date_debut, date_fin, remuneration_min, remuneration_max,
  devise, unite, contrat, diplomes, texte, langue, valide_jusqu) ON missions TO authenticated;
GRANT UPDATE (pour_entreprise, genre, poste, titre, depart_cle, arrivee_cle, date_debut, date_fin, remuneration_min, remuneration_max,
  devise, unite, contrat, diplomes, texte, langue, valide_jusqu, statut) ON missions TO authenticated;
GRANT USAGE ON SEQUENCE missions_id_seq TO authenticated;

-- Lecture publique : missions ouvertes ou pourvues, l'employeur affiché (l'entreprise, ou le pseudo), jamais l'e-mail.
CREATE VIEW missions_publiques AS
  SELECT m.id, m.membre_id, m.genre, m.poste, m.titre, m.depart_cle, d.nom AS depart_nom, d.lat AS depart_lat, d.lon AS depart_lon,
         d.pays AS depart_pays, m.arrivee_cle, r.nom AS arrivee_nom, r.lat AS arrivee_lat, r.lon AS arrivee_lon,
         m.date_debut, m.date_fin, m.remuneration_min, m.remuneration_max, m.devise, m.unite, m.contrat, m.diplomes, m.texte, m.langue,
         m.valide_jusqu, m.statut, m.cree_le, m.modifie_le,
         CASE WHEN m.pour_entreprise THEN e.nom ELSE p.pseudo END AS employeur, m.pour_entreprise AND e.id IS NOT NULL AS entreprise,
         CASE WHEN m.pour_entreprise THEN e.site_web END AS employeur_site
    FROM missions m
    JOIN profils p ON p.id = m.membre_id
    JOIN lieux d ON d.id = m.depart_id
    LEFT JOIN lieux r ON r.id = m.arrivee_id
    LEFT JOIN entreprise_membres em ON em.membre_id = m.membre_id
    LEFT JOIN entreprises e ON e.id = em.entreprise_id
   WHERE m.statut IN ('ouverte', 'pourvue') AND m.valide_jusqu >= current_date - 30;
GRANT SELECT ON missions_publiques TO anon, authenticated;

-- ---- Candidatures (P5, M2) ----
CREATE TABLE candidatures (
  id         bigserial PRIMARY KEY,
  mission_id bigint NOT NULL REFERENCES missions(id) ON DELETE CASCADE,
  membre_id  uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  message    text NOT NULL CHECK (char_length(message) BETWEEN 1 AND 1000),
  statut     text NOT NULL DEFAULT 'envoyee' CHECK (statut IN ('envoyee', 'retenue', 'refusee')),
  cree_le    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (mission_id, membre_id)
);
CREATE INDEX candidatures_membre_idx ON candidatures (membre_id);

-- Le diplôme compte s'il a été lu sur l'appareil (030) et que son mois de fin n'est pas passé.
CREATE FUNCTION diplome_valide(p_membre uuid, p_type text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT coalesce((SELECT e.papiers ? p_type AND coalesce(e.papiers -> p_type ->> 'fin', '9999-12') >= to_char(current_date, 'YYYY-MM')
                   FROM equipiers e WHERE e.membre_id = p_membre), false);
$$;
REVOKE ALL ON FUNCTION diplome_valide(uuid, text) FROM public;

CREATE FUNCTION candidature_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE m missions; regle text; d text;
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF NEW.mission_id <> OLD.mission_id OR NEW.membre_id <> OLD.membre_id OR NEW.message <> OLD.message THEN RAISE EXCEPTION 'statut_reserve'; END IF;
    RETURN NEW;
  END IF;
  SELECT * INTO m FROM missions WHERE id = NEW.mission_id;
  IF m.id IS NULL OR m.statut <> 'ouverte' OR m.valide_jusqu < current_date THEN RAISE EXCEPTION 'annonce_fermee'; END IF;
  IF m.membre_id = NEW.membre_id THEN RAISE EXCEPTION 'soi_meme'; END IF;
  IF NOT membre_verifie(NEW.membre_id) THEN RAISE EXCEPTION 'profil_non_verifie'; END IF;
  FOREACH d IN ARRAY m.diplomes LOOP
    IF NOT diplome_valide(NEW.membre_id, d) THEN RAISE EXCEPTION 'diplome_manquant_%', d; END IF;
  END LOOP;
  regle := annonce_controle(NEW.message);
  IF regle IS NOT NULL THEN RAISE EXCEPTION 'annonce_refusee_%', regle; END IF;
  IF (SELECT count(*) FROM candidatures WHERE membre_id = NEW.membre_id AND cree_le > now() - interval '1 day') >= 20 THEN RAISE EXCEPTION 'quota_candidatures'; END IF;
  NEW.statut := 'envoyee'; NEW.cree_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER candidature_avant BEFORE INSERT OR UPDATE ON candidatures FOR EACH ROW EXECUTE FUNCTION candidature_avant();
REVOKE EXECUTE ON FUNCTION candidature_avant() FROM public, anon, authenticated;

-- L'auteur de la mission est prévenu, sans le texte de la candidature ; la case « messages » de son profil (030) décide.
CREATE FUNCTION candidature_apres() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE m missions; a text; p profils; qui text;
BEGIN
  SELECT * INTO m FROM missions WHERE id = NEW.mission_id;
  SELECT * INTO p FROM profils WHERE id = m.membre_id;
  IF NOT coalesce(p.courriels_messages, true) THEN RETURN NEW; END IF;
  SELECT email INTO a FROM auth.users WHERE id = m.membre_id;
  SELECT pseudo INTO qui FROM profils WHERE id = NEW.membre_id;
  PERFORM envoyer_courriel(a, 'Nouvelle candidature : ' || m.titre,
    'Bonjour ' || p.pseudo || E',\n\n' || qui || ' (profil vérifié) postule à votre mission « ' || m.titre || E' ».\n\nLire la candidature : '
    || reglage('site_url') || '/fr/compte/#annonces'
    || pied_courriel(false, 'Vous recevez cet e-mail parce que vous avez publié une mission sur Portolea.'));
  RETURN NEW;
END $$;
CREATE TRIGGER candidature_apres AFTER INSERT ON candidatures FOR EACH ROW EXECUTE FUNCTION candidature_apres();
REVOKE EXECUTE ON FUNCTION candidature_apres() FROM public, anon, authenticated;

CREATE FUNCTION mission_a_moi(p_mission bigint) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM missions WHERE id = p_mission AND membre_id = auth.uid());
$$;
REVOKE ALL ON FUNCTION mission_a_moi(bigint) FROM public;
GRANT EXECUTE ON FUNCTION mission_a_moi(bigint) TO authenticated;

ALTER TABLE candidatures ENABLE ROW LEVEL SECURITY;
CREATE POLICY candidatures_lire ON candidatures FOR SELECT TO authenticated USING (membre_id = auth.uid() OR mission_a_moi(mission_id));
CREATE POLICY candidatures_ajouter ON candidatures FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY candidatures_trier ON candidatures FOR UPDATE TO authenticated USING (mission_a_moi(mission_id)) WITH CHECK (mission_a_moi(mission_id));
CREATE POLICY candidatures_retirer ON candidatures FOR DELETE TO authenticated USING (membre_id = auth.uid());
GRANT SELECT, DELETE ON candidatures TO authenticated;
GRANT INSERT (mission_id, membre_id, message) ON candidatures TO authenticated;
GRANT UPDATE (statut) ON candidatures TO authenticated;
GRANT USAGE ON SEQUENCE candidatures_id_seq TO authenticated;

-- Les candidatures reçues, avec le profil d'équipier du candidat (le « CV de marin ») : en postulant, il le montre à l'auteur.
-- Vue du propriétaire (le profil d'un autre est fermé par RLS), filtrée par mission_a_moi : l'auteur ne voit que les siennes.
CREATE VIEW candidatures_recues AS
  SELECT c.id, c.mission_id, c.membre_id, c.message, c.statut, c.cree_le, p.pseudo, e.experience, e.milles, e.langues, e.competences,
         (SELECT coalesce(jsonb_agg(k ORDER BY k), '[]') FROM jsonb_object_keys(coalesce(e.papiers, '{}')) k) AS papiers
    FROM candidatures c
    JOIN profils p ON p.id = c.membre_id
    LEFT JOIN equipiers e ON e.membre_id = c.membre_id
   WHERE mission_a_moi(c.mission_id);
REVOKE ALL ON candidatures_recues FROM anon;
GRANT SELECT ON candidatures_recues TO authenticated;

-- Le candidat apprend la décision (sans autre détail) ; l'auteur peut lui écrire, même sans profil d'équipier visible.
CREATE FUNCTION candidature_decision() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE a text; t text; qui text;
BEGIN
  SELECT email INTO a FROM auth.users WHERE id = NEW.membre_id;
  SELECT titre INTO t FROM missions WHERE id = NEW.mission_id;
  SELECT pseudo INTO qui FROM profils WHERE id = NEW.membre_id;
  PERFORM envoyer_courriel(a, CASE WHEN NEW.statut = 'retenue' THEN 'Candidature retenue : ' ELSE 'Candidature non retenue : ' END || t,
    'Bonjour ' || qui || E',\n\n' || CASE WHEN NEW.statut = 'retenue'
      THEN 'Votre candidature à la mission « ' || t || E' » est retenue. L''auteur vous écrit par la messagerie de Portolea : '
      ELSE 'Votre candidature à la mission « ' || t || E' » n''est pas retenue. D''autres missions vous attendent : ' END
    || reglage('site_url') || CASE WHEN NEW.statut = 'retenue' THEN '/fr/compte/#messages' ELSE '/fr/emplois-en-mer/' END
    || pied_courriel(false, 'Vous recevez cet e-mail parce que vous avez postulé à une mission sur Portolea.'));
  RETURN NEW;
END $$;
CREATE TRIGGER candidature_decision AFTER UPDATE OF statut ON candidatures FOR EACH ROW
  WHEN (NEW.statut IS DISTINCT FROM OLD.statut AND NEW.statut IN ('retenue', 'refusee')) EXECUTE FUNCTION candidature_decision();
REVOKE EXECUTE ON FUNCTION candidature_decision() FROM public, anon, authenticated;

CREATE OR REPLACE FUNCTION ecrire_a(p_annonce bigint, p_membre uuid, p_texte text) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE moi uuid := auth.uid(); cible uuid; cid bigint;
BEGIN
  IF moi IS NULL THEN RAISE EXCEPTION 'anonyme'; END IF;
  IF p_annonce IS NOT NULL THEN
    SELECT membre_id INTO cible FROM annonces WHERE id = p_annonce AND statut = 'publiee';
    IF cible IS NULL THEN RAISE EXCEPTION 'annonce_fermee'; END IF;
  ELSE
    SELECT membre_id INTO cible FROM equipiers WHERE membre_id = p_membre AND visible;
    IF cible IS NULL AND EXISTS (SELECT 1 FROM candidatures c JOIN missions m ON m.id = c.mission_id    -- 034 : un candidat à mes missions
                                  WHERE c.membre_id = p_membre AND m.membre_id = moi) THEN cible := p_membre; END IF;
    IF cible IS NULL THEN RAISE EXCEPTION 'membre_inconnu'; END IF;
  END IF;
  IF cible = moi THEN RAISE EXCEPTION 'soi_meme'; END IF;
  IF NOT membre_verifie(moi) THEN RAISE EXCEPTION 'profil_non_verifie'; END IF;
  SELECT id INTO cid FROM conversations
   WHERE least(de_id, a_id) = least(moi, cible) AND greatest(de_id, a_id) = greatest(moi, cible) AND coalesce(annonce_id, 0) = coalesce(p_annonce, 0);
  IF cid IS NULL THEN
    IF (SELECT count(*) FROM conversations WHERE de_id = moi AND cree_le > now() - interval '1 day') >= 20 THEN
      RAISE EXCEPTION 'quota_conversations';
    END IF;
    INSERT INTO conversations (annonce_id, de_id, a_id) VALUES (p_annonce, moi, cible) RETURNING id INTO cid;
  END IF;
  INSERT INTO messages (conversation_id, auteur_id, texte) VALUES (cid, moi, p_texte);
  RETURN cid;
END $$;

ALTER TABLE signalements DROP CONSTRAINT signalements_objet_check;
ALTER TABLE signalements ADD CONSTRAINT signalements_objet_check
  CHECK (objet IN ('avis', 'photo', 'lieu', 'suggestion', 'annonce', 'equipier', 'avis_equipage', 'message', 'mission'));

-- Export des données (RGPD art. 20) : 031 plus les missions et les candidatures.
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
    'alertes', (SELECT coalesce(jsonb_agg(to_jsonb(t) - 'membre_id'), '[]') FROM alertes_trajets t WHERE t.membre_id = auth.uid()),
    'missions', (SELECT coalesce(jsonb_agg(to_jsonb(m) - 'membre_id' - 'depart_id' - 'arrivee_id'), '[]') FROM missions m
                 WHERE m.membre_id = auth.uid()),
    'candidatures', (SELECT coalesce(jsonb_agg(to_jsonb(c) - 'membre_id'), '[]') FROM candidatures c WHERE c.membre_id = auth.uid()));
$$;

NOTIFY pgrst, 'reload schema';

COMMIT;
