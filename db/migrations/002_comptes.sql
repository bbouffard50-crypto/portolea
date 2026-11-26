-- 002 — Comptes membres (D038, docs/ESPACE-USER.md) : profil, consentements, lieux sauvegardés, suppression du compte.
-- À exécuter une fois dans l'éditeur SQL d'un projet Supabase (docs/SUPABASE.md). Tout ou rien : en cas d'erreur, rien n'est créé.
-- Connexion uniquement par un fournisseur tiers : aucun mot de passe ici.
BEGIN;

CREATE TABLE profils (
  id            uuid PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
  pseudo        text NOT NULL CHECK (char_length(pseudo) BETWEEN 3 AND 30),  -- unique sans tenir compte de la casse (index)
  langue        char(2) NOT NULL DEFAULT 'fr',
  role          text NOT NULL DEFAULT 'membre' CHECK (role IN ('membre', 'confiance', 'moderateur', 'editeur', 'admin')),
  bateau        jsonb,                                  -- facultatif : {nom, type, longueur_m, tirant_eau_m}
  unites        jsonb NOT NULL DEFAULT '{"longueur":"m","vitesse":"nd"}',
  avatar_url    text,                                   -- repris du fournisseur seulement si le membre le demande
  alertes_email boolean NOT NULL DEFAULT false,         -- opt-in : réponse à mes avis
  cgu_version   text NOT NULL,                          -- version des CGU acceptée (ex. '2026-11')
  cree_le       timestamptz NOT NULL DEFAULT now(),
  modifie_le    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX profils_pseudo_idx ON profils (lower(pseudo));

-- Preuve du consentement : document, version, date. Jamais d'adresse IP.
CREATE TABLE consentements (
  id        bigserial PRIMARY KEY,
  membre_id uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  document  text NOT NULL CHECK (document IN ('cgu', 'confidentialite', 'age', 'alertes_email')),
  version   text NOT NULL,
  accepte   boolean NOT NULL DEFAULT true,
  date      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX consentements_membre_idx ON consentements (membre_id);

-- Lieux sauvegardés, en listes nommées (« Prochaine croisière »…). Le lieu est désigné par son ext_key (place.ext_key).
CREATE TABLE listes (
  id        bigserial PRIMARY KEY,
  membre_id uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  nom       text NOT NULL CHECK (char_length(nom) BETWEEN 1 AND 60),
  cree_le   timestamptz NOT NULL DEFAULT now(),
  UNIQUE (membre_id, nom)
);
CREATE TABLE lieux_sauvegardes (
  liste_id  bigint NOT NULL REFERENCES listes(id) ON DELETE CASCADE,
  ext_key   text NOT NULL,
  note      text CHECK (char_length(note) <= 500),
  ajoute_le timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (liste_id, ext_key)
);

-- Chacun ne lit et n'écrit que ses lignes. Le pseudo est public (affiché sur les avis) : lecture ouverte des seuls pseudo et role.
ALTER TABLE profils ENABLE ROW LEVEL SECURITY;
ALTER TABLE consentements ENABLE ROW LEVEL SECURITY;
ALTER TABLE listes ENABLE ROW LEVEL SECURITY;
ALTER TABLE lieux_sauvegardes ENABLE ROW LEVEL SECURITY;

CREATE POLICY profils_moi ON profils FOR ALL TO authenticated USING (id = auth.uid()) WITH CHECK (id = auth.uid());
-- Preuve du consentement : le membre ajoute et lit, il ne modifie ni n'efface (l'effacement vient de la suppression du compte).
CREATE POLICY consentements_lire ON consentements FOR SELECT TO authenticated USING (membre_id = auth.uid());
CREATE POLICY consentements_ajouter ON consentements FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY listes_moi ON listes FOR ALL TO authenticated USING (membre_id = auth.uid()) WITH CHECK (membre_id = auth.uid());
CREATE POLICY lieux_moi ON lieux_sauvegardes FOR ALL TO authenticated
  USING (EXISTS (SELECT 1 FROM listes l WHERE l.id = liste_id AND l.membre_id = auth.uid()))
  WITH CHECK (EXISTS (SELECT 1 FROM listes l WHERE l.id = liste_id AND l.membre_id = auth.uid()));

-- Droits explicites : le projet ne donne pas d'accès automatique aux nouvelles tables (réglage Supabase par défaut depuis 2026).
-- Le membre n'écrit ni son rôle (posé par un admin) ni les dates ; les visiteurs n'ont rien ; RLS restreint ensuite aux lignes du membre.
REVOKE ALL ON profils, consentements, listes, lieux_sauvegardes FROM anon, authenticated;
GRANT SELECT, DELETE ON profils TO authenticated;
GRANT INSERT (id, pseudo, langue, bateau, unites, avatar_url, alertes_email, cgu_version) ON profils TO authenticated;
GRANT UPDATE (pseudo, langue, bateau, unites, avatar_url, alertes_email, cgu_version) ON profils TO authenticated;
GRANT SELECT, INSERT ON consentements TO authenticated;
GRANT SELECT, INSERT, UPDATE, DELETE ON listes, lieux_sauvegardes TO authenticated;
GRANT USAGE ON SEQUENCE consentements_id_seq, listes_id_seq TO authenticated;

-- Pseudo et rôle lisibles par tous (signature des avis), sans le reste du profil. La vue lit avec les droits de son
-- propriétaire, donc par-dessus RLS : c'est voulu, elle n'expose que ces quatre colonnes (avertissement attendu du conseiller Supabase).
CREATE VIEW membres_publics AS SELECT id, pseudo, role, avatar_url FROM profils;
GRANT SELECT ON membres_publics TO anon, authenticated;

-- Suppression du compte par le membre lui-même (docs/ESPACE-USER.md §5) : supprime auth.users, les cascades font le reste ;
-- les tables d'avis, photos, suggestions référenceront profils(id) ON DELETE SET NULL (« membre supprimé »).
CREATE FUNCTION supprimer_mon_compte() RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = public, auth AS $$
  DELETE FROM auth.users WHERE id = auth.uid();
$$;
REVOKE ALL ON FUNCTION supprimer_mon_compte() FROM public;
GRANT EXECUTE ON FUNCTION supprimer_mon_compte() TO authenticated;

-- Export des données du membre (RGPD art. 20) : tout ce que Portolea garde de lui, en un JSON.
CREATE FUNCTION mes_donnees() RETURNS jsonb
LANGUAGE sql SECURITY INVOKER STABLE AS $$
  SELECT jsonb_build_object(
    'profil', (SELECT to_jsonb(p) FROM profils p WHERE p.id = auth.uid()),
    'consentements', (SELECT coalesce(jsonb_agg(to_jsonb(c)), '[]') FROM consentements c WHERE c.membre_id = auth.uid()),
    'listes', (SELECT coalesce(jsonb_agg(jsonb_build_object('nom', l.nom, 'lieux',
                 (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM lieux_sauvegardes s WHERE s.liste_id = l.id))), '[]')
               FROM listes l WHERE l.membre_id = auth.uid()));
$$;
GRANT EXECUTE ON FUNCTION mes_donnees() TO authenticated;

CREATE FUNCTION toucher_modifie_le() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN NEW.modifie_le = now(); RETURN NEW; END $$;
CREATE TRIGGER profils_modifie BEFORE UPDATE ON profils FOR EACH ROW EXECUTE FUNCTION toucher_modifie_le();

COMMIT;
