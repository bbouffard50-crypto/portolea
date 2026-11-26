-- 008 — Parcours pro à l'inscription (D055 complété, docs/COMPTE-ENTREPRISE.md § Parcours pro). Après 007_flotte.sql. Tout ou rien.
-- L'analyse du site web devient un accord explicite (case décochée par défaut, preuve dans consentements) ; elle propose aussi
-- le logo, deux couleurs et les bases du loueur, que le propriétaire valide ; un e-mail prévient à la fin de l'analyse.
BEGIN;

-- Accord explicite : plus d'analyse sans que le pro ait coché la case. Les entreprises existantes gardent leur réglage.
ALTER TABLE entreprises ALTER COLUMN analyse_site SET DEFAULT false;
ALTER TABLE consentements DROP CONSTRAINT IF EXISTS consentements_document_check;
ALTER TABLE consentements ADD CONSTRAINT consentements_document_check
  CHECK (document IN ('cgu', 'confidentialite', 'age', 'alertes_email', 'analyse_site'));

-- Logo et couleurs trouvés sur le site : proposés par le script, repris ou ignorés par le propriétaire.
-- {logo_chemin, couleur_principale, couleur_accent, trouve_le} ; le logo est déjà dans le bucket « logos », dossier de l'entreprise.
ALTER TABLE entreprises ADD COLUMN marque_proposee jsonb
  CHECK (marque_proposee IS NULL OR (jsonb_typeof(marque_proposee) = 'object' AND pg_column_size(marque_proposee) < 2000));
GRANT UPDATE (marque_proposee) ON entreprises TO service_role;
GRANT UPDATE (marque_proposee) ON entreprises TO authenticated;  -- le propriétaire l'efface une fois reprise ou ignorée (RLS)

-- E-mail de fin d'analyse : une seule fois par analyse.
ALTER TABLE flotte_analyses ADD COLUMN notifie_le timestamptz;

-- Bases du loueur : un port ou une marina de Portolea (place.ext_key), proposé par le script ou ajouté par le propriétaire.
CREATE TABLE entreprise_bases (
  id            bigserial PRIMARY KEY,
  entreprise_id uuid NOT NULL REFERENCES entreprises(id) ON DELETE CASCADE,
  ext_key       text NOT NULL CHECK (char_length(ext_key) BETWEEN 3 AND 200),
  nom           text NOT NULL CHECK (char_length(nom) BETWEEN 2 AND 120),   -- nom du lieu au moment de l'ajout
  chemin        text CHECK (chemin ~ '^/[a-z]{2}/[a-z0-9/-]{1,200}$'),      -- page du lieu sur le site
  source        text NOT NULL DEFAULT 'manuel' CHECK (source IN ('site', 'manuel')),
  source_url    text CHECK (char_length(source_url) <= 300),
  statut        text NOT NULL DEFAULT 'propose' CHECK (statut IN ('propose', 'valide')),
  cree_le       timestamptz NOT NULL DEFAULT now(),
  UNIQUE (entreprise_id, ext_key)
);
ALTER TABLE entreprise_bases ENABLE ROW LEVEL SECURITY;
CREATE POLICY bases_lire ON entreprise_bases FOR SELECT TO authenticated USING (entreprise_id = mon_entreprise());
CREATE POLICY bases_ajouter ON entreprise_bases FOR INSERT TO authenticated WITH CHECK (suis_proprietaire(entreprise_id));
CREATE POLICY bases_modifier ON entreprise_bases FOR UPDATE TO authenticated USING (suis_proprietaire(entreprise_id)) WITH CHECK (suis_proprietaire(entreprise_id));
CREATE POLICY bases_supprimer ON entreprise_bases FOR DELETE TO authenticated USING (suis_proprietaire(entreprise_id));
REVOKE ALL ON entreprise_bases FROM anon, authenticated;
GRANT SELECT, DELETE ON entreprise_bases TO authenticated;
GRANT INSERT (entreprise_id, ext_key, nom, chemin, statut) ON entreprise_bases TO authenticated;
GRANT UPDATE (statut) ON entreprise_bases TO authenticated;
GRANT USAGE ON SEQUENCE entreprise_bases_id_seq TO authenticated;
GRANT SELECT, INSERT ON entreprise_bases TO service_role;
GRANT USAGE ON SEQUENCE entreprise_bases_id_seq TO service_role;

NOTIFY pgrst, 'reload schema';

COMMIT;
