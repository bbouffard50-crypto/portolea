-- 006 — Compte entreprise et itinéraires partagés (D048, docs/COMPTE-ENTREPRISE.md).
-- Après 002_comptes.sql. À exécuter une fois dans l'éditeur SQL du projet Supabase (docs/SUPABASE.md). Tout ou rien.
-- Un membre crée ou rejoint une entreprise (une seule par membre) ; la marque (logo, couleurs, contact) ne s'affiche sur
-- les liens partagés qu'après vérification d'une adresse e-mail au domaine du site web déclaré, ou validation de l'admin.
BEGIN;

CREATE EXTENSION IF NOT EXISTS pgcrypto WITH SCHEMA extensions;  -- digest, gen_random_bytes (déjà là sur Supabase)

CREATE TABLE entreprises (
  id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  nom                text NOT NULL CHECK (char_length(nom) BETWEEN 2 AND 80),
  site_web           text CHECK (char_length(site_web) <= 200 AND site_web ~* '^https?://[a-z0-9-]+(\.[a-z0-9-]+)+(:[0-9]+)?(/[^\s<>"]*)?$'),
  telephone          text CHECK (char_length(telephone) <= 30 AND telephone ~ '^[0-9 +().-]+$'),
  email_contact      text CHECK (char_length(email_contact) <= 120 AND email_contact ~* '^[^@\s<>"]+@[a-z0-9-]+(\.[a-z0-9-]+)+$'),
  ville              text CHECK (char_length(ville) <= 60),
  texte_accueil      text CHECK (char_length(texte_accueil) <= 300),
  couleur_principale text CHECK (couleur_principale ~ '^#[0-9a-f]{6}$'),  -- contraste contrôlé dans la page, et de nouveau à l'affichage
  couleur_accent     text CHECK (couleur_accent ~ '^#[0-9a-f]{6}$'),
  logo_chemin        text,                                   -- objet du bucket « logos » : <id>/logo-<horodatage>.(png|webp)
  email_verifie      text,                                   -- adresse professionnelle qui a reçu le code
  verification       text CHECK (verification IN ('code', 'admin')),
  verifiee_le        timestamptz,                            -- non nul : la marque s'affiche sur les liens partagés
  cree_le            timestamptz NOT NULL DEFAULT now(),
  modifie_le         timestamptz NOT NULL DEFAULT now(),
  CHECK (logo_chemin ~ ('^' || id::text || '/logo-[0-9]{1,15}\.(png|webp)$'))
);

-- Une entreprise par membre (UNIQUE membre_id) ; au moins un propriétaire tant que l'entreprise existe (déclencheur).
CREATE TABLE entreprise_membres (
  entreprise_id uuid NOT NULL REFERENCES entreprises(id) ON DELETE CASCADE,
  membre_id     uuid NOT NULL UNIQUE REFERENCES profils(id) ON DELETE CASCADE,
  role          text NOT NULL DEFAULT 'membre' CHECK (role IN ('proprietaire', 'membre')),
  ajoute_le     timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (entreprise_id, membre_id)
);

-- Invitation par lien à usage unique : seul le haché du jeton est gardé, le lien n'est montré qu'une fois au propriétaire.
CREATE TABLE invitations (
  id            bigserial PRIMARY KEY,
  entreprise_id uuid NOT NULL REFERENCES entreprises(id) ON DELETE CASCADE,
  jeton_hache   bytea NOT NULL UNIQUE,
  cree_par      uuid REFERENCES profils(id) ON DELETE SET NULL,
  cree_le       timestamptz NOT NULL DEFAULT now(),
  expire_le     timestamptz NOT NULL DEFAULT now() + interval '7 days',
  utilisee_par  uuid REFERENCES profils(id) ON DELETE SET NULL,
  utilisee_le   timestamptz
);
CREATE INDEX invitations_entreprise_idx ON invitations (entreprise_id);

