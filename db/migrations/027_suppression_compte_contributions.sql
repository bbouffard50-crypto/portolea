-- 027 — Un membre qui a écrit un avis, envoyé une photo, une suggestion ou un signalement peut supprimer son compte
-- (recette B3 des 15 et 16/12/2026). Après 026. Tout ou rien.
-- Cause : supprimer_mon_compte (002) efface auth.users → profils (CASCADE) → avis.membre_id, photos.membre_id… passent à NULL
-- (ON DELETE SET NULL, « membre supprimé »). Cette mise à jour relance les déclencheurs *_avant comme si le membre modifiait
-- sa contribution ; son profil n'existe déjà plus → 400 « inscription_non_finalisee » (avis, photos, suggestions) ou
-- « reserve_aux_moderateurs » (signalements), et rien n'est supprimé. Même chose pour un modérateur (modere_par).
-- Correction : sur UPDATE, ces déclencheurs ne tournent plus quand la seule différence est un membre_id ou un modere_par
-- remis à NULL dont le profil n'existe plus (seul l'effacement du profil produit ce cas : un membre ne peut pas toucher à
-- ces colonnes tant que son profil existe). Les fonctions des déclencheurs ne changent pas. Essai : db/essais/027_pglite.mjs.
BEGIN;

CREATE FUNCTION profil_efface(o jsonb, n jsonb) RETURNS boolean LANGUAGE sql STABLE SECURITY DEFINER SET search_path = public AS $$
  SELECT o IS DISTINCT FROM n AND NOT EXISTS (
    SELECT 1 FROM jsonb_each(o) e
     WHERE e.value IS DISTINCT FROM n -> e.key
       AND NOT (e.key IN ('membre_id', 'modere_par') AND n ->> e.key IS NULL
                AND NOT EXISTS (SELECT 1 FROM profils WHERE id = (e.value #>> '{}')::uuid)))
$$;
-- Pas de REVOKE : la condition WHEN est évaluée avec les droits de celui qui modifie (membre, modérateur).

DROP TRIGGER avis_avant ON avis;
CREATE TRIGGER avis_avant BEFORE INSERT ON avis FOR EACH ROW EXECUTE FUNCTION avis_avant();
CREATE TRIGGER avis_avant_maj BEFORE UPDATE ON avis FOR EACH ROW
  WHEN (NOT profil_efface(to_jsonb(OLD), to_jsonb(NEW))) EXECUTE FUNCTION avis_avant();

DROP TRIGGER photos_avant ON photos;
CREATE TRIGGER photos_avant BEFORE INSERT ON photos FOR EACH ROW EXECUTE FUNCTION photos_avant();
CREATE TRIGGER photos_avant_maj BEFORE UPDATE ON photos FOR EACH ROW
  WHEN (NOT profil_efface(to_jsonb(OLD), to_jsonb(NEW))) EXECUTE FUNCTION photos_avant();

DROP TRIGGER suggestions_avant ON suggestions;
CREATE TRIGGER suggestions_avant BEFORE INSERT ON suggestions FOR EACH ROW EXECUTE FUNCTION suggestions_avant();
CREATE TRIGGER suggestions_avant_maj BEFORE UPDATE ON suggestions FOR EACH ROW
  WHEN (NOT profil_efface(to_jsonb(OLD), to_jsonb(NEW))) EXECUTE FUNCTION suggestions_avant();

DROP TRIGGER signalements_avant ON signalements;
CREATE TRIGGER signalements_avant BEFORE INSERT ON signalements FOR EACH ROW EXECUTE FUNCTION signalements_avant();
CREATE TRIGGER signalements_avant_maj BEFORE UPDATE ON signalements FOR EACH ROW
  WHEN (NOT profil_efface(to_jsonb(OLD), to_jsonb(NEW))) EXECUTE FUNCTION signalements_avant();

COMMIT;
