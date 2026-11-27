-- 015 — Proposer un lieu (D077) : la clé contenu.autres_noms, envoyée par proposer.js depuis le lot 6 de D042, était refusée
-- (champ_inconnu) par le déclencheur de 004. Même fonction, une clé de plus (texte de 120 caractères au plus). Après 004.
-- Un quai proposé arrive comme un port (type_lieu = port_marina, contenu.port.genre = quai) : rien à changer pour lui.
BEGIN;

CREATE OR REPLACE FUNCTION suggestions_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE bloc text;
BEGIN
  IF TG_OP = 'UPDATE' AND est_moderateur() AND OLD.membre_id IS DISTINCT FROM auth.uid() THEN
    IF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.cree_le <> OLD.cree_le THEN RAISE EXCEPTION 'colonne_reservee'; END IF;
    IF NEW.statut IS DISTINCT FROM OLD.statut THEN NEW.modere_par := auth.uid(); NEW.modere_le := now(); END IF;
    RETURN NEW;
  END IF;
  IF NOT EXISTS (SELECT 1 FROM profils WHERE id = auth.uid()) THEN RAISE EXCEPTION 'inscription_non_finalisee'; END IF;
  IF TG_OP = 'INSERT' THEN
    IF quota_atteint('suggestions', 10) THEN RAISE EXCEPTION 'quota_atteint: 10 suggestions par jour'; END IF;
    NEW.membre_id := auth.uid(); NEW.cree_le := now();
  ELSIF NEW.membre_id IS DISTINCT FROM OLD.membre_id OR NEW.cree_le <> OLD.cree_le OR NEW.genre <> OLD.genre
     OR NEW.statut IS DISTINCT FROM OLD.statut OR NEW.motif_refus IS DISTINCT FROM OLD.motif_refus
     OR NEW.modere_par IS DISTINCT FROM OLD.modere_par OR NEW.modere_le IS DISTINCT FROM OLD.modere_le
     OR NEW.place_ext_key IS DISTINCT FROM OLD.place_ext_key THEN
    RAISE EXCEPTION 'colonne_reservee';
  END IF;
  IF NEW.genre = 'ajout' AND NEW.type_lieu NOT IN ('mouillage', 'port_marina', 'plongee_spot') THEN
    RAISE EXCEPTION 'type_hors_mvp';
  END IF;
  IF jsonb_typeof(NEW.contenu) <> 'object' THEN RAISE EXCEPTION 'valeurs_invalides: contenu'; END IF;
  IF EXISTS (SELECT 1 FROM jsonb_object_keys(NEW.contenu) k
             WHERE k NOT IN ('criteres', 'conditions', 'faits', 'services', 'port', 'modification', 'autres_noms')) THEN
    RAISE EXCEPTION 'champ_inconnu: contenu';
  END IF;
  FOREACH bloc IN ARRAY ARRAY['criteres', 'conditions', 'faits'] LOOP
    IF NEW.contenu ? bloc THEN PERFORM verifier_valeurs(bloc, NEW.contenu -> bloc); END IF;
  END LOOP;
  IF NEW.contenu ? 'services' THEN
    PERFORM verifier_services(ARRAY(SELECT jsonb_array_elements_text(NEW.contenu -> 'services')));
  END IF;
  IF NEW.contenu ? 'autres_noms' AND (jsonb_typeof(NEW.contenu -> 'autres_noms') <> 'string' OR char_length(NEW.contenu ->> 'autres_noms') > 120) THEN
    RAISE EXCEPTION 'valeurs_invalides: autres_noms';
  END IF;
  NEW.texte := nullif(btrim(NEW.texte), '');
  NEW.statut := 'en_relecture'; NEW.motif_refus := NULL; NEW.modere_par := NULL; NEW.modere_le := NULL; NEW.place_ext_key := NULL;
  RETURN NEW;
END $$;

COMMIT;
