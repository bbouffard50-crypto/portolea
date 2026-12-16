-- 026 — Lien vers une vidéo dans un avis ; le service refusé est nommé (incident du 16/12/2026). Après 025. Tout ou rien.
-- 1. avis.video : facultatif, https chez YouTube, Vimeo, Facebook, Instagram ou TikTok, 300 caractères au plus (même règle
--    que site/assets/avis.js, videoValide). Un avis avec vidéo passe toujours en relecture, même d'un contributeur de confiance.
-- 2. verifier_services nomme le service refusé (« service_inconnu: wifi »), pour que le formulaire dise lequel effacer.
-- Rappel : après toute évolution de site/referentiel.py, exécuter aussi db/seeds/valeurs_permises.sql (le 16/12, 44 valeurs
-- des ports manquaient en base : tout avis de port détaillé était refusé). Contrôle : python3 site/verifier_supabase.py.
BEGIN;

ALTER TABLE avis ADD COLUMN video text CONSTRAINT avis_video_check CHECK (video IS NULL OR (char_length(video) <= 300
  AND video ~* '^https://([a-z0-9-]+\.)*(youtube\.com|youtu\.be|vimeo\.com|facebook\.com|fb\.watch|instagram\.com|tiktok\.com)/[^\s<>"]+$'));
GRANT SELECT (video) ON avis TO anon;
GRANT INSERT (video), UPDATE (video) ON avis TO authenticated;

CREATE OR REPLACE FUNCTION verifier_services(p_services text[]) RETURNS void LANGUAGE plpgsql STABLE SET search_path = public AS $$  -- 017 : search_path fixé
DECLARE s text;
BEGIN
  SELECT x INTO s FROM unnest(p_services) x
   WHERE NOT EXISTS (SELECT 1 FROM valeurs_permises v WHERE v.bloc = 'services' AND v.valeur = x) LIMIT 1;
  IF s IS NOT NULL THEN RAISE EXCEPTION 'service_inconnu: %', s; END IF;
END $$;

CREATE OR REPLACE FUNCTION avis_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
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
  NEW.video := nullif(btrim(NEW.video), '');
  PERFORM verifier_valeurs('conditions', NEW.conditions);
  PERFORM verifier_valeurs('criteres', NEW.criteres);
  PERFORM verifier_valeurs('faits', NEW.faits);
  PERFORM verifier_services(NEW.services);
  NEW.statut := (CASE WHEN p.role IN ('confiance', 'moderateur', 'editeur', 'admin') AND filtre_automatique(NEW.texte)
                      AND NEW.video IS NULL
                      THEN 'publie' ELSE 'en_relecture' END)::contribution_statut;
  NEW.motif_refus := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL; NEW.modifie_le := now();
  RETURN NEW;
END $$;

COMMIT;
