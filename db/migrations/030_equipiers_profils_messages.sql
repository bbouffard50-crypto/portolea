-- 030 — Bourse aux équipiers, lot 3 (D120, docs/BOURSE-EQUIPIERS.md § 2, parcours A3, A5, P2) : profil d'équipier, papiers
-- et diplômes « lus sur l'appareil », messagerie entre profils vérifiés, avis croisés en double aveugle. Après 029_annonces.sql.
-- Papiers (D099, § 7 Q3) : le document est lu sur le téléphone du membre (bande MRZ, texte d'un diplôme) et jamais envoyé ;
-- la base ne garde que le type, la date de lecture (posée par la base, jamais par le navigateur) et le mois de fin de validité.
-- C'est le téléphone du membre qui le déclare : la page dit « lu sur l'appareil le … », jamais « vérifié par Portolea ».
-- Messagerie : écrire exige une pièce d'identité lue sur l'appareil et encore valide (« profil vérifié ») ; un membre non
-- vérifié reçoit le premier message, et fait lire sa pièce pour répondre. Numéros et e-mails restent cachés tant que les
-- membres ne les échangent pas eux-mêmes. Un e-mail prévient
-- le destinataire (sans le texte du message), au plus un par conversation tant qu'il n'a pas lu.
-- Avis croisés : entre deux membres qui se sont écrit au sujet d'une annonce, une fois le voyage commencé et jusqu'à 30 jours
-- après sa fin ; chaque avis reste caché jusqu'à ce que l'autre ait écrit le sien, ou 14 jours (double aveugle).
-- Tester avec db/essais/030_pglite.mjs. Tout ou rien.
BEGIN;

-- ---- Profil d'équipier : une ligne par membre, publique quand visible = true ----
-- Papiers lus : {type: {lu_le: 'AAAA-MM-JJ', fin: 'AAAA-MM' ou absent}} ; types fixes, rien d'autre (ni numéro, ni nom).
CREATE FUNCTION papiers_lus_valides(v jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT jsonb_typeof(v) = 'object'
     AND NOT EXISTS (SELECT 1 FROM jsonb_each(v) e
                      WHERE e.key NOT IN ('identite', 'permis_cotier', 'permis_hauturier', 'crr', 'stcw', 'yachtmaster', 'premiers_secours', 'plongee')
                         OR jsonb_typeof(e.value) <> 'object'
                         OR EXISTS (SELECT 1 FROM jsonb_object_keys(e.value) k WHERE k NOT IN ('lu_le', 'fin'))
                         OR coalesce(e.value ->> 'lu_le', '') !~ '^\d{4}-\d{2}-\d{2}$'
                         OR (e.value ? 'fin' AND coalesce(e.value ->> 'fin', '') !~ '^\d{4}-(0[1-9]|1[0-2])$'));
$$;

CREATE TABLE equipiers (
  membre_id    uuid PRIMARY KEY REFERENCES profils(id) ON DELETE CASCADE,
  visible      boolean NOT NULL DEFAULT false,
  presentation text NOT NULL DEFAULT '' CHECK (char_length(presentation) <= 1000),
  experience   text NOT NULL DEFAULT 'aucune' CHECK (experience IN ('aucune', 'navigue', 'quarts', 'confirme')),
  milles       integer CHECK (milles BETWEEN 0 AND 500000),               -- déclarés par le membre
  langues      text[] NOT NULL DEFAULT '{}' CHECK (cardinality(langues) <= 8 AND array_to_string(langues, ',') ~ '^([a-z]{2}(,[a-z]{2})*)?$'),
  competences  text[] NOT NULL DEFAULT '{}' CHECK (competences <@ ARRAY['cuisine', 'mecanique', 'electricite', 'voilerie', 'navigation',
                 'meteo', 'premiers_secours', 'plongee', 'peche', 'photo', 'enfants', 'regate']::text[]),
  zones        text NOT NULL DEFAULT '' CHECK (char_length(zones) <= 200),    -- « Antilles, Méditerranée », en clair
  disponible   text NOT NULL DEFAULT '' CHECK (char_length(disponible) <= 200),
  papiers      jsonb NOT NULL DEFAULT '{}' CHECK (papiers_lus_valides(papiers)),
  cree_le      timestamptz NOT NULL DEFAULT now(),
  modifie_le   timestamptz NOT NULL DEFAULT now()
);

-- Profil vérifié : pièce d'identité lue sur l'appareil, et pas encore expirée.
CREATE FUNCTION membre_verifie(p uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM equipiers e WHERE e.membre_id = p AND e.papiers ? 'identite'
                  AND coalesce(e.papiers -> 'identite' ->> 'fin', '9999-12') >= to_char(current_date, 'YYYY-MM'));
$$;
REVOKE ALL ON FUNCTION membre_verifie(uuid) FROM public;
GRANT EXECUTE ON FUNCTION membre_verifie(uuid) TO anon, authenticated;   -- appelée par les vues publiques

-- La date de lecture est celle du serveur : un papier ajouté ou relu prend la date du jour, un papier inchangé garde la sienne.
CREATE FUNCTION equipier_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE k text; v jsonb; anciens jsonb := CASE WHEN TG_OP = 'UPDATE' THEN OLD.papiers ELSE '{}' END; dates jsonb := '{}';
BEGIN
  FOR k, v IN SELECT * FROM jsonb_each(NEW.papiers) LOOP
    IF anciens ? k AND (anciens -> k) - 'lu_le' = v - 'lu_le' THEN
      dates := dates || jsonb_build_object(k, anciens -> k);
    ELSE
      dates := dates || jsonb_build_object(k, (v - 'lu_le') || jsonb_build_object('lu_le', to_char(current_date, 'YYYY-MM-DD')));
    END IF;
  END LOOP;
  NEW.papiers := dates;
  IF annonce_controle(NEW.presentation || ' ' || NEW.zones || ' ' || NEW.disponible) = 'numero' THEN
    RAISE EXCEPTION 'annonce_refusee_numero';
  END IF;
  IF TG_OP = 'INSERT' THEN NEW.cree_le := now(); END IF;
  NEW.modifie_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER equipier_avant BEFORE INSERT OR UPDATE ON equipiers FOR EACH ROW EXECUTE FUNCTION equipier_avant();
REVOKE EXECUTE ON FUNCTION equipier_avant() FROM public, anon, authenticated;

ALTER TABLE equipiers ENABLE ROW LEVEL SECURITY;
CREATE POLICY equipiers_lire ON equipiers FOR SELECT TO authenticated USING (membre_id = auth.uid());
CREATE POLICY equipiers_ajouter ON equipiers FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY equipiers_modifier ON equipiers FOR UPDATE TO authenticated USING (membre_id = auth.uid()) WITH CHECK (membre_id = auth.uid());
CREATE POLICY equipiers_supprimer ON equipiers FOR DELETE TO authenticated USING (membre_id = auth.uid());
GRANT SELECT, DELETE ON equipiers TO authenticated;
GRANT INSERT (membre_id, visible, presentation, experience, milles, langues, competences, zones, disponible, papiers) ON equipiers TO authenticated;
GRANT UPDATE (visible, presentation, experience, milles, langues, competences, zones, disponible, papiers) ON equipiers TO authenticated;

-- ---- Messagerie : une conversation par paire de membres et par annonce (ou sans annonce) ----
CREATE TABLE conversations (
  id         bigserial PRIMARY KEY,
  annonce_id bigint REFERENCES annonces(id) ON DELETE SET NULL,
  de_id      uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,    -- qui a écrit le premier
  a_id       uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  cree_le    timestamptz NOT NULL DEFAULT now(),
  dernier_le timestamptz NOT NULL DEFAULT now(),
  CHECK (de_id <> a_id)
);
CREATE UNIQUE INDEX conversations_paire_idx ON conversations (least(de_id, a_id), greatest(de_id, a_id), coalesce(annonce_id, 0));
CREATE INDEX conversations_a_idx ON conversations (a_id);
CREATE INDEX conversations_de_idx ON conversations (de_id);

CREATE TABLE messages (
  id              bigserial PRIMARY KEY,
  conversation_id bigint NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
  auteur_id       uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  texte           text NOT NULL CHECK (char_length(btrim(texte)) BETWEEN 1 AND 2000),
  cree_le         timestamptz NOT NULL DEFAULT now(),
  lu_le           timestamptz
);
CREATE INDEX messages_conversation_idx ON messages (conversation_id, cree_le);

CREATE FUNCTION participe(c bigint) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM conversations WHERE id = c AND auth.uid() IN (de_id, a_id));
$$;
REVOKE ALL ON FUNCTION participe(bigint) FROM public;
GRANT EXECUTE ON FUNCTION participe(bigint) TO authenticated;

-- Écrire : profil vérifié, quota contre le démarchage ; e-mail au destinataire qui a tout lu.
CREATE FUNCTION message_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE c conversations;
BEGIN
  SELECT * INTO c FROM conversations WHERE id = NEW.conversation_id;
  IF NOT FOUND OR NEW.auteur_id NOT IN (c.de_id, c.a_id) THEN RAISE EXCEPTION 'conversation_inconnue'; END IF;
  IF NOT membre_verifie(NEW.auteur_id) THEN RAISE EXCEPTION 'profil_non_verifie'; END IF;
  IF (SELECT count(*) FROM messages WHERE auteur_id = NEW.auteur_id AND cree_le > now() - interval '1 day') >= 200 THEN
    RAISE EXCEPTION 'quota_messages';
  END IF;
  NEW.cree_le := now();
  NEW.lu_le := NULL;
  RETURN NEW;
END $$;
CREATE TRIGGER message_avant BEFORE INSERT ON messages FOR EACH ROW EXECUTE FUNCTION message_avant();
REVOKE EXECUTE ON FUNCTION message_avant() FROM public, anon, authenticated;

ALTER TABLE profils ADD COLUMN courriels_messages boolean NOT NULL DEFAULT true;   -- « Me prévenir d'un nouveau message » (Profil)
GRANT UPDATE (courriels_messages) ON profils TO authenticated;

CREATE FUNCTION message_apres() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE c conversations; dest uuid; p profils; a text; auteur text; en boolean; lien text;
BEGIN
  SELECT * INTO c FROM conversations WHERE id = NEW.conversation_id;
  UPDATE conversations SET dernier_le = NEW.cree_le WHERE id = c.id;
  dest := CASE WHEN NEW.auteur_id = c.de_id THEN c.a_id ELSE c.de_id END;
  -- Un seul e-mail tant que le destinataire n'a pas lu : pas d'autre message non lu de cet auteur dans cette conversation.
  IF EXISTS (SELECT 1 FROM messages WHERE conversation_id = c.id AND auteur_id = NEW.auteur_id AND lu_le IS NULL AND id <> NEW.id) THEN
    RETURN NEW;
  END IF;
  SELECT * INTO p FROM profils WHERE id = dest;
  IF NOT FOUND OR NOT p.courriels_messages THEN RETURN NEW; END IF;
  SELECT email INTO a FROM auth.users WHERE id = dest;
  IF a IS NULL THEN RETURN NEW; END IF;
  SELECT pseudo INTO auteur FROM profils WHERE id = NEW.auteur_id;
  en := p.langue <> 'fr';
  lien := reglage('site_url') || '/' || CASE WHEN p.langue IN ('fr', 'en', 'de', 'es', 'pl', 'it') THEN p.langue ELSE 'fr' END || '/compte/#messages';
  PERFORM envoyer_courriel(a,
    CASE WHEN en THEN auteur || ' wrote to you on Portolea' ELSE auteur || ' vous a écrit sur Portolea' END,
    CASE WHEN en THEN 'Hello ' || p.pseudo || E',\n\n' || auteur || ' sent you a message on the Portolea crew exchange. Read it and reply: ' || lien
         ELSE 'Bonjour ' || p.pseudo || E',\n\n' || auteur || ' vous a envoyé un message sur la bourse aux équipiers de Portolea. Lisez-le et répondez : ' || lien END
    || pied_courriel(en, CASE WHEN en THEN 'You receive this e-mail because a member wrote to you; we never copy the message itself.'
                         ELSE 'Vous recevez cet e-mail parce qu''un membre vous a écrit ; nous ne recopions jamais le message lui-même.' END));
  RETURN NEW;
END $$;
CREATE TRIGGER message_apres AFTER INSERT ON messages FOR EACH ROW EXECUTE FUNCTION message_apres();
REVOKE EXECUTE ON FUNCTION message_apres() FROM public, anon, authenticated;

ALTER TABLE conversations ENABLE ROW LEVEL SECURITY;
ALTER TABLE messages ENABLE ROW LEVEL SECURITY;
CREATE POLICY conversations_lire ON conversations FOR SELECT TO authenticated USING (auth.uid() IN (de_id, a_id) OR est_moderateur());
-- Le modérateur ne lit que la conversation signalée par l'un de ses deux membres.
CREATE FUNCTION conversation_signalee(c bigint) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM signalements s JOIN conversations v ON v.id = c
                  WHERE s.objet = 'message' AND s.objet_id = c::text AND s.membre_id IN (v.de_id, v.a_id));