-- Codes envoyés par /api/entreprise-verification : haché seulement, 15 minutes, 5 essais. Jamais lisibles depuis le site.
CREATE TABLE codes_verification (
  id            bigserial PRIMARY KEY,
  entreprise_id uuid NOT NULL REFERENCES entreprises(id) ON DELETE CASCADE,
  email         text NOT NULL,
  code_hache    bytea NOT NULL,
  demande_par   uuid REFERENCES profils(id) ON DELETE SET NULL,
  cree_le       timestamptz NOT NULL DEFAULT now(),
  expire_le     timestamptz NOT NULL DEFAULT now() + interval '15 minutes',
  essais        smallint NOT NULL DEFAULT 0,
  utilise_le    timestamptz
);
CREATE INDEX codes_verification_entreprise_idx ON codes_verification (entreprise_id, cree_le DESC);

-- Itinéraire enregistré : la demande (pour le recalculer) et une copie du programme avec les noms et positions des escales,
-- pour que le client voie exactement ce qu'on lui a envoyé. Personnel (entreprise_id nul) ou au nom de l'entreprise.
CREATE TABLE itineraires (
  id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
  auteur_id     uuid REFERENCES profils(id) ON DELETE SET NULL,
  entreprise_id uuid REFERENCES entreprises(id) ON DELETE SET NULL,
  titre         text NOT NULL CHECK (char_length(titre) BETWEEN 1 AND 120),
  langue        char(2) NOT NULL DEFAULT 'fr' CHECK (langue IN ('fr', 'en', 'de', 'es', 'pl')),
  message       text CHECK (char_length(message) <= 1000),   -- mot au client, affiché en texte simple sur la page partagée
  parametres    jsonb NOT NULL,
  resultat      jsonb NOT NULL CHECK (pg_column_size(resultat) < 300000),
  cree_le       timestamptz NOT NULL DEFAULT now(),
  modifie_le    timestamptz NOT NULL DEFAULT now(),
  CHECK (auteur_id IS NOT NULL OR entreprise_id IS NOT NULL)
);
CREATE INDEX itineraires_auteur_idx ON itineraires (auteur_id);
CREATE INDEX itineraires_entreprise_idx ON itineraires (entreprise_id);

-- Lien privé /{lg}/i/{jeton}/ : jeton aléatoire de 144 bits, lisible par l'équipe pour recopier le lien, révocable.
CREATE TABLE partages (
  id            bigserial PRIMARY KEY,
  itineraire_id uuid NOT NULL REFERENCES itineraires(id) ON DELETE CASCADE,
  jeton         text NOT NULL UNIQUE DEFAULT encode(extensions.gen_random_bytes(18), 'hex'),
  cree_par      uuid REFERENCES profils(id) ON DELETE SET NULL,
  cree_le       timestamptz NOT NULL DEFAULT now(),
  expire_le     timestamptz,                                  -- nul : sans date d'expiration
  revoque_le    timestamptz,
  vues          integer NOT NULL DEFAULT 0,
  vu_le         timestamptz
);
CREATE INDEX partages_itineraire_idx ON partages (itineraire_id);

