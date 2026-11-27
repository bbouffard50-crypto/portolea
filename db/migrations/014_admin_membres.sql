-- 014 — Vue « Membres » de l'admin local (D075) : compter les itinéraires enregistrés par chaque membre. Après 006. Tout ou rien.
-- Comptes, connexions, blocage et suppression passent par l'API d'administration de Supabase Auth (clé de service) : rien ici.
-- Seule la colonne de l'auteur est lisible : ni le programme, ni le mot au client.
BEGIN;

GRANT SELECT (auteur_id) ON itineraires TO service_role;

COMMIT;
