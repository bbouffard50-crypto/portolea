-- 028 — Mes bateaux : la flotte ouverte aux particuliers (D120, bourse aux équipiers lot 1, docs/BOURSE-EQUIPIERS.md § 4.2).
-- Une ligne de flotte appartient à une entreprise (Ma flotte, D055) ou à un membre (Mes bateaux), jamais aux deux. Le membre
-- ajoute la fiche publique de son bateau ; les papiers (immatriculation, HIN, MMSI, propriétaire, assurance) restent sur son
-- appareil (D099) et n'ont aucune colonne ici. Rien n'est public dans ce lot : les annonces (lot 2) montreront la fiche.
-- Le bateau par défaut du membre se recopie dans profils.bateau, que lisent les avis et le générateur d'itinéraire.
-- Après 025_lieux.sql (port d'attache rattaché par rattacher_lieu). Tester avec db/essais/028_pglite.mjs. Tout ou rien.
BEGIN;

ALTER TABLE flotte ALTER COLUMN entreprise_id DROP NOT NULL;
ALTER TABLE flotte
  ADD COLUMN membre_id  uuid REFERENCES profils(id) ON DELETE CASCADE,
  ADD COLUMN nom        text CHECK (char_length(nom) BETWEEN 1 AND 60),           -- facultatif
  ADD COLUMN pavillon   text CHECK (pavillon ~ '^[A-Z]{2}$'),                     -- code pays ISO
  ADD COLUMN usage      text CHECK (usage IN ('prive', 'location', 'commerce')),  -- dira si une annonce peut être payante (lot 7)
  ADD COLUMN ext_key    text,                                                     -- port d'attache : clé d'une fiche Portolea
  ADD COLUMN lieu_id    uuid REFERENCES lieux(id),                                -- déduit de ext_key (D103)
  ADD COLUMN par_defaut boolean NOT NULL DEFAULT false,
  ADD CONSTRAINT flotte_un_titulaire CHECK ((entreprise_id IS NULL) <> (membre_id IS NULL)),
  ADD CONSTRAINT flotte_defaut_membre CHECK (NOT par_defaut OR membre_id IS NOT NULL);
CREATE INDEX flotte_membre_idx ON flotte (membre_id) WHERE membre_id IS NOT NULL;
CREATE UNIQUE INDEX flotte_un_defaut_idx ON flotte (membre_id) WHERE par_defaut;
CREATE TRIGGER flotte_lieu BEFORE INSERT OR UPDATE ON flotte FOR EACH ROW EXECUTE FUNCTION rattacher_lieu();

-- Fiche d'un bateau de membre : clés connues seulement, nombres bornés, cases oui/non. Elle sera publique sur les annonces.
CREATE FUNCTION fiche_bateau_valide(f jsonb) RETURNS boolean LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE k text; v jsonb;
BEGIN
  FOR k, v IN SELECT * FROM jsonb_each(f) LOOP
    IF k IN ('cabines', 'couchettes', 'salles_eau', 'radeau_places') THEN
      IF jsonb_typeof(v) <> 'number' OR v::numeric <> trunc(v::numeric) OR v::numeric NOT BETWEEN 0 AND 30 THEN RETURN false; END IF;
    ELSIF k = 'largeur_m' THEN
      IF jsonb_typeof(v) <> 'number' OR v::numeric NOT BETWEEN 1 AND 20 THEN RETURN false; END IF;
    ELSIF k = 'categorie_ce' THEN
      IF v #>> '{}' NOT IN ('A', 'B', 'C', 'D') OR jsonb_typeof(v) <> 'string' THEN RETURN false; END IF;
    ELSIF k IN ('balise', 'ais', 'vhf_asn', 'lignes_vie', 'dessalinisateur', 'annexe', 'solaire', 'eolienne', 'groupe', 'internet') THEN
      IF jsonb_typeof(v) <> 'boolean' THEN RETURN false; END IF;
    ELSE
      RETURN false;
    END IF;
  END LOOP;
  RETURN true;
END $$;
ALTER TABLE flotte ADD CONSTRAINT flotte_fiche_membre CHECK (membre_id IS NULL OR fiche_bateau_valide(fiche));

-- Avant écriture : cinq bateaux par membre au plus ; le premier devient le bateau par défaut ; un nouveau défaut remplace l'ancien.
CREATE FUNCTION flotte_membre_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF NEW.membre_id IS NULL THEN RETURN NEW; END IF;
  IF TG_OP = 'INSERT' THEN
    IF (SELECT count(*) FROM flotte WHERE membre_id = NEW.membre_id) >= 5 THEN RAISE EXCEPTION 'quota_bateaux'; END IF;
    NEW.statut := 'valide';   -- un membre n'a rien à faire valider : il saisit lui-même
    IF NOT EXISTS (SELECT 1 FROM flotte WHERE membre_id = NEW.membre_id) THEN NEW.par_defaut := true; END IF;
  END IF;
  IF NEW.par_defaut THEN
    UPDATE flotte SET par_defaut = false WHERE membre_id = NEW.membre_id AND par_defaut AND id IS DISTINCT FROM NEW.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER flotte_membre_avant BEFORE INSERT OR UPDATE OF par_defaut ON flotte FOR EACH ROW EXECUTE FUNCTION flotte_membre_avant();

-- Après écriture : le bateau par défaut se recopie dans profils.bateau (avis, générateur) ; s'il est retiré, le plus récent le remplace.
CREATE FUNCTION flotte_membre_apres() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE m uuid := coalesce(NEW.membre_id, OLD.membre_id); b flotte;
BEGIN
  IF m IS NULL THEN RETURN NULL; END IF;
  IF TG_OP = 'DELETE' AND OLD.par_defaut THEN
    UPDATE flotte SET par_defaut = true WHERE id = (SELECT id FROM flotte WHERE membre_id = m ORDER BY cree_le DESC, id DESC LIMIT 1);
  END IF;
  SELECT * INTO b FROM flotte WHERE membre_id = m AND par_defaut;
  UPDATE profils SET bateau = CASE WHEN b.id IS NULL THEN NULL ELSE jsonb_strip_nulls(jsonb_build_object(
      'nom', b.nom, 'type', CASE WHEN b.type = 'cata' THEN 'catamaran' WHEN b.type = 'mono' THEN 'voilier' ELSE 'moteur' END,
      'longueur_m', b.longueur_m, 'tirant_eau_m', b.tirant_m)) END
    WHERE id = m;
  RETURN NULL;
END $$;
CREATE TRIGGER flotte_membre_apres AFTER INSERT OR UPDATE OR DELETE ON flotte FOR EACH ROW EXECUTE FUNCTION flotte_membre_apres();
REVOKE EXECUTE ON FUNCTION flotte_membre_avant(), flotte_membre_apres() FROM public, anon, authenticated;

-- Le membre voit et gère ses bateaux, personne d'autre (les annonces les montreront par une vue, lot 2).
CREATE POLICY flotte_membre_lire ON flotte FOR SELECT TO authenticated USING (membre_id = auth.uid());
CREATE POLICY flotte_membre_ajouter ON flotte FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid() AND entreprise_id IS NULL);
CREATE POLICY flotte_membre_modifier ON flotte FOR UPDATE TO authenticated USING (membre_id = auth.uid()) WITH CHECK (membre_id = auth.uid());
CREATE POLICY flotte_membre_supprimer ON flotte FOR DELETE TO authenticated USING (membre_id = auth.uid());
GRANT INSERT (membre_id, nom, pavillon, usage, ext_key, par_defaut) ON flotte TO authenticated;
GRANT UPDATE (nom, pavillon, usage, ext_key, par_defaut) ON flotte TO authenticated;

-- Export des données (RGPD art. 20) : 012 plus les bateaux du membre ; search_path de 017 repris.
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
                WHERE b.membre_id = auth.uid()));
$$;

NOTIFY pgrst, 'reload schema';

COMMIT;
