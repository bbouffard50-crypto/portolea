-- D082 : durcissement avant la mise en production, d'après le conseiller de sécurité Supabase (27/11/2026).
-- Aucun changement de comportement : chemin de recherche figé et fonctions de déclencheur non appelables par l'API.

-- « Function Search Path Mutable » : un schéma placé devant public ne peut plus détourner ces fonctions.
ALTER FUNCTION entreprise_avant_maj() SET search_path = public;
ALTER FUNCTION est_moderateur() SET search_path = public;
ALTER FUNCTION toucher_modifie_le() SET search_path = public;
ALTER FUNCTION verifier_valeurs(text, jsonb) SET search_path = public;
ALTER FUNCTION verifier_services(text[]) SET search_path = public;
ALTER FUNCTION quota_atteint(text, int) SET search_path = public;
ALTER FUNCTION domaine_grand_public(text) SET search_path = public;
ALTER FUNCTION domaine_coherent(text, text) SET search_path = public;
ALTER FUNCTION mes_donnees() SET search_path = public;

-- « Public / Signed-in users can execute SECURITY DEFINER function » : ces fonctions ne servent qu'aux déclencheurs,
-- qui les exécutent sans droit EXECUTE ; l'API REST (/rpc/…) ne les voit plus.
REVOKE EXECUTE ON FUNCTION alerter_moderation(), avis_avant(), entreprise_analyse_auto(), entreprise_avant_suppression(),
  garder_un_proprietaire(), itineraire_retours_avant(), photos_avant(), prevenir_auteur_avis(), profil_avant_suppression(),
  signalements_avant(), suggestions_avant(), entreprise_avant_maj(), toucher_modifie_le()
  FROM public, anon, authenticated;
