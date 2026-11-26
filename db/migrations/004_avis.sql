-- 004 — Avis, photos, suggestions de lieux, signalements (D042, docs/AVIS.md §3). Après 002_comptes.sql.
-- À exécuter une fois dans l'éditeur SQL de Supabase, puis db/seeds/valeurs_permises.sql (valeurs des critères, généré depuis
-- site/referentiel.py). Tout ou rien : en cas d'erreur, rien n'est créé.
-- Le lieu est désigné par son ext_key (place.ext_key), comme dans lieux_sauvegardes : la table place arrivera plus tard dans ce projet.
BEGIN;

CREATE TYPE contribution_statut AS ENUM ('en_relecture', 'publie', 'refuse', 'retire');
CREATE TYPE suggestion_genre AS ENUM ('ajout', 'modification', 'erreur');

-- Valeurs permises des champs structurés (critères, conditions, faits, services) : les clés de site/referentiel.py.
-- Chargée par db/seeds/valeurs_permises.sql ; valeur '*' = nombre positif libre (profondeur, montant).
CREATE TABLE valeurs_permises (
  bloc   text NOT NULL CHECK (bloc IN ('criteres', 'conditions', 'faits', 'services')),
  champ  text NOT NULL,
  valeur text NOT NULL,
  PRIMARY KEY (bloc, champ, valeur)
);
GRANT SELECT ON valeurs_permises TO anon, authenticated;

-- Mots qui envoient un texte en relecture même venant d'un contributeur de confiance (remplie par les modérateurs, jamais lue par le public).
CREATE TABLE mots_signales (mot text PRIMARY KEY);

CREATE TABLE avis (
  id          bigserial PRIMARY KEY,
  membre_id   uuid REFERENCES profils(id) ON DELETE SET NULL,     -- NULL : « membre supprimé »
  ext_key     text NOT NULL,
  note        smallint NOT NULL CHECK (note BETWEEN 1 AND 5),
  texte       text CHECK (char_length(texte) <= 2000),            -- NULL : simple note
  langue      char(2) NOT NULL,                                    -- langue d'origine ; traductions dans avis_traductions
  visite      date NOT NULL,                                       -- 1er jour du mois du séjour
  conditions  jsonb NOT NULL DEFAULT '{}',                         -- {vent_de, force, houle}
  criteres    jsonb NOT NULL DEFAULT '{}',                         -- {roulis: 'leger', …} clés de referentiel.CRITERES
  faits       jsonb NOT NULL DEFAULT '{}',                         -- {amarrage, fond: [...], profondeur_m, prix_montant, …}
  services    text[] NOT NULL DEFAULT '{}',                        -- services « Autour » vus sur place
  bateau      jsonb,                                               -- copie du profil au moment de l'avis
  statut      contribution_statut NOT NULL DEFAULT 'en_relecture',
  motif_refus text,
  modere_par  uuid REFERENCES profils(id) ON DELETE SET NULL,
  modere_le   timestamptz,
  cree_le     timestamptz NOT NULL DEFAULT now(),
  modifie_le  timestamptz NOT NULL DEFAULT now(),
  UNIQUE (membre_id, ext_key)                                      -- un avis par membre et par lieu
);
CREATE INDEX avis_lieu_idx ON avis (ext_key, statut, cree_le DESC);
CREATE INDEX avis_statut_idx ON avis (statut, cree_le);

-- Cache des traductions (CLAUDE.md §3.7) : écrit par le traitement serveur seulement (clé de service), jamais par un membre.
CREATE TABLE avis_traductions (
  avis_id     bigint NOT NULL REFERENCES avis(id) ON DELETE CASCADE,
  langue      char(2) NOT NULL,
  texte       text NOT NULL,
  moteur      text NOT NULL,                                       -- 'deepl', 'haiku'…
  hash_source text NOT NULL,                                       -- hash du texte d'origine traduit
  cree_le     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (avis_id, langue)
);

