-- 025 : table des lieux à identifiant stable, contributions des membres rattachées par lieu_id (D103, audit D100 P-S2).
-- Jusqu'ici avis, photos, suggestions, lieux sauvegardés et bases des loueurs désignaient le lieu par son ext_key, texte
-- libre sans contrôle : un membre pouvait écrire sur une clé inexistante, et une clé qui change orphelinait les contributions.
-- L'identifiant vient de site/lieux_ids.py (UUID déterministe de la clé d'origine, alias dans data/ref/lieux-alias.csv) ;
-- etl/lieux_base.py remplit la table et la tient à jour avant chaque publication en production (construire.yml).
-- Les colonnes ext_key restent : les pages et l'app écrivent toujours la clé, la base en déduit lieu_id et refuse une clé
-- inconnue ; les lectures passent par lieu_id. Tester avec db/essais/025_pglite.mjs avant d'exécuter.
-- Exécution : remplacer la ligne « -- DONNÉES » par la sortie de « python3 etl/lieux_base.py --sql », tout coller d'un bloc.
BEGIN;

CREATE TABLE lieux (
  id       uuid PRIMARY KEY,
  ext_key  text NOT NULL UNIQUE CHECK (char_length(ext_key) BETWEEN 3 AND 200),
  nom      text NOT NULL CHECK (char_length(nom) BETWEEN 1 AND 200),
  type     text NOT NULL CHECK (type ~ '^[a-z_]{2,30}$'),
  pays     text NOT NULL CHECK (pays ~ '^[A-Z]{2}$'),
  lat      double precision CHECK (lat BETWEEN -90 AND 90),
  lon      double precision CHECK (lon BETWEEN -180 AND 180),
  actif    boolean NOT NULL DEFAULT true,   -- faux : dépublié ou sorti des sources ; la ligne reste pour ses contributions
  maj      timestamptz NOT NULL DEFAULT now()
);
CREATE FUNCTION lieux_maj() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN NEW.maj := now(); RETURN NEW; END $$;
CREATE TRIGGER lieux_maj BEFORE UPDATE ON lieux FOR EACH ROW EXECUTE FUNCTION lieux_maj();
ALTER TABLE lieux ENABLE ROW LEVEL SECURITY;
CREATE POLICY lieux_lecture ON lieux FOR SELECT USING (true);
GRANT SELECT ON lieux TO anon, authenticated;
GRANT SELECT, INSERT, UPDATE ON lieux TO service_role;   -- etl/lieux_base.py ; jamais de DELETE

-- DONNÉES

ALTER TABLE avis              ADD COLUMN lieu_id uuid REFERENCES lieux(id);
ALTER TABLE photos            ADD COLUMN lieu_id uuid REFERENCES lieux(id);
ALTER TABLE suggestions       ADD COLUMN lieu_id uuid REFERENCES lieux(id);   -- NULL pour un ajout
ALTER TABLE lieux_sauvegardes ADD COLUMN lieu_id uuid REFERENCES lieux(id);
ALTER TABLE entreprise_bases  ADD COLUMN lieu_id uuid REFERENCES lieux(id);

-- Rattachement de l'existant ; les déclencheurs des membres (auteur, quotas, alertes) sont coupés le temps de la mise à jour.
ALTER TABLE avis DISABLE TRIGGER USER;
UPDATE avis a SET lieu_id = l.id FROM lieux l WHERE l.ext_key = a.ext_key;
ALTER TABLE avis ENABLE TRIGGER USER;
ALTER TABLE photos DISABLE TRIGGER USER;
UPDATE photos p SET lieu_id = l.id FROM lieux l WHERE l.ext_key = p.ext_key;
ALTER TABLE photos ENABLE TRIGGER USER;
ALTER TABLE suggestions DISABLE TRIGGER USER;
UPDATE suggestions s SET lieu_id = l.id FROM lieux l WHERE l.ext_key = s.ext_key;
ALTER TABLE suggestions ENABLE TRIGGER USER;
ALTER TABLE lieux_sauvegardes DISABLE TRIGGER USER;
UPDATE lieux_sauvegardes s SET lieu_id = l.id FROM lieux l WHERE l.ext_key = s.ext_key;
ALTER TABLE lieux_sauvegardes ENABLE TRIGGER USER;
ALTER TABLE entreprise_bases DISABLE TRIGGER USER;
UPDATE entreprise_bases b SET lieu_id = l.id FROM lieux l WHERE l.ext_key = b.ext_key;
ALTER TABLE entreprise_bases ENABLE TRIGGER USER;

-- À l'écriture : lieu_id se déduit de la clé envoyée, une clé inconnue est refusée ; ensuite il ne bouge plus, même si la
-- clé du lieu change (lieux.ext_key mis à jour par etl/lieux_base.py), sauf quand la ligne change elle-même de clé.
CREATE FUNCTION rattacher_lieu() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF TG_OP = 'UPDATE' AND NEW.ext_key IS NOT DISTINCT FROM OLD.ext_key THEN
    NEW.lieu_id := OLD.lieu_id;
    RETURN NEW;
  END IF;
  IF NEW.ext_key IS NULL THEN
    NEW.lieu_id := NULL;
    RETURN NEW;
  END IF;
  SELECT id INTO NEW.lieu_id FROM lieux WHERE ext_key = NEW.ext_key;
  IF NEW.lieu_id IS NULL THEN RAISE EXCEPTION 'lieu_inconnu'; END IF;
  RETURN NEW;
END $$;
REVOKE EXECUTE ON FUNCTION rattacher_lieu() FROM PUBLIC;
CREATE TRIGGER avis_lieu BEFORE INSERT OR UPDATE ON avis FOR EACH ROW EXECUTE FUNCTION rattacher_lieu();
CREATE TRIGGER photos_lieu BEFORE INSERT OR UPDATE ON photos FOR EACH ROW EXECUTE FUNCTION rattacher_lieu();
CREATE TRIGGER suggestions_lieu BEFORE INSERT OR UPDATE ON suggestions FOR EACH ROW EXECUTE FUNCTION rattacher_lieu();
CREATE TRIGGER lieux_sauvegardes_lieu BEFORE INSERT OR UPDATE ON lieux_sauvegardes FOR EACH ROW EXECUTE FUNCTION rattacher_lieu();
CREATE TRIGGER entreprise_bases_lieu BEFORE INSERT OR UPDATE ON entreprise_bases FOR EACH ROW EXECUTE FUNCTION rattacher_lieu();

-- Un avis par membre et par lieu, un lieu une fois par liste : vrai aussi après un changement de clé.
CREATE UNIQUE INDEX avis_membre_lieu_uniq ON avis (membre_id, lieu_id);
CREATE UNIQUE INDEX lieux_sauvegardes_liste_lieu_uniq ON lieux_sauvegardes (liste_id, lieu_id);
CREATE INDEX avis_lieu_id_idx ON avis (lieu_id, statut, cree_le DESC);
CREATE INDEX photos_lieu_id_idx ON photos (lieu_id, statut);
CREATE INDEX suggestions_lieu_id_idx ON suggestions (lieu_id);
CREATE INDEX lieux_sauvegardes_lieu_id_idx ON lieux_sauvegardes (lieu_id);
CREATE INDEX entreprise_bases_lieu_id_idx ON entreprise_bases (lieu_id);

-- Lecture publique des avis et photos publiés : la colonne s'ajoute à celles que voit anon (004).
GRANT SELECT (lieu_id) ON avis, photos TO anon;

COMMIT;