$$;
REVOKE ALL ON FUNCTION conversation_signalee(bigint) FROM public;
GRANT EXECUTE ON FUNCTION conversation_signalee(bigint) TO authenticated;
CREATE POLICY messages_lire ON messages FOR SELECT TO authenticated
  USING (participe(conversation_id) OR (est_moderateur() AND conversation_signalee(conversation_id)));
CREATE POLICY messages_ecrire ON messages FOR INSERT TO authenticated WITH CHECK (auteur_id = auth.uid() AND participe(conversation_id));
-- Marquer lu : le destinataire seulement (la colonne lu_le, rien d'autre).
CREATE POLICY messages_lus ON messages FOR UPDATE TO authenticated USING (participe(conversation_id) AND auteur_id <> auth.uid())
  WITH CHECK (participe(conversation_id) AND auteur_id <> auth.uid());
GRANT SELECT ON conversations, messages TO authenticated;
GRANT INSERT (conversation_id, auteur_id, texte) ON messages TO authenticated;
GRANT UPDATE (lu_le) ON messages TO authenticated;
GRANT USAGE ON SEQUENCE messages_id_seq TO authenticated;

-- Premier message : au sujet d'une annonce (à son auteur) ou d'un profil d'équipier visible. Vingt nouvelles conversations
-- par jour au plus. Rend la conversation (existante ou créée).
CREATE FUNCTION ecrire_a(p_annonce bigint, p_membre uuid, p_texte text) RETURNS bigint
LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE moi uuid := auth.uid(); cible uuid; cid bigint;
BEGIN
  IF moi IS NULL THEN RAISE EXCEPTION 'anonyme'; END IF;
  IF p_annonce IS NOT NULL THEN
    SELECT membre_id INTO cible FROM annonces WHERE id = p_annonce AND statut = 'publiee';
    IF cible IS NULL THEN RAISE EXCEPTION 'annonce_fermee'; END IF;
  ELSE
    SELECT membre_id INTO cible FROM equipiers WHERE membre_id = p_membre AND visible;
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
REVOKE ALL ON FUNCTION ecrire_a(bigint, uuid, text) FROM public;
GRANT EXECUTE ON FUNCTION ecrire_a(bigint, uuid, text) TO authenticated;

-- Mes conversations : l'autre membre (pseudo, vérifié), l'annonce, le dernier message et le nombre de non-lus.
CREATE VIEW mes_conversations WITH (security_invoker = true) AS
  SELECT c.id, c.annonce_id, c.cree_le, c.dernier_le,
         CASE WHEN c.de_id = auth.uid() THEN c.a_id ELSE c.de_id END AS autre_id,
         (SELECT pseudo FROM membres_publics WHERE id = CASE WHEN c.de_id = auth.uid() THEN c.a_id ELSE c.de_id END) AS autre,
         membre_verifie(CASE WHEN c.de_id = auth.uid() THEN c.a_id ELSE c.de_id END) AS autre_verifie,
         (SELECT texte FROM messages m WHERE m.conversation_id = c.id ORDER BY m.cree_le DESC, m.id DESC LIMIT 1) AS dernier,
         (SELECT count(*) FROM messages m WHERE m.conversation_id = c.id AND m.auteur_id <> auth.uid() AND m.lu_le IS NULL) AS non_lus
    FROM conversations c
   WHERE auth.uid() IN (c.de_id, c.a_id);
GRANT SELECT ON mes_conversations TO authenticated;

-- ---- Avis croisés en double aveugle (A5) ----
-- Critères notés de 1 à 5 : fiabilité, ambiance, compétence, sécurité, partage des tâches et des frais.
CREATE FUNCTION criteres_equipage_valides(c jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT jsonb_typeof(c) = 'object'
     AND NOT EXISTS (SELECT 1 FROM jsonb_each(c) e WHERE e.key NOT IN ('fiabilite', 'ambiance', 'competence', 'securite', 'partage')
                        OR jsonb_typeof(e.value) <> 'number' OR (e.value)::text !~ '^[1-5]$');
$$;
CREATE TABLE avis_equipage (
  id         bigserial PRIMARY KEY,
  annonce_id bigint NOT NULL REFERENCES annonces(id) ON DELETE CASCADE,
  auteur_id  uuid REFERENCES profils(id) ON DELETE SET NULL,          -- « membre supprimé », comme les avis de lieux
  cible_id   uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  role       text NOT NULL CHECK (role IN ('skipper', 'equipier')),     -- le rôle de la personne notée
  note       smallint NOT NULL CHECK (note BETWEEN 1 AND 5),
  criteres   jsonb NOT NULL DEFAULT '{}' CHECK (criteres_equipage_valides(criteres)),
  texte      text NOT NULL DEFAULT '' CHECK (char_length(texte) <= 1000),
  milles     integer CHECK (milles BETWEEN 0 AND 10000),                -- les milles faits ensemble, confirmés par l'autre
  cree_le    timestamptz NOT NULL DEFAULT now(),
  UNIQUE (annonce_id, auteur_id, cible_id)
);
CREATE INDEX avis_equipage_cible_idx ON avis_equipage (cible_id);

CREATE FUNCTION avis_equipage_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE a annonces;
BEGIN
  SELECT * INTO a FROM annonces WHERE id = NEW.annonce_id;
  IF NOT FOUND THEN RAISE EXCEPTION 'annonce_inconnue'; END IF;
  -- Ils se sont écrit au sujet de cette annonce, et chacun a répondu au moins une fois.
  IF NOT EXISTS (SELECT 1 FROM conversations c WHERE c.annonce_id = NEW.annonce_id
                   AND least(c.de_id, c.a_id) = least(NEW.auteur_id, NEW.cible_id) AND greatest(c.de_id, c.a_id) = greatest(NEW.auteur_id, NEW.cible_id)
                   AND EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.id AND m.auteur_id = c.de_id)
                   AND EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.id AND m.auteur_id = c.a_id)) THEN
    RAISE EXCEPTION 'pas_de_voyage_commun';
  END IF;
  IF current_date < a.date_debut THEN RAISE EXCEPTION 'voyage_pas_commence'; END IF;
  IF current_date > a.date_fin + 30 THEN RAISE EXCEPTION 'avis_trop_tard'; END IF;
  -- Le rôle découle de l'annonce : son auteur est le skipper d'une annonce « equipiers », l'équipier d'une « embarquement ».
  NEW.role := CASE WHEN (NEW.cible_id = a.membre_id) = (a.sens = 'equipiers') THEN 'skipper' ELSE 'equipier' END;
  IF annonce_controle(NEW.texte) IS NOT NULL THEN RAISE EXCEPTION 'annonce_refusee_%', annonce_controle(NEW.texte); END IF;
  NEW.cree_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER avis_equipage_avant BEFORE INSERT ON avis_equipage FOR EACH ROW EXECUTE FUNCTION avis_equipage_avant();
