-- 023 — Suppression du compte d'un pro : ne bute plus sur ses itinéraires au nom de l'entreprise (trouvé à la recette de D097,
-- 13/12/2026). Après 006. Tout ou rien.
-- Un membre seul dans son entreprise ne pouvait plus supprimer son compte dès qu'un itinéraire était enregistré au nom de
-- l'entreprise : elle partait avec lui, l'itinéraire revenait à son auteur, puis perdait cet auteur avec le profil, et la base
-- refusait tout (un itinéraire a un auteur ou une entreprise, erreur 23514). Depuis D097, la personnalisation au premier envoi
-- crée ce cas pour chaque nouveau pro. Les itinéraires personnels sont désormais effacés après le sort de l'entreprise : ceux
-- qu'elle vient de rendre à leur auteur partent avec lui. Le reste de 006 est inchangé (entreprise gardée s'il reste un membre).
BEGIN;

CREATE OR REPLACE FUNCTION profil_avant_suppression() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE e uuid;
BEGIN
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
  DELETE FROM itineraires WHERE auteur_id = OLD.id AND entreprise_id IS NULL;   -- personnels, et ceux rendus par l'entreprise supprimée
  RETURN OLD;
END $$;

COMMIT;
