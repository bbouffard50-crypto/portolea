-- 012 — Retours des membres sur les itinéraires générés (D065, docs/ITINERAIRE.md §11). Après 004 et 006. Tout ou rien.
-- Un membre note le programme affiché (1 à 5), coche des raisons à choix fixes, signale des jours, écrit au plus 500 caractères.
-- On garde la demande (pour rejouer le calcul), un résumé du programme noté et les gestes de la session (escale changée,
-- variante, rythme, enregistrement). Rien d'autre sur le membre. Seul etl/retours_itineraires.py (clé de service) lit l'ensemble.
-- La liste des raisons vit dans la page et dans le script : la base ne vérifie que la forme des codes.
BEGIN;

CREATE TABLE itineraire_retours (
  id          bigserial PRIMARY KEY,
  membre_id   uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,   -- compte supprimé : ses retours partent avec lui
  note        smallint NOT NULL CHECK (note BETWEEN 1 AND 5),
  raisons     text[] NOT NULL DEFAULT '{}'
              CHECK (cardinality(raisons) <= 12 AND array_to_string(raisons, ',') ~ '^([a-z_]{3,30}(,|$))*$'),
  jours       smallint[] NOT NULL DEFAULT '{}' CHECK (cardinality(jours) <= 31),
  commentaire text CHECK (char_length(commentaire) <= 500),          -- jamais publié
  parametres  jsonb NOT NULL CHECK (jsonb_typeof(parametres) = 'object' AND pg_column_size(parametres) < 8000),
  programme   jsonb NOT NULL CHECK (jsonb_typeof(programme -> 'jours') = 'array' AND pg_column_size(programme) < 20000),
  signaux     jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(signaux) = 'object' AND pg_column_size(signaux) < 4000),
  cree_le     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX itineraire_retours_membre_idx ON itineraire_retours (membre_id, cree_le);

-- Le membre écrit le contenu ; l'auteur et la date sont posés ici. 20 retours par jour (quota_atteint, 004).
CREATE FUNCTION itineraire_retours_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid()) THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF;
  IF quota_atteint('itineraire_retours', 20) THEN RAISE EXCEPTION 'quota_atteint: 20 retours par jour'; END IF;
  NEW.membre_id := auth.uid(); NEW.cree_le := now();
  NEW.commentaire := nullif(btrim(NEW.commentaire), '');
  RETURN NEW;
END $$;
CREATE TRIGGER itineraire_retours_avant BEFORE INSERT ON itineraire_retours
  FOR EACH ROW EXECUTE FUNCTION itineraire_retours_avant();

-- Chacun lit, ajoute et supprime ses lignes ; personne ne les modifie ; rien pour les visiteurs.
ALTER TABLE itineraire_retours ENABLE ROW LEVEL SECURITY;
CREATE POLICY retours_lire ON itineraire_retours FOR SELECT TO authenticated USING (membre_id = auth.uid());
CREATE POLICY retours_ajouter ON itineraire_retours FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY retours_supprimer ON itineraire_retours FOR DELETE TO authenticated USING (membre_id = auth.uid());

REVOKE ALL ON itineraire_retours FROM anon, authenticated;
GRANT SELECT, DELETE ON itineraire_retours TO authenticated;
GRANT INSERT (note, raisons, jours, commentaire, parametres, programme, signaux) ON itineraire_retours TO authenticated;
GRANT USAGE ON SEQUENCE itineraire_retours_id_seq TO authenticated;
GRANT SELECT ON itineraire_retours TO service_role;   -- etl/retours_itineraires.py (010 : plus de droits d'office)

-- Export RGPD (002) : la version de 006 avait perdu les contributions de 004 ; elles reviennent, avec les retours.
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
    'signalements', (SELECT coalesce(jsonb_agg(to_jsonb(g)), '[]') FROM signalements g WHERE g.membre_id = auth.uid()),
    'entreprise', (SELECT jsonb_build_object('nom', e.nom, 'role', m.role, 'depuis', m.ajoute_le)
                   FROM entreprise_membres m JOIN entreprises e ON e.id = m.entreprise_id WHERE m.membre_id = auth.uid()),
    'itineraires', (SELECT coalesce(jsonb_agg(jsonb_build_object('titre', i.titre, 'langue', i.langue, 'message', i.message,
                      'parametres', i.parametres, 'cree_le', i.cree_le, 'entreprise', i.entreprise_id IS NOT NULL)), '[]')
                    FROM itineraires i WHERE i.auteur_id = auth.uid()),
    'retours_itineraires', (SELECT coalesce(jsonb_agg(to_jsonb(r) - 'membre_id'), '[]') FROM itineraire_retours r
                            WHERE r.membre_id = auth.uid()));
$$;
GRANT EXECUTE ON FUNCTION mes_donnees() TO authenticated;

COMMIT;