-- ---- Règles ----
-- Domaines de messagerie grand public : refusés pour la vérification (nom suivi d'une extension courante).
CREATE FUNCTION domaine_grand_public(p_domaine text) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT lower(p_domaine) ~ ('^(gmail|googlemail|hotmail|outlook|live|msn|windowslive|yahoo|ymail|rocketmail|icloud|me|mac|aol|gmx|web|'
    'proton|protonmail|pm|tutanota|tuta|yandex|mail|email|inbox|zoho|fastmail|hey|orange|wanadoo|free|sfr|neuf|laposte|bbox|numericable|'
    'libero|virgilio|tiscali|t-online|freenet|wp|o2|onet|interia|seznam|terra|uol|bol|telefonica|movistar)'
    '\.(com|net|org|fr|de|es|it|pl|be|ch|at|nl|pt|ca|us|uk|co\.uk|me|io|ru|cz|br|com\.br|mx|com\.mx|ar|com\.ar|co)$');
$$;

-- Domaine de l'e-mail = domaine du site web (www. retiré), ou l'un est un sous-domaine de l'autre ; jamais un domaine grand public.
CREATE FUNCTION domaine_coherent(p_email text, p_site text) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT coalesce(mail <> '' AND site <> '' AND NOT domaine_grand_public(mail) AND NOT domaine_grand_public(site)
                  AND (site = mail OR site LIKE '%.' || mail OR mail LIKE '%.' || site), false)
  FROM (SELECT lower(split_part(p_email, '@', 2)) AS mail,
               regexp_replace(lower(substring(p_site FROM '^[a-zA-Z]+://([^/:?#]+)')), '^www\.', '') AS site) d;
$$;

-- Fonctions d'aide des règles RLS : définies par le propriétaire de la base, elles ne bouclent pas sur RLS.
CREATE FUNCTION mon_entreprise() RETURNS uuid LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT entreprise_id FROM entreprise_membres WHERE membre_id = auth.uid();
$$;
CREATE FUNCTION suis_proprietaire(p_entreprise uuid) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT EXISTS (SELECT 1 FROM entreprise_membres WHERE entreprise_id = p_entreprise AND membre_id = auth.uid() AND role = 'proprietaire');
$$;

ALTER TABLE entreprises ENABLE ROW LEVEL SECURITY;
ALTER TABLE entreprise_membres ENABLE ROW LEVEL SECURITY;
ALTER TABLE invitations ENABLE ROW LEVEL SECURITY;
ALTER TABLE codes_verification ENABLE ROW LEVEL SECURITY;  -- aucune règle : personne ne lit, sauf les fonctions ci-dessous
ALTER TABLE itineraires ENABLE ROW LEVEL SECURITY;
ALTER TABLE partages ENABLE ROW LEVEL SECURITY;

-- L'équipe lit la marque ; le propriétaire la modifie et supprime l'entreprise. La création passe par creer_entreprise().
CREATE POLICY entreprises_lire ON entreprises FOR SELECT TO authenticated USING (id = mon_entreprise());
CREATE POLICY entreprises_modifier ON entreprises FOR UPDATE TO authenticated USING (suis_proprietaire(id)) WITH CHECK (suis_proprietaire(id));
CREATE POLICY entreprises_supprimer ON entreprises FOR DELETE TO authenticated USING (suis_proprietaire(id));
-- L'équipe se voit ; le propriétaire change les rôles et retire un membre ; chacun peut partir.
CREATE POLICY membres_lire ON entreprise_membres FOR SELECT TO authenticated USING (entreprise_id = mon_entreprise());
CREATE POLICY membres_role ON entreprise_membres FOR UPDATE TO authenticated
  USING (suis_proprietaire(entreprise_id)) WITH CHECK (suis_proprietaire(entreprise_id));
CREATE POLICY membres_retirer ON entreprise_membres FOR DELETE TO authenticated
  USING (membre_id = auth.uid() OR suis_proprietaire(entreprise_id));
CREATE POLICY invitations_proprietaire ON invitations FOR SELECT TO authenticated USING (suis_proprietaire(entreprise_id));
CREATE POLICY invitations_annuler ON invitations FOR DELETE TO authenticated USING (suis_proprietaire(entreprise_id));
-- Itinéraires : l'auteur et toute l'équipe (ceux de l'entreprise) lisent ; l'auteur ou le propriétaire modifie et supprime.
CREATE POLICY itineraires_lire ON itineraires FOR SELECT TO authenticated
  USING (auteur_id = auth.uid() OR (entreprise_id IS NOT NULL AND entreprise_id = mon_entreprise()));
CREATE POLICY itineraires_ajouter ON itineraires FOR INSERT TO authenticated
  WITH CHECK (auteur_id = auth.uid() AND (entreprise_id IS NULL OR entreprise_id = mon_entreprise()));
CREATE POLICY itineraires_modifier ON itineraires FOR UPDATE TO authenticated
  USING (auteur_id = auth.uid() OR suis_proprietaire(entreprise_id))
  WITH CHECK ((entreprise_id IS NULL AND auteur_id = auth.uid()) OR (entreprise_id IS NOT NULL AND entreprise_id = mon_entreprise()));
CREATE POLICY itineraires_supprimer ON itineraires FOR DELETE TO authenticated
  USING (auteur_id = auth.uid() OR suis_proprietaire(entreprise_id));
-- Partages : ceux des itinéraires que je vois (la sous-requête applique la règle de lecture des itinéraires).
CREATE POLICY partages_lire ON partages FOR SELECT TO authenticated
  USING (EXISTS (SELECT 1 FROM itineraires i WHERE i.id = itineraire_id));
CREATE POLICY partages_creer ON partages FOR INSERT TO authenticated
  WITH CHECK (cree_par = auth.uid() AND EXISTS (SELECT 1 FROM itineraires i WHERE i.id = itineraire_id));
CREATE POLICY partages_revoquer ON partages FOR UPDATE TO authenticated
  USING (EXISTS (SELECT 1 FROM itineraires i WHERE i.id = itineraire_id))
  WITH CHECK (EXISTS (SELECT 1 FROM itineraires i WHERE i.id = itineraire_id));

-- Droits explicites (le projet n'en donne aucun d'office). Les membres n'écrivent jamais la vérification ni les dates.
REVOKE ALL ON entreprises, entreprise_membres, invitations, codes_verification, itineraires, partages FROM anon, authenticated;
GRANT SELECT, DELETE ON entreprises TO authenticated;
GRANT UPDATE (nom, site_web, telephone, email_contact, ville, texte_accueil, couleur_principale, couleur_accent, logo_chemin) ON entreprises TO authenticated;
GRANT SELECT, DELETE ON entreprise_membres TO authenticated;
GRANT UPDATE (role) ON entreprise_membres TO authenticated;
GRANT SELECT (id, entreprise_id, cree_le, expire_le, utilisee_le), DELETE ON invitations TO authenticated;
GRANT SELECT, DELETE ON itineraires TO authenticated;
GRANT INSERT (auteur_id, entreprise_id, titre, langue, message, parametres, resultat) ON itineraires TO authenticated;
GRANT UPDATE (entreprise_id, titre, langue, message, parametres, resultat) ON itineraires TO authenticated;
GRANT SELECT ON partages TO authenticated;
GRANT INSERT (itineraire_id, cree_par, expire_le) ON partages TO authenticated;
GRANT UPDATE (expire_le, revoque_le) ON partages TO authenticated;
GRANT USAGE ON SEQUENCE partages_id_seq TO authenticated;

-- ---- Déclencheurs ----
-- Changer le nom ou le site web annule la vérification : la marque disparaît des liens jusqu'à la suivante.
CREATE FUNCTION entreprise_avant_maj() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.nom IS DISTINCT FROM OLD.nom OR NEW.site_web IS DISTINCT FROM OLD.site_web THEN
    NEW.email_verifie := NULL; NEW.verification := NULL; NEW.verifiee_le := NULL;
  END IF;
  NEW.modifie_le := now();
  RETURN NEW;
END $$;
CREATE TRIGGER entreprises_maj BEFORE UPDATE ON entreprises FOR EACH ROW EXECUTE FUNCTION entreprise_avant_maj();
CREATE TRIGGER itineraires_modifie BEFORE UPDATE ON itineraires FOR EACH ROW EXECUTE FUNCTION toucher_modifie_le();

-- Le dernier propriétaire ne part pas et ne se rétrograde pas (sauf quand l'entreprise elle-même est supprimée).
CREATE FUNCTION garder_un_proprietaire() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF OLD.role = 'proprietaire' AND (TG_OP = 'DELETE' OR NEW.role <> 'proprietaire')
     AND EXISTS (SELECT 1 FROM entreprises WHERE id = OLD.entreprise_id)
     AND NOT EXISTS (SELECT 1 FROM entreprise_membres WHERE entreprise_id = OLD.entreprise_id AND role = 'proprietaire'
                     AND membre_id <> OLD.membre_id) THEN
    RAISE EXCEPTION 'Il faut au moins un propriétaire : nommez-en un autre ou supprimez l’entreprise.';
  END IF;
  IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER membres_proprietaire BEFORE UPDATE OR DELETE ON entreprise_membres FOR EACH ROW EXECUTE FUNCTION garder_un_proprietaire();

-- Entreprise supprimée : ses liens partagés sont révoqués, ses itinéraires reviennent à leur auteur (sans auteur : effacés).
CREATE FUNCTION entreprise_avant_suppression() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  UPDATE partages SET revoque_le = now()
   WHERE revoque_le IS NULL AND itineraire_id IN (SELECT id FROM itineraires WHERE entreprise_id = OLD.id);
  DELETE FROM itineraires WHERE entreprise_id = OLD.id AND auteur_id IS NULL;
  RETURN OLD;
END $$;
CREATE TRIGGER entreprises_suppression BEFORE DELETE ON entreprises FOR EACH ROW EXECUTE FUNCTION entreprise_avant_suppression();

-- Compte supprimé (supprimer_mon_compte, 002) : ses itinéraires personnels partent, ceux de l'entreprise restent ;
-- s'il était le seul propriétaire, le plus ancien membre le devient, ou l'entreprise sans membre est supprimée.
CREATE FUNCTION profil_avant_suppression() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE e uuid;
BEGIN
  DELETE FROM itineraires WHERE auteur_id = OLD.id AND entreprise_id IS NULL;
  SELECT entreprise_id INTO e FROM entreprise_membres WHERE membre_id = OLD.id AND role = 'proprietaire';
  IF e IS NOT NULL AND NOT EXISTS (SELECT 1 FROM entreprise_membres WHERE entreprise_id = e AND role = 'proprietaire' AND membre_id <> OLD.id) THEN
    IF EXISTS (SELECT 1 FROM entreprise_membres WHERE entreprise_id = e AND membre_id <> OLD.id) THEN
      UPDATE entreprise_membres SET role = 'proprietaire'
       WHERE entreprise_id = e AND membre_id = (SELECT membre_id FROM entreprise_membres WHERE entreprise_id = e AND membre_id <> OLD.id
                                                ORDER BY ajoute_le LIMIT 1);
    ELSE
      DELETE FROM entreprises WHERE id = e;
    END IF;
  END IF;
  RETURN OLD;
END $$;
CREATE TRIGGER profils_suppression BEFORE DELETE ON profils FOR EACH ROW EXECUTE FUNCTION profil_avant_suppression();

-- ---- Fonctions appelées par le site ----
-- Créer une entreprise : le membre en devient propriétaire. Une seule entreprise par membre.
CREATE FUNCTION creer_entreprise(p_nom text) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE e uuid;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid()) THEN RAISE EXCEPTION 'Finalisez d’abord votre inscription.'; END IF;
  IF mon_entreprise() IS NOT NULL THEN RAISE EXCEPTION 'Vous faites déjà partie d’une entreprise.'; END IF;
  INSERT INTO entreprises (nom) VALUES (trim(p_nom)) RETURNING id INTO e;
  INSERT INTO entreprise_membres (entreprise_id, membre_id, role) VALUES (e, auth.uid(), 'proprietaire');
  RETURN e;
END $$;

-- L'équipe avec ses pseudos (profils n'est lisible que par chacun pour lui-même).
CREATE FUNCTION mon_equipe() RETURNS TABLE (membre_id uuid, pseudo text, role text, ajoute_le timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT m.membre_id, p.pseudo, m.role, m.ajoute_le FROM entreprise_membres m JOIN profils p ON p.id = m.membre_id
   WHERE m.entreprise_id = mon_entreprise() ORDER BY m.role DESC, m.ajoute_le;
$$;

-- Lien d'invitation : renvoie le jeton en clair une seule fois ; la base n'en garde que le haché.
CREATE FUNCTION creer_invitation() RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE j text := encode(extensions.gen_random_bytes(18), 'hex'); e uuid := mon_entreprise();
BEGIN
  IF e IS NULL OR NOT suis_proprietaire(e) THEN RAISE EXCEPTION 'Seul un propriétaire de l’entreprise invite.'; END IF;
  IF (SELECT count(*) FROM invitations WHERE entreprise_id = e AND cree_le > now() - interval '1 day') >= 20 THEN
    RAISE EXCEPTION 'Vingt invitations par jour au plus.';
  END IF;
  INSERT INTO invitations (entreprise_id, jeton_hache, cree_par) VALUES (e, extensions.digest(j, 'sha256'), auth.uid());
  RETURN j;
END $$;

-- Avant d'accepter : le nom de l'entreprise qui invite, si le lien est encore valable (sinon rien).
CREATE FUNCTION invitation(p_jeton text) RETURNS text LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT e.nom FROM invitations i JOIN entreprises e ON e.id = i.entreprise_id
   WHERE i.jeton_hache = extensions.digest(p_jeton, 'sha256') AND i.utilisee_le IS NULL AND i.expire_le > now();
$$;

CREATE FUNCTION rejoindre_entreprise(p_jeton text) RETURNS uuid LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE inv invitations;
BEGIN
  IF NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid()) THEN RAISE EXCEPTION 'Finalisez d’abord votre inscription.'; END IF;
  SELECT * INTO inv FROM invitations WHERE jeton_hache = extensions.digest(p_jeton, 'sha256') FOR UPDATE;
  IF NOT FOUND OR inv.utilisee_le IS NOT NULL OR inv.expire_le <= now() THEN
    RAISE EXCEPTION 'Ce lien d’invitation n’est plus valable : demandez-en un nouveau.';
  END IF;
  IF mon_entreprise() IS NOT NULL THEN RAISE EXCEPTION 'Vous faites déjà partie d’une entreprise : quittez-la d’abord.'; END IF;
  INSERT INTO entreprise_membres (entreprise_id, membre_id, role) VALUES (inv.entreprise_id, auth.uid(), 'membre');
  UPDATE invitations SET utilisee_par = auth.uid(), utilisee_le = now() WHERE id = inv.id;
  RETURN inv.entreprise_id;
END $$;

-- Appelée par /api/entreprise-verification avec la clé de service (jamais par le site), après contrôle du jeton du membre.
-- Vérifie le rôle, le domaine et le débit, garde le haché d'un code à 6 chiffres et renvoie le code à envoyer par e-mail.
CREATE FUNCTION demander_code(p_membre uuid, p_email text) RETURNS text LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE e entreprises; code text;
BEGIN
  SELECT x.* INTO e FROM entreprises x JOIN entreprise_membres m ON m.entreprise_id = x.id
   WHERE m.membre_id = p_membre AND m.role = 'proprietaire';
  IF NOT FOUND THEN RAISE EXCEPTION 'Seul un propriétaire de l’entreprise vérifie son adresse.'; END IF;
  p_email := lower(trim(p_email));
  IF p_email !~ '^[^@\s<>"]+@[a-z0-9-]+(\.[a-z0-9-]+)+$' THEN RAISE EXCEPTION 'Adresse e-mail invalide.'; END IF;
  IF e.site_web IS NULL THEN RAISE EXCEPTION 'Indiquez d’abord le site web de l’entreprise.'; END IF;
  IF domaine_grand_public(split_part(p_email, '@', 2)) THEN
    RAISE EXCEPTION 'Adresse de messagerie grand public : utilisez une adresse au nom de domaine de l’entreprise.';
  END IF;
  IF NOT domaine_coherent(p_email, e.site_web) THEN
    RAISE EXCEPTION 'Le domaine de l’adresse doit être celui du site web déclaré (%).', e.site_web;
  END IF;
  IF (SELECT count(*) FROM codes_verification WHERE entreprise_id = e.id AND cree_le > now() - interval '1 day') >= 5 THEN
    RAISE EXCEPTION 'Cinq codes par jour au plus : réessayez demain.';
  END IF;
  code := lpad(((('x' || encode(extensions.gen_random_bytes(4), 'hex'))::bit(32)::bigint) % 1000000)::text, 6, '0');
  INSERT INTO codes_verification (entreprise_id, email, code_hache, demande_par)
  VALUES (e.id, p_email, extensions.digest(e.id::text || ':' || code, 'sha256'), p_membre);
  RETURN code;
END $$;

-- Le propriétaire saisit le code reçu : vrai si c'est le bon (la marque est alors autorisée), faux sinon.
CREATE FUNCTION verifier_code(p_code text) RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE e uuid := mon_entreprise(); c codes_verification;
BEGIN
  IF e IS NULL OR NOT suis_proprietaire(e) THEN RAISE EXCEPTION 'Seul un propriétaire de l’entreprise vérifie son adresse.'; END IF;
  SELECT * INTO c FROM codes_verification WHERE entreprise_id = e AND utilise_le IS NULL AND expire_le > now()
   ORDER BY cree_le DESC LIMIT 1 FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'Aucun code en cours : demandez-en un nouveau.'; END IF;
  IF c.essais >= 5 THEN RAISE EXCEPTION 'Trop d’essais : demandez un nouveau code.'; END IF;
  IF c.code_hache <> extensions.digest(e::text || ':' || trim(p_code), 'sha256') THEN
    UPDATE codes_verification SET essais = essais + 1 WHERE id = c.id;
    RETURN false;
  END IF;
  UPDATE codes_verification SET utilise_le = now() WHERE id = c.id;
  UPDATE entreprises SET email_verifie = c.email, verification = 'code', verifiee_le = now() WHERE id = e;
  RETURN true;
END $$;

-- Validation à la main tant que l'envoi n'est pas configuré : dans l'éditeur SQL (SELECT valider_marque('<id>')),
-- ou par un membre de rôle admin.
CREATE FUNCTION valider_marque(p_entreprise uuid) RETURNS void LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF auth.uid() IS NOT NULL AND NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid() AND role = 'admin') THEN
    RAISE EXCEPTION 'Réservé à l’administrateur.';
  END IF;
  UPDATE entreprises SET verification = 'admin', verifiee_le = now() WHERE id = p_entreprise;
  IF NOT FOUND THEN RAISE EXCEPTION 'Entreprise inconnue.'; END IF;