REVOKE EXECUTE ON FUNCTION avis_equipage_avant() FROM public, anon, authenticated;

ALTER TABLE avis_equipage ENABLE ROW LEVEL SECURITY;
-- Son propre avis seulement : celui qu'on reçoit passe par la vue publique, une fois levé le double aveugle.
CREATE POLICY avis_equipage_lire ON avis_equipage FOR SELECT TO authenticated USING (auteur_id = auth.uid() OR est_moderateur());
CREATE POLICY avis_equipage_ecrire ON avis_equipage FOR INSERT TO authenticated WITH CHECK (auteur_id = auth.uid() AND cible_id <> auth.uid());
CREATE POLICY avis_equipage_retirer ON avis_equipage FOR DELETE TO authenticated USING (auteur_id = auth.uid() OR est_moderateur());
GRANT SELECT, DELETE ON avis_equipage TO authenticated;
GRANT INSERT (annonce_id, auteur_id, cible_id, note, criteres, texte, milles) ON avis_equipage TO authenticated;
GRANT USAGE ON SEQUENCE avis_equipage_id_seq TO authenticated;

-- Visible quand l'autre a écrit le sien sur le même voyage, ou 14 jours après.
CREATE VIEW avis_equipage_publics AS
  SELECT v.id, v.cible_id, v.role, v.note, v.criteres, v.texte, v.milles, v.cree_le,
         coalesce(p.pseudo, 'membre supprimé') AS auteur, a.date_debut AS voyage_le, d.nom AS depart_nom, r.nom AS arrivee_nom
    FROM avis_equipage v
    JOIN annonces a ON a.id = v.annonce_id
    JOIN lieux d ON d.id = a.depart_id
    JOIN lieux r ON r.id = a.arrivee_id
    LEFT JOIN profils p ON p.id = v.auteur_id
   WHERE v.cree_le < now() - interval '14 days'
      OR EXISTS (SELECT 1 FROM avis_equipage w WHERE w.annonce_id = v.annonce_id AND w.auteur_id = v.cible_id AND w.cible_id = v.auteur_id);
