-- 010 — Droits de la clé de service sur les tables des membres (D042, docs/AVIS.md §6). Après 004 et 009. Tout ou rien.
-- Le projet Supabase ne donne plus de droits d'office à service_role sur les nouvelles tables : l'admin local (file
-- « À valider »), etl/traduire_avis.py, etl/avis_membres.py et site/verifier_supabase.py recevaient « permission denied ».
-- service_role passe outre RLS ; on ne lui donne que ce que ces outils font, comme 007 et 008.
BEGIN;

-- Modération : lire la file et son auteur, changer statut, motif, texte corrigé.
GRANT SELECT, UPDATE ON avis, photos, suggestions, signalements TO service_role;
GRANT SELECT ON profils, membres_publics, moderation_en_attente, valeurs_permises, mots_signales TO service_role;

-- Traduction des avis : cache lu puis complété (upsert).
GRANT SELECT, INSERT, UPDATE ON avis_traductions TO service_role;

COMMIT;
