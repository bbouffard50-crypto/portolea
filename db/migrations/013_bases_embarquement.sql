-- 013 — Embarquement à la base du loueur (D066, docs/COMPTE-ENTREPRISE.md § Bases). Après 006 et 008. Tout ou rien.
-- Pour chaque base, le propriétaire dit où et comment se passe l'embarquement : ponton, heures d'accueil et de restitution,
-- durée de la prise en main, contact, consignes. Le programme, le lien partagé et son PDF les reprennent, pour une entreprise
-- vérifiée seulement (règle de la marque, D048). Ajout d'une base à la main : droits de 008, rien à changer.
BEGIN;

ALTER TABLE entreprise_bases
  ADD COLUMN ponton            text CHECK (char_length(ponton) BETWEEN 1 AND 80),       -- ponton, quai ou point de rendez-vous
  ADD COLUMN accueil_heure     time,                                                    -- heure habituelle d'accueil des équipages
  ADD COLUMN prise_en_main_min smallint CHECK (prise_en_main_min BETWEEN 15 AND 480),   -- durée de la prise en main, en minutes
  ADD COLUMN retour_heure      time,                                                    -- heure limite de restitution du bateau
  ADD COLUMN telephone         text CHECK (char_length(telephone) <= 30 AND telephone ~ '^[0-9 +().-]+$'),
  ADD COLUMN vhf               text CHECK (vhf ~ '^[0-9]{1,4}[A-Z]?$'),                 -- canal de la base (72, 78A)
  ADD COLUMN consignes         text CHECK (char_length(consignes) BETWEEN 1 AND 500);   -- parking, bureau, caution, avitaillement
-- Le propriétaire seulement (règle bases_modifier de 008) ; toute l'équipe les lit (bases_lire).
GRANT UPDATE (ponton, accueil_heure, prise_en_main_min, retour_heure, telephone, vhf, consignes) ON entreprise_bases TO authenticated;

-- Page de partage (006) : en plus, les bases validées du départ et du retour, pour une entreprise vérifiée. Les heures du
-- rendez-vous sont gelées dans la copie envoyée (resultat.embarquement) ; ponton, contact et consignes sont lus ici, à jour.
-- CREATE OR REPLACE garde les droits de 006 (anon et authenticated).
CREATE OR REPLACE FUNCTION itineraire_partage(p_jeton text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE p partages; i itineraires; m entreprises;
BEGIN
  IF p_jeton IS NULL OR p_jeton !~ '^[0-9a-f]{36}$' THEN RETURN NULL; END IF;
  UPDATE partages SET vues = vues + 1, vu_le = now()
   WHERE jeton = p_jeton AND revoque_le IS NULL AND (expire_le IS NULL OR expire_le > now())
  RETURNING * INTO p;
  IF NOT FOUND THEN RETURN NULL; END IF;
  SELECT * INTO i FROM itineraires WHERE id = p.itineraire_id;
  SELECT * INTO m FROM entreprises WHERE id = i.entreprise_id AND verifiee_le IS NOT NULL;
  RETURN jsonb_build_object(
    'titre', i.titre, 'langue', i.langue, 'message', i.message, 'resultat', i.resultat,
    'cree_le', i.cree_le, 'modifie_le', i.modifie_le, 'expire_le', p.expire_le,
    'auteur', (SELECT pseudo FROM profils WHERE id = i.auteur_id),
    'marque', CASE WHEN m.id IS NULL THEN NULL ELSE jsonb_build_object(
      'nom', m.nom, 'logo_chemin', m.logo_chemin, 'couleur_principale', m.couleur_principale, 'couleur_accent', m.couleur_accent,
      'site_web', m.site_web, 'telephone', m.telephone, 'email_contact', m.email_contact, 'ville', m.ville,
      'texte_accueil', m.texte_accueil) END,
    'bases', CASE WHEN m.id IS NULL THEN NULL ELSE (
      SELECT jsonb_agg(jsonb_build_object('ext_key', b.ext_key, 'ponton', b.ponton, 'telephone', b.telephone, 'vhf', b.vhf,
        'consignes', b.consignes))
        FROM entreprise_bases b
       WHERE b.entreprise_id = m.id AND b.statut = 'valide' AND b.ext_key IN (i.resultat ->> 'depart', i.resultat ->> 'retour')) END);
END $$;

NOTIFY pgrst, 'reload schema';

COMMIT;