END $$;

-- Page de partage, ouverte à tous : pour un jeton valable seulement, les champs publics de l'itinéraire, le pseudo de
-- l'auteur et la marque si elle est vérifiée. Compte la vue. Rien pour un jeton inconnu, révoqué ou expiré.
CREATE FUNCTION itineraire_partage(p_jeton text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE p partages; i itineraires; m entreprises;
BEGIN
  IF p_jeton IS NULL OR p_jeton !~ '^[0-9a-f]{36}$' THEN RETURN NULL; END IF;
  UPDATE partages SET vues = vues + 1, vu_le = now()
   WHERE jeton = p_jeton AND revoque_le IS NULL AND (expire_le IS NULL OR expire_le > now())
  RETURNING * INTO p;
  IF NOT FOUND THEN RETURN NULL; END IF;
  SELECT * INTO i FROM itineraires WHERE id = p.itineraire_id;
  SELECT * INTO m FROM entreprises WHERE id = i.entreprise_id AND verifiee_le IS NOT NULL;
  RETURN jsonb_build_object(
    'titre', i.titre, 'langue', i.langue, 'message', i.message, 'resultat', i.resultat,
    'cree_le', i.cree_le, 'modifie_le', i.modifie_le, 'expire_le', p.expire_le,
    'auteur', (SELECT pseudo FROM profils WHERE id = i.auteur_id),
    'marque', CASE WHEN m.id IS NULL THEN NULL ELSE jsonb_build_object(
      'nom', m.nom, 'logo_chemin', m.logo_chemin, 'couleur_principale', m.couleur_principale, 'couleur_accent', m.couleur_accent,
      'site_web', m.site_web, 'telephone', m.telephone, 'email_contact', m.email_contact, 'ville', m.ville,
      'texte_accueil', m.texte_accueil) END);
END $$;

-- Export des données du membre (RGPD art. 20, 002) : avec ses itinéraires et son entreprise.
CREATE OR REPLACE FUNCTION mes_donnees() RETURNS jsonb
LANGUAGE sql SECURITY INVOKER STABLE AS $$
  SELECT jsonb_build_object(
    'profil', (SELECT to_jsonb(p) FROM profils p WHERE p.id = auth.uid()),
    'consentements', (SELECT coalesce(jsonb_agg(to_jsonb(c)), '[]') FROM consentements c WHERE c.membre_id = auth.uid()),
    'listes', (SELECT coalesce(jsonb_agg(jsonb_build_object('nom', l.nom, 'lieux',
                 (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM lieux_sauvegardes s WHERE s.liste_id = l.id))), '[]')
               FROM listes l WHERE l.membre_id = auth.uid()),
    'entreprise', (SELECT jsonb_build_object('nom', e.nom, 'role', m.role, 'depuis', m.ajoute_le)
                   FROM entreprise_membres m JOIN entreprises e ON e.id = m.entreprise_id WHERE m.membre_id = auth.uid()),
    'itineraires', (SELECT coalesce(jsonb_agg(jsonb_build_object('titre', i.titre, 'langue', i.langue, 'message', i.message,
                      'parametres', i.parametres, 'cree_le', i.cree_le, 'entreprise', i.entreprise_id IS NOT NULL)), '[]')
                    FROM itineraires i WHERE i.auteur_id = auth.uid()));
$$;

REVOKE ALL ON FUNCTION domaine_grand_public(text), domaine_coherent(text, text), mon_entreprise(), suis_proprietaire(uuid),
  creer_entreprise(text), mon_equipe(), creer_invitation(), invitation(text), rejoindre_entreprise(text), demander_code(uuid, text),
  verifier_code(text), valider_marque(uuid), itineraire_partage(text) FROM public, anon, authenticated;
GRANT EXECUTE ON FUNCTION domaine_grand_public(text), domaine_coherent(text, text), mon_entreprise(), suis_proprietaire(uuid),
  creer_entreprise(text), mon_equipe(), creer_invitation(), invitation(text), rejoindre_entreprise(text), verifier_code(text),
  valider_marque(uuid), itineraire_partage(text) TO authenticated;
GRANT EXECUTE ON FUNCTION itineraire_partage(text) TO anon;
GRANT EXECUTE ON FUNCTION demander_code(uuid, text) TO service_role;
GRANT EXECUTE ON FUNCTION mes_donnees() TO authenticated;

-- ---- Logos : bucket public « logos » (1 Mo, PNG ou WebP, jamais de SVG) ; seul un propriétaire écrit dans le dossier de son entreprise.
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
VALUES ('logos', 'logos', true, 1048576, ARRAY['image/png', 'image/webp']);
CREATE POLICY logos_voir ON storage.objects FOR SELECT TO authenticated
  USING (bucket_id = 'logos' AND (storage.foldername(name))[1] = mon_entreprise()::text);
CREATE POLICY logos_envoyer ON storage.objects FOR INSERT TO authenticated
  WITH CHECK (bucket_id = 'logos' AND (storage.foldername(name))[1] = mon_entreprise()::text AND suis_proprietaire(mon_entreprise()));
CREATE POLICY logos_effacer ON storage.objects FOR DELETE TO authenticated
  USING (bucket_id = 'logos' AND (storage.foldername(name))[1] = mon_entreprise()::text AND suis_proprietaire(mon_entreprise()));

NOTIFY pgrst, 'reload schema';  -- l'API voit tout de suite les nouvelles tables et fonctions

COMMIT;