GRANT SELECT ON avis_equipage_publics TO anon, authenticated;

-- Avis signalé (DSA), comme le reste ; message signalé : le modérateur lit la conversation signalée seulement.
ALTER TABLE signalements DROP CONSTRAINT signalements_objet_check;
ALTER TABLE signalements ADD CONSTRAINT signalements_objet_check
  CHECK (objet IN ('avis', 'photo', 'lieu', 'suggestion', 'annonce', 'equipier', 'avis_equipage', 'message'));

-- ---- Profils publics : visibles par choix du membre ; papiers lus (type, date, fin), avis croisés publiés, milles ----
CREATE VIEW equipiers_publics AS
  SELECT e.membre_id, p.pseudo, p.cree_le AS membre_depuis, e.presentation, e.experience, e.milles, e.langues, e.competences,
         e.zones, e.disponible, e.papiers, e.modifie_le,
         membre_verifie(e.membre_id) AS verifie,
         (SELECT count(*) FROM avis_equipage_publics v WHERE v.cible_id = e.membre_id) AS avis,
         (SELECT round(avg(v.note), 1) FROM avis_equipage_publics v WHERE v.cible_id = e.membre_id) AS note,
         (SELECT sum(v.milles) FROM avis_equipage_publics v WHERE v.cible_id = e.membre_id) AS milles_confirmes
    FROM equipiers e JOIN profils p ON p.id = e.membre_id
   WHERE e.visible;
