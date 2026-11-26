-- 007 — Flotte des entreprises (D055, docs/COMPTE-ENTREPRISE.md § Flotte). Après 006_entreprises.sql. Tout ou rien.
-- Le script etl/flotte_entreprise.py (clé de service) lit la file flotte_analyses, parcourt le site web déclaré et propose des
-- bateaux (modèle, année, fiche) ; le pro les valide. Rien d'autre n'est repris du site : ni photo, ni nom de bateau, ni texte.
BEGIN;

-- Le propriétaire active ou coupe l'analyse de son site (active par défaut).
ALTER TABLE entreprises ADD COLUMN analyse_site boolean NOT NULL DEFAULT true;
GRANT UPDATE (analyse_site) ON entreprises TO authenticated;

CREATE TABLE flotte (
  id            bigserial PRIMARY KEY,
  entreprise_id uuid NOT NULL REFERENCES entreprises(id) ON DELETE CASCADE,
  modele_cle    text CHECK (modele_cle ~ '^[a-z0-9-]{2,60}$'),  -- clé de site/contenu/modeles-bateaux.json ; nulle hors catalogue
  modele        text NOT NULL CHECK (char_length(modele) BETWEEN 2 AND 80),
  annee         smallint CHECK (annee BETWEEN 1970 AND 2100),
  type          text NOT NULL CHECK (type IN ('cata', 'mono', 'moteur_lent', 'moteur_semi', 'moteur_rapide')),
  longueur_m    numeric(4,1) CHECK (longueur_m BETWEEN 4 AND 60),
  tirant_m      numeric(3,2) CHECK (tirant_m BETWEEN 0.2 AND 6),
  fiche         jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(fiche) = 'object' AND pg_column_size(fiche) < 4000),
  source        text NOT NULL DEFAULT 'manuel' CHECK (source IN ('site', 'manuel')),
  source_url    text CHECK (char_length(source_url) <= 300),
  statut        text NOT NULL DEFAULT 'propose' CHECK (statut IN ('propose', 'valide')),
  cree_le       timestamptz NOT NULL DEFAULT now(),
  modifie_le    timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX flotte_modele_annee_idx ON flotte (entreprise_id, lower(modele), coalesce(annee, 0));

-- File des analyses : une demande en attente au plus par entreprise, trois par jour.
CREATE TABLE flotte_analyses (
  id            bigserial PRIMARY KEY,
  entreprise_id uuid NOT NULL REFERENCES entreprises(id) ON DELETE CASCADE,
  demande_par   uuid REFERENCES profils(id) ON DELETE SET NULL,
  demande_le    timestamptz NOT NULL DEFAULT now(),
  statut        text NOT NULL DEFAULT 'a_faire' CHECK (statut IN ('a_faire', 'en_cours', 'fini', 'erreur')),
  fini_le       timestamptz,
  pages         smallint,
  trouves       smallint,
  message       text CHECK (char_length(message) <= 300)
);
CREATE INDEX flotte_analyses_idx ON flotte_analyses (entreprise_id, demande_le DESC);

ALTER TABLE flotte ENABLE ROW LEVEL SECURITY;
ALTER TABLE flotte_analyses ENABLE ROW LEVEL SECURITY;
-- L'équipe voit la flotte et les analyses ; le propriétaire ajoute, corrige, valide et supprime les bateaux.
CREATE POLICY flotte_lire ON flotte FOR SELECT TO authenticated USING (entreprise_id = mon_entreprise());
CREATE POLICY flotte_ajouter ON flotte FOR INSERT TO authenticated WITH CHECK (suis_proprietaire(entreprise_id));
CREATE POLICY flotte_modifier ON flotte FOR UPDATE TO authenticated USING (suis_proprietaire(entreprise_id)) WITH CHECK (suis_proprietaire(entreprise_id));
CREATE POLICY flotte_supprimer ON flotte FOR DELETE TO authenticated USING (suis_proprietaire(entreprise_id));
CREATE POLICY analyses_lire ON flotte_analyses FOR SELECT TO authenticated USING (entreprise_id = mon_entreprise());

REVOKE ALL ON flotte, flotte_analyses FROM anon, authenticated;
GRANT SELECT, DELETE ON flotte TO authenticated;
GRANT INSERT (entreprise_id, modele_cle, modele, annee, type, longueur_m, tirant_m, fiche, statut) ON flotte TO authenticated;
GRANT UPDATE (modele_cle, modele, annee, type, longueur_m, tirant_m, fiche, statut) ON flotte TO authenticated;
GRANT USAGE ON SEQUENCE flotte_id_seq TO authenticated;
GRANT SELECT ON flotte_analyses TO authenticated;
-- Le script passe par la clé de service : droits écrits ici plutôt que supposés.
GRANT SELECT ON entreprises TO service_role;
GRANT SELECT, INSERT, UPDATE ON flotte, flotte_analyses TO service_role;
GRANT USAGE ON SEQUENCE flotte_id_seq, flotte_analyses_id_seq TO service_role;
CREATE TRIGGER flotte_modifie BEFORE UPDATE ON flotte FOR EACH ROW EXECUTE FUNCTION toucher_modifie_le();

-- Mettre une analyse en file (tout membre de l'équipe : « mes bateaux n'y sont pas ») ; renvoie celle qui attend déjà s'il y en a une.
CREATE FUNCTION demander_analyse_flotte() RETURNS bigint LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE e entreprises; n bigint;
BEGIN
  SELECT * INTO e FROM entreprises WHERE id = mon_entreprise();
  IF NOT FOUND THEN RAISE EXCEPTION 'Rejoignez ou créez d’abord une entreprise.'; END IF;
  IF NOT e.analyse_site THEN RAISE EXCEPTION 'La recherche de la flotte sur votre site est désactivée (Mon entreprise › Ma flotte).'; END IF;
  IF e.site_web IS NULL THEN RAISE EXCEPTION 'Indiquez d’abord le site web de l’entreprise.'; END IF;
  SELECT id INTO n FROM flotte_analyses WHERE entreprise_id = e.id AND statut IN ('a_faire', 'en_cours');
  IF FOUND THEN RETURN n; END IF;
  IF (SELECT count(*) FROM flotte_analyses WHERE entreprise_id = e.id AND demande_le > now() - interval '1 day') >= 3 THEN
    RAISE EXCEPTION 'Trois analyses par jour au plus : réessayez demain, ou ajoutez vos bateaux à la main.';
  END IF;
  INSERT INTO flotte_analyses (entreprise_id, demande_par) VALUES (e.id, auth.uid()) RETURNING id INTO n;
  RETURN n;
END $$;

-- Analyse au lancement : site web déclaré ou changé, ou analyse réactivée.
CREATE FUNCTION entreprise_analyse_auto() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF NEW.analyse_site AND NEW.site_web IS NOT NULL
     AND (NEW.site_web IS DISTINCT FROM OLD.site_web OR NOT OLD.analyse_site)
     AND NOT EXISTS (SELECT 1 FROM flotte_analyses WHERE entreprise_id = NEW.id AND statut IN ('a_faire', 'en_cours')) THEN
    INSERT INTO flotte_analyses (entreprise_id, demande_par) VALUES (NEW.id, auth.uid());
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER entreprises_analyse AFTER UPDATE OF site_web, analyse_site ON entreprises FOR EACH ROW EXECUTE FUNCTION entreprise_analyse_auto();

REVOKE ALL ON FUNCTION demander_analyse_flotte() FROM public, anon, authenticated;
GRANT EXECUTE ON FUNCTION demander_analyse_flotte() TO authenticated;

NOTIFY pgrst, 'reload schema';

COMMIT;
