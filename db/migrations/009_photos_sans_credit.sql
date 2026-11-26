-- 009 — Photos des membres sans nom d'auteur (D061, fondateur, 26/11/2026). Après 004_avis.sql. Tout ou rien.
-- Seules les photos reprises sous licence libre portent un crédit (exigé par leur licence) ; celles des membres s'affichent
-- sans nom. La colonne credit (pseudo copié à l'envoi, gardé après la suppression du compte et lisible par anon) disparaît.
BEGIN;

-- Le déclencheur de 004 sans la colonne credit : à remplacer avant de la supprimer, sinon chaque envoi échoue.
CREATE OR REPLACE FUNCTION photos_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
BEGIN
  IF TG_OP = 'UPDATE' AND est_moderateur() AND OLD.membre_id IS DISTINCT FROM auth.uid() THEN
    IF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.chemin <> OLD.chemin OR NEW.cree_le <> OLD.cree_le THEN
      RAISE EXCEPTION 'colonne_reservee';
    END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN NEW.modere_par := auth.uid(); NEW.modere_le := now(); END IF;
    RETURN NEW;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid()) THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF;
  IF TG_OP = 'INSERT' THEN
    IF quota_atteint('photos', 20) THEN RAISE EXCEPTION 'quota_atteint: 20 photos par jour'; END IF;
    IF NEW.chemin !~ ('^' || auth.uid()::text || '/[A-Za-z0-9_-]+\.webp$') THEN RAISE EXCEPTION 'chemin_invalide'; END IF;
    NEW.membre_id := auth.uid(); NEW.cree_le := now();
  ELSIF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.ext_key <> OLD.ext_key OR NEW.chemin <> OLD.chemin
     OR NEW.cree_le <> OLD.cree_le OR NEW.largeur <> OLD.largeur OR NEW.hauteur <> OLD.hauteur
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

-- Le droit de lecture d'anon sur la colonne part avec elle.
ALTER TABLE photos DROP COLUMN IF EXISTS credit;

COMMIT;