GRANT SELECT ON equipiers_publics TO anon, authenticated;

-- L'auteur d'une annonce : vérifié ou non, et ses avis croisés, même sans profil d'équipier visible.
CREATE FUNCTION auteur_bourse(p uuid) RETURNS jsonb LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT jsonb_build_object('verifie', membre_verifie(p),
           'papiers', (SELECT jsonb_object_agg(k, v -> 'lu_le') FROM equipiers e, jsonb_each(e.papiers) AS x(k, v) WHERE e.membre_id = p),
           'profil', EXISTS (SELECT 1 FROM equipiers WHERE membre_id = p AND visible),
           'avis', (SELECT count(*) FROM avis_equipage_publics WHERE cible_id = p),
           'note', (SELECT round(avg(note), 1) FROM avis_equipage_publics WHERE cible_id = p));
$$;
REVOKE ALL ON FUNCTION auteur_bourse(uuid) FROM public;
GRANT EXECUTE ON FUNCTION auteur_bourse(uuid) TO anon, authenticated;

-- Export des données (RGPD art. 20) : 029 plus le profil d'équipier, les messages écrits et les avis croisés écrits.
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
                      WHERE v.auteur_id = auth.uid()));
$$;

NOTIFY pgrst, 'reload schema';

COMMIT;