CREATE TABLE photos (
  id          bigserial PRIMARY KEY,
  membre_id   uuid REFERENCES profils(id) ON DELETE SET NULL,
  ext_key     text NOT NULL,
  avis_id     bigint REFERENCES avis(id) ON DELETE SET NULL,
  chemin      text NOT NULL UNIQUE,                                -- objet du bucket « photos » : <uid>/<nom>.webp
  largeur     smallint NOT NULL CHECK (largeur BETWEEN 400 AND 2000),
  hauteur     smallint NOT NULL CHECK (hauteur BETWEEN 400 AND 2000),
  legende     text CHECK (char_length(legende) <= 200),
  credit      text NOT NULL,                                       -- pseudo au moment de l'envoi (reste après suppression du compte)
  statut      contribution_statut NOT NULL DEFAULT 'en_relecture',
  motif_refus text,
  modere_par  uuid REFERENCES profils(id) ON DELETE SET NULL,
  modere_le   timestamptz,
  cree_le     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX photos_lieu_idx ON photos (ext_key, statut);
CREATE INDEX photos_statut_idx ON photos (statut, cree_le);

-- Lieu proposé (ajout), correction d'une fiche (modification) ou erreur signalée sur une fiche (erreur). Toujours relu par un humain.
CREATE TABLE suggestions (
  id             bigserial PRIMARY KEY,
  membre_id      uuid REFERENCES profils(id) ON DELETE SET NULL,
  genre          suggestion_genre NOT NULL,
  ext_key        text,                                             -- lieu visé ; NULL pour un ajout
  type_lieu      text CHECK (type_lieu IN ('mouillage', 'port_marina', 'plongee_spot', 'plongee_ecole', 'hebergement', 'restauration', 'reparation', 'poi')),
                                                                   -- types de place_type (001, pas encore dans ce projet) ; ajout : les trois du MVP
  nom            text CHECK (char_length(nom) BETWEEN 3 AND 80),
  lat            double precision CHECK (lat BETWEEN -90 AND 90),
  lon            double precision CHECK (lon BETWEEN -180 AND 180),
  zone_ext_key   text,                                             -- île ou pays proposé (zone.ext_key)
  contenu        jsonb NOT NULL DEFAULT '{}',                      -- {criteres, conditions, faits, services, port, modification}
  texte          text CHECK (char_length(texte) <= 1000),
  statut         contribution_statut NOT NULL DEFAULT 'en_relecture',
  motif_refus    text,
  modere_par     uuid REFERENCES profils(id) ON DELETE SET NULL,
  modere_le      timestamptz,
  place_ext_key  text,                                             -- fiche créée ou corrigée à l'acceptation
  cree_le        timestamptz NOT NULL DEFAULT now(),
  CHECK ((genre = 'ajout') = (ext_key IS NULL)),
  CHECK (genre <> 'ajout' OR (nom IS NOT NULL AND lat IS NOT NULL AND lon IS NOT NULL AND type_lieu IS NOT NULL))
);
CREATE INDEX suggestions_statut_idx ON suggestions (statut, cree_le);

-- Signalement (DSA, notice & action) : ouvert aux visiteurs avec une adresse e-mail, aux membres sans.
CREATE TABLE signalements (
  id         bigserial PRIMARY KEY,
  objet      text NOT NULL CHECK (objet IN ('avis', 'photo', 'lieu', 'suggestion')),
  objet_id   text NOT NULL,                                        -- id de l'avis ou de la photo, ext_key du lieu
  motif      text NOT NULL CHECK (motif IN ('illegal', 'injurieux', 'publicite', 'donnees_personnelles', 'faux', 'droit_auteur', 'autre')),
  texte      text CHECK (char_length(texte) <= 1000),
  membre_id  uuid REFERENCES profils(id) ON DELETE SET NULL,
  email      text,                                                 -- visiteur seulement, pour la réponse exigée par le DSA
  statut     text NOT NULL DEFAULT 'a_traiter' CHECK (statut IN ('a_traiter', 'traite', 'rejete')),
  reponse    text,
  modere_par uuid REFERENCES profils(id) ON DELETE SET NULL,
  modere_le  timestamptz,
  cree_le    timestamptz NOT NULL DEFAULT now(),
  CHECK (membre_id IS NOT NULL OR email ~ '^[^\s@]+@[^\s@]+\.[^\s@]+$')
);
CREATE INDEX signalements_statut_idx ON signalements (statut, cree_le);

-- ---------------------------------------------------------------------------------------------------------------------
-- Fonctions
-- ---------------------------------------------------------------------------------------------------------------------
CREATE FUNCTION mon_role() RETURNS text LANGUAGE sql STABLE AS $$
  SELECT role FROM profils WHERE id = auth.uid();
$$;
-- Modérateur : rôle du profil, ou la clé de service (admin local, docs/AVIS.md §6 ; auth.uid() est alors NULL).
CREATE FUNCTION est_moderateur() RETURNS boolean LANGUAGE sql STABLE AS $$
  SELECT coalesce(mon_role() IN ('moderateur', 'editeur', 'admin'), false)
      OR coalesce(current_setting('request.jwt.claims', true)::jsonb ->> 'role', '') = 'service_role';
$$;

-- Vrai si un texte peut paraître sans relecture : ni lien, ni e-mail, ni téléphone, ni mot signalé. NULL (simple note) : vrai.
CREATE FUNCTION filtre_automatique(p_texte text) RETURNS boolean
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT p_texte IS NULL OR (
    p_texte !~* '(https?://|www\.|\.(com|fr|net|org|io)(/|\s|$))'
    AND p_texte !~ '[^\s@]+@[^\s@]+\.[^\s@]+'
    AND p_texte !~ '\+?\d[\d .\-]{8,}\d'
    AND NOT EXISTS (SELECT 1 FROM mots_signales m WHERE p_texte ~* ('\m' || m.mot || '\M')));
$$;
REVOKE ALL ON FUNCTION filtre_automatique(text) FROM public;
GRANT EXECUTE ON FUNCTION filtre_automatique(text) TO authenticated;

-- Chaque clé d'un objet JSON doit être un champ du bloc, chaque valeur (texte ou liste de textes) une valeur permise ;
-- un champ '*' accepte un nombre positif. Lève une exception sinon : le message nomme le champ.
CREATE FUNCTION verifier_valeurs(p_bloc text, p_donnees jsonb) RETURNS void LANGUAGE plpgsql STABLE AS $$
DECLARE cle text; val jsonb; el jsonb;
BEGIN
  IF p_donnees IS NULL OR jsonb_typeof(p_donnees) <> 'object' THEN
    RAISE EXCEPTION 'valeurs_invalides: % doit être un objet', p_bloc;
  END IF;
  FOR cle, val IN SELECT * FROM jsonb_each(p_donnees) LOOP
    IF NOT EXISTS (SELECT 1 FROM valeurs_permises WHERE bloc = p_bloc AND champ = cle) THEN
      RAISE EXCEPTION 'champ_inconnu: %.%', p_bloc, cle;
    END IF;
    IF jsonb_typeof(val) = 'number' THEN
      IF (val #>> '{}')::numeric < 0
         OR NOT EXISTS (SELECT 1 FROM valeurs_permises WHERE bloc = p_bloc AND champ = cle AND valeur = '*') THEN
        RAISE EXCEPTION 'valeur_invalide: %.%', p_bloc, cle;
      END IF;
    ELSIF jsonb_typeof(val) = 'string' THEN
      IF NOT EXISTS (SELECT 1 FROM valeurs_permises WHERE bloc = p_bloc AND champ = cle AND valeur = (val #>> '{}')) THEN
        RAISE EXCEPTION 'valeur_invalide: %.%', p_bloc, cle;
      END IF;
    ELSIF jsonb_typeof(val) = 'array' THEN
      FOR el IN SELECT * FROM jsonb_array_elements(val) LOOP
        IF jsonb_typeof(el) <> 'string'
           OR NOT EXISTS (SELECT 1 FROM valeurs_permises WHERE bloc = p_bloc AND champ = cle AND valeur = (el #>> '{}')) THEN
          RAISE EXCEPTION 'valeur_invalide: %.%', p_bloc, cle;
        END IF;
      END LOOP;
    ELSE
      RAISE EXCEPTION 'valeur_invalide: %.%', p_bloc, cle;
    END IF;
  END LOOP;
END $$;

CREATE FUNCTION verifier_services(p_services text[]) RETURNS void LANGUAGE plpgsql STABLE AS $$
BEGIN
  IF EXISTS (SELECT 1 FROM unnest(p_services) s
             WHERE NOT EXISTS (SELECT 1 FROM valeurs_permises v WHERE v.bloc = 'services' AND v.valeur = s)) THEN
    RAISE EXCEPTION 'service_inconnu';
  END IF;
END $$;

-- Un membre a-t-il déjà fait n envois dans la table en 24 h ? (quotas de COMMUNAUTE.md)
CREATE FUNCTION quota_atteint(p_table text, p_max int) RETURNS boolean LANGUAGE plpgsql STABLE AS $$
DECLARE n int;
BEGIN
  EXECUTE format('SELECT count(*) FROM %I WHERE membre_id = auth.uid() AND cree_le > now() - interval ''1 day''', p_table) INTO n;
  RETURN n >= p_max;
END $$;

-- Avis : le membre écrit le contenu, jamais les colonnes de modération ; le statut se recalcule à chaque écriture du membre
-- (contributeur de confiance et filtre passé → publié, sinon relecture ; un avis publié puis modifié repasse en relecture).
-- Le modérateur ne change que le statut, le motif et, pour « Corriger puis publier », le texte.
CREATE FUNCTION avis_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE p record;
BEGIN
  IF TG_OP = 'UPDATE' AND est_moderateur() AND OLD.membre_id IS DISTINCT FROM auth.uid() THEN
    IF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.ext_key <> OLD.ext_key OR NEW.cree_le <> OLD.cree_le THEN
      RAISE EXCEPTION 'colonne_reservee';
    END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN
      NEW.modere_par := auth.uid(); NEW.modere_le := now();
    END IF;
    RETURN NEW;
  END IF;
  SELECT langue, bateau, role INTO p FROM profils WHERE id = auth.uid();
  IF p IS NULL THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF;
  IF TG_OP = 'INSERT' THEN
    IF quota_atteint('avis', 10) THEN RAISE EXCEPTION 'quota_atteint: 10 avis par jour'; END IF;
    NEW.membre_id := auth.uid(); NEW.cree_le := now();
  ELSIF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.ext_key <> OLD.ext_key OR NEW.cree_le <> OLD.cree_le
     OR NEW.statut IS DISTINCT FROM OLD.statut OR NEW.motif_refus IS DISTINCT FROM OLD.motif_refus
     OR NEW.modere_par IS DISTINCT FROM OLD.modere_par OR NEW.modere_le IS DISTINCT FROM OLD.modere_le THEN
    RAISE EXCEPTION 'colonne_reservee';
  END IF;
  NEW.langue := coalesce(NEW.langue, p.langue);
  NEW.bateau := coalesce(NEW.bateau, p.bateau);
  IF NEW.visite <> date_trunc('month', NEW.visite)::date OR NEW.visite > current_date THEN
    RAISE EXCEPTION 'date_de_visite_invalide';
  END IF;
  NEW.texte := nullif(btrim(NEW.texte), '');
  PERFORM verifier_valeurs('conditions', NEW.conditions);
  PERFORM verifier_valeurs('criteres', NEW.criteres);
  PERFORM verifier_valeurs('faits', NEW.faits);
  PERFORM verifier_services(NEW.services);
  NEW.statut := (CASE WHEN p.role IN ('confiance', 'moderateur', 'editeur', 'admin') AND filtre_automatique(NEW.texte)
                      THEN 'publie' ELSE 'en_relecture' END)::contribution_statut;
  NEW.motif_refus := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL; NEW.modifie_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER avis_avant BEFORE INSERT OR UPDATE ON avis FOR EACH ROW EXECUTE FUNCTION avis_avant();

-- Photos : toujours relues (docs/AVIS.md §8 question 8 ouverte) ; le fichier est dans le dossier du membre ; crédit = pseudo.
CREATE FUNCTION photos_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE p record;
BEGIN
  IF TG_OP = 'UPDATE' AND est_moderateur() AND OLD.membre_id IS DISTINCT FROM auth.uid() THEN
    IF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.chemin <> OLD.chemin OR NEW.cree_le <> OLD.cree_le THEN
      RAISE EXCEPTION 'colonne_reservee';
    END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN NEW.modere_par := auth.uid(); NEW.modere_le := now(); END IF;
    RETURN NEW;
  END IF;
  SELECT pseudo INTO p FROM profils WHERE id = auth.uid();
  IF p IS NULL THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF;
  IF TG_OP = 'INSERT' THEN
    IF quota_atteint('photos', 20) THEN RAISE EXCEPTION 'quota_atteint: 20 photos par jour'; END IF;
    IF NEW.chemin !~ ('^' || auth.uid()::text || '/[A-Za-z0-9_-]+\.webp$') THEN RAISE EXCEPTION 'chemin_invalide'; END IF;
    NEW.membre_id := auth.uid(); NEW.credit := p.pseudo; NEW.cree_le := now();
  ELSIF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.ext_key <> OLD.ext_key OR NEW.chemin <> OLD.chemin
     OR NEW.credit <> OLD.credit OR NEW.cree_le <> OLD.cree_le OR NEW.largeur <> OLD.largeur OR NEW.hauteur <> OLD.hauteur
     OR NEW.statut IS DISTINCT FROM OLD.statut OR NEW.motif_refus IS DISTINCT FROM OLD.motif_refus
     OR NEW.modere_par IS DISTINCT FROM OLD.modere_par OR NEW.modere_le IS DISTINCT FROM OLD.modere_le THEN
    RAISE EXCEPTION 'colonne_reservee';
  END IF;
  IF NEW.avis_id IS NOT NULL AND NOT EXISTS (SELECT 1 FROM avis a WHERE a.id = NEW.avis_id AND a.membre_id = auth.uid()) THEN
    RAISE EXCEPTION 'avis_inconnu';
  END IF;
  NEW.legende := nullif(btrim(NEW.legende), '');
  NEW.statut := 'en_relecture'; NEW.motif_refus := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL;
  RETURN NEW;
END $$;
CREATE TRIGGER photos_avant BEFORE INSERT OR UPDATE ON photos FOR EACH ROW EXECUTE FUNCTION photos_avant();

-- Suggestions : toujours en relecture, même d'un contributeur de confiance (les positions se valident toujours).
CREATE FUNCTION suggestions_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE bloc text;
BEGIN
  IF TG_OP = 'UPDATE' AND est_moderateur() AND OLD.membre_id IS DISTINCT FROM auth.uid() THEN
    IF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.cree_le <> OLD.cree_le THEN RAISE EXCEPTION 'colonne_reservee'; END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN NEW.modere_par := auth.uid(); NEW.modere_le := now(); END IF;
    RETURN NEW;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid()) THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF;
  IF TG_OP = 'INSERT' THEN
    IF quota_atteint('suggestions', 10) THEN RAISE EXCEPTION 'quota_atteint: 10 suggestions par jour'; END IF;
    NEW.membre_id := auth.uid(); NEW.cree_le := now();
  ELSIF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.cree_le <> OLD.cree_le OR NEW.genre <> OLD.genre
     OR NEW.statut IS DISTINCT FROM OLD.statut OR NEW.motif_refus IS DISTINCT FROM OLD.motif_refus
     OR NEW.modere_par IS DISTINCT FROM OLD.modere_par OR NEW.modere_le IS DISTINCT FROM OLD.modere_le
     OR NEW.place_ext_key IS DISTINCT FROM OLD.place_ext_key THEN
    RAISE EXCEPTION 'colonne_reservee';
  END IF;
  IF NEW.genre = 'ajout' AND NEW.type_lieu NOT IN ('mouillage', 'port_marina', 'plongee_spot') THEN
    RAISE EXCEPTION 'type_hors_mvp';
  END IF;
  IF jsonb_typeof(NEW.contenu) <> 'object' THEN RAISE EXCEPTION 'valeurs_invalides: contenu'; END IF;
  IF EXISTS (SELECT 1 FROM jsonb_object_keys(NEW.contenu) k
             WHERE k NOT IN ('criteres', 'conditions', 'faits', 'services', 'port', 'modification')) THEN
    RAISE EXCEPTION 'champ_inconnu: contenu';
  END IF;
  FOREACH bloc IN ARRAY ARRAY['criteres', 'conditions', 'faits'] LOOP
    IF NEW.contenu ? bloc THEN PERFORM verifier_valeurs(bloc, NEW.contenu -> bloc); END IF;
  END LOOP;
  IF NEW.contenu ? 'services' THEN
    PERFORM verifier_services(ARRAY(SELECT jsonb_array_elements_text(NEW.contenu -> 'services')));
  END IF;
  NEW.texte := nullif(btrim(NEW.texte), '');
  NEW.statut := 'en_relecture'; NEW.motif_refus := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL; NEW.place_ext_key := NULL;
  RETURN NEW;
END $$;
CREATE TRIGGER suggestions_avant BEFORE INSERT OR UPDATE ON suggestions FOR EACH ROW EXECUTE FUNCTION suggestions_avant();

-- Signalements : un membre est identifié par son compte (l'e-mail saisi est ignoré), un visiteur par son e-mail.
CREATE FUNCTION signalements_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF TG_OP = 'UPDATE' THEN
    IF NOT est_moderateur() THEN RAISE EXCEPTION 'reserve_aux_moderateurs'; END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN NEW.modere_par := auth.uid(); NEW.modere_le := now(); END IF;
    RETURN NEW;
  END IF;
  IF auth.uid() IS NOT NULL THEN NEW.membre_id := auth.uid(); NEW.email := NULL; ELSE NEW.membre_id := NULL; END IF;
  NEW.texte := nullif(btrim(NEW.texte), '');
  NEW.statut := 'a_traiter'; NEW.reponse := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL; NEW.cree_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER signalements_avant BEFORE INSERT OR UPDATE ON signalements FOR EACH ROW EXECUTE FUNCTION signalements_avant();

-- ---------------------------------------------------------------------------------------------------------------------
-- Droits : RLS sur tout ; le public lit ce qui est publié ; le membre voit et gère ses lignes ; les modérateurs voient tout.
-- ---------------------------------------------------------------------------------------------------------------------
ALTER TABLE valeurs_permises ENABLE ROW LEVEL SECURITY;
ALTER TABLE mots_signales ENABLE ROW LEVEL SECURITY;
ALTER TABLE avis ENABLE ROW LEVEL SECURITY;
ALTER TABLE avis_traductions ENABLE ROW LEVEL SECURITY;
ALTER TABLE photos ENABLE ROW LEVEL SECURITY;
ALTER TABLE suggestions ENABLE ROW LEVEL SECURITY;
ALTER TABLE signalements ENABLE ROW LEVEL SECURITY;

CREATE POLICY valeurs_lire ON valeurs_permises FOR SELECT TO anon, authenticated USING (true);
CREATE POLICY mots_moderateurs ON mots_signales FOR ALL TO authenticated USING (est_moderateur()) WITH CHECK (est_moderateur());

CREATE POLICY avis_lire ON avis FOR SELECT TO anon, authenticated
  USING (statut = 'publie' OR membre_id = auth.uid() OR est_moderateur());
CREATE POLICY avis_ajouter ON avis FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY avis_modifier ON avis FOR UPDATE TO authenticated
  USING (membre_id = auth.uid() OR est_moderateur()) WITH CHECK (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY avis_supprimer ON avis FOR DELETE TO authenticated USING (membre_id = auth.uid());

CREATE POLICY traductions_lire ON avis_traductions FOR SELECT TO anon, authenticated
  USING (EXISTS (SELECT 1 FROM avis a WHERE a.id = avis_id AND a.statut = 'publie'));

CREATE POLICY photos_lire ON photos FOR SELECT TO anon, authenticated
  USING (statut = 'publie' OR membre_id = auth.uid() OR est_moderateur());
CREATE POLICY photos_ajouter ON photos FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY photos_modifier ON photos FOR UPDATE TO authenticated
  USING (membre_id = auth.uid() OR est_moderateur()) WITH CHECK (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY photos_supprimer ON photos FOR DELETE TO authenticated USING (membre_id = auth.uid());

CREATE POLICY suggestions_lire ON suggestions FOR SELECT TO authenticated USING (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY suggestions_ajouter ON suggestions FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY suggestions_modifier ON suggestions FOR UPDATE TO authenticated
  USING ((membre_id = auth.uid() AND statut <> 'publie') OR est_moderateur())
  WITH CHECK (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY suggestions_supprimer ON suggestions FOR DELETE TO authenticated USING (membre_id = auth.uid() AND statut <> 'publie');

CREATE POLICY signalements_lire ON signalements FOR SELECT TO authenticated USING (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY signalements_ajouter ON signalements FOR INSERT TO anon, authenticated WITH CHECK (true);
CREATE POLICY signalements_modifier ON signalements FOR UPDATE TO authenticated USING (est_moderateur()) WITH CHECK (est_moderateur());

-- Droits par colonne. Les visiteurs lisent les avis et photos publiés sans les colonnes de modération ; les membres
-- (et donc les modérateurs, qui sont des membres) ont tout en lecture, les lignes étant filtrées par RLS.
REVOKE ALL ON avis, avis_traductions, photos, suggestions, signalements, mots_signales FROM anon, authenticated;
GRANT SELECT (id, membre_id, ext_key, note, texte, langue, visite, conditions, criteres, faits, services, bateau, statut, cree_le, modifie_le)
  ON avis TO anon;
GRANT SELECT ON avis TO authenticated;
GRANT INSERT (ext_key, note, texte, langue, visite, conditions, criteres, faits, services, bateau) ON avis TO authenticated;
GRANT UPDATE (note, texte, langue, visite, conditions, criteres, faits, services, bateau, statut, motif_refus) ON avis TO authenticated;
GRANT DELETE ON avis TO authenticated;
GRANT SELECT ON avis_traductions TO anon, authenticated;
GRANT SELECT (id, membre_id, ext_key, avis_id, chemin, largeur, hauteur, legende, credit, statut, cree_le) ON photos TO anon;
GRANT SELECT ON photos TO authenticated;
GRANT INSERT (ext_key, avis_id, chemin, largeur, hauteur, legende) ON photos TO authenticated;
GRANT UPDATE (avis_id, legende, statut, motif_refus) ON photos TO authenticated;
GRANT DELETE ON photos TO authenticated;
GRANT SELECT ON suggestions TO authenticated;
GRANT INSERT (genre, ext_key, type_lieu, nom, lat, lon, zone_ext_key, contenu, texte) ON suggestions TO authenticated;
GRANT UPDATE (ext_key, type_lieu, nom, lat, lon, zone_ext_key, contenu, texte, statut, motif_refus, place_ext_key) ON suggestions TO authenticated;
GRANT DELETE ON suggestions TO authenticated;
GRANT INSERT (objet, objet_id, motif, texte, email) ON signalements TO anon, authenticated;
GRANT SELECT ON signalements TO authenticated;
GRANT UPDATE (statut, reponse) ON signalements TO authenticated;
GRANT SELECT, INSERT, DELETE ON mots_signales TO authenticated;
-- Les identifiants bigserial : sans USAGE sur la séquence, l'insertion est refusée (403), comme pour 002.
GRANT USAGE ON SEQUENCE avis_id_seq, photos_id_seq, suggestions_id_seq TO authenticated;
GRANT USAGE ON SEQUENCE signalements_id_seq TO anon, authenticated;

-- File de modération : tout ce qui attend, le plus ancien en tête. security_invoker : les règles RLS du lecteur s'appliquent,
-- et la vue ne rend rien à qui n'est pas modérateur.
CREATE VIEW moderation_en_attente WITH (security_invoker = true) AS
  SELECT * FROM (
    SELECT 'avis' AS genre, a.id::text AS id, a.ext_key, a.membre_id, m.pseudo, a.langue::text AS langue,
           left(coalesce(a.texte, 'Note ' || a.note || '/5 sans texte'), 200) AS apercu, a.cree_le
      FROM avis a LEFT JOIN membres_publics m ON m.id = a.membre_id WHERE a.statut = 'en_relecture'
    UNION ALL
    SELECT 'photo', p.id::text, p.ext_key, p.membre_id, m.pseudo, NULL, coalesce(p.legende, p.chemin), p.cree_le
      FROM photos p LEFT JOIN membres_publics m ON m.id = p.membre_id WHERE p.statut = 'en_relecture'
    UNION ALL
    SELECT 'suggestion_' || s.genre, s.id::text, s.ext_key, s.membre_id, m.pseudo, NULL, coalesce(s.nom, left(s.texte, 200)), s.cree_le
      FROM suggestions s LEFT JOIN membres_publics m ON m.id = s.membre_id WHERE s.statut = 'en_relecture'
    UNION ALL
    SELECT 'signalement', g.id::text, CASE WHEN g.objet = 'lieu' THEN g.objet_id END, g.membre_id, m.pseudo, NULL,
           g.objet || ' ' || g.objet_id || ' : ' || g.motif, g.cree_le
      FROM signalements g LEFT JOIN membres_publics m ON m.id = g.membre_id WHERE g.statut = 'a_traiter'
  ) f WHERE est_moderateur() ORDER BY cree_le;
GRANT SELECT ON moderation_en_attente TO authenticated;

-- ---------------------------------------------------------------------------------------------------------------------
-- Photos : bucket privé « photos » ; le membre écrit dans son dossier, le public lit les seules photos publiées.
-- ---------------------------------------------------------------------------------------------------------------------
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
  VALUES ('photos', 'photos', false, 1048576, ARRAY['image/webp']);
CREATE POLICY photos_envoyer ON storage.objects FOR INSERT TO authenticated
  WITH CHECK (bucket_id = 'photos' AND (storage.foldername(name))[1] = auth.uid()::text);
CREATE POLICY photos_effacer ON storage.objects FOR DELETE TO authenticated
  USING (bucket_id = 'photos' AND (storage.foldername(name))[1] = auth.uid()::text);
CREATE POLICY photos_voir ON storage.objects FOR SELECT TO anon, authenticated
  USING (bucket_id = 'photos' AND ((storage.foldername(name))[1] = auth.uid()::text OR est_moderateur()
         OR EXISTS (SELECT 1 FROM public.photos p WHERE p.chemin = name AND p.statut = 'publie')));

-- Export RGPD (002) étendu aux contributions.
CREATE OR REPLACE FUNCTION mes_donnees() RETURNS jsonb
LANGUAGE sql SECURITY INVOKER STABLE AS $$
  SELECT jsonb_build_object(
    'profil', (SELECT to_jsonb(p) FROM profils p WHERE p.id = auth.uid()),
    'consentements', (SELECT coalesce(jsonb_agg(to_jsonb(c)), '[]') FROM consentements c WHERE c.membre_id = auth.uid()),
    'listes', (SELECT coalesce(jsonb_agg(jsonb_build_object('nom', l.nom, 'lieux',
                 (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM lieux_sauvegardes s WHERE s.liste_id = l.id))), '[]')
               FROM listes l WHERE l.membre_id = auth.uid()),
    'avis', (SELECT coalesce(jsonb_agg(to_jsonb(a)), '[]') FROM avis a WHERE a.membre_id = auth.uid()),
    'photos', (SELECT coalesce(jsonb_agg(to_jsonb(p)), '[]') FROM photos p WHERE p.membre_id = auth.uid()),
    'suggestions', (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM suggestions s WHERE s.membre_id = auth.uid()),
    'signalements', (SELECT coalesce(jsonb_agg(to_jsonb(g)), '[]') FROM signalements g WHERE g.membre_id = auth.uid()));
$$;

COMMIT;
