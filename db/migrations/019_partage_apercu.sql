-- 019 — Lien d'itinéraire partagé : aperçu sans compte, alerte à l'expéditeur (D089, demande du fondateur, 03/12/2026).
-- Après 005, 006, 013 et 016. Tout ou rien.
-- Sans compte, le lien ne montre qu'un aperçu : titre, résumé, message, bateau, le jour 1 en entier et, pour les jours
-- suivants, la date et l'escale du soir ; ni heures, ni distances, ni formalités, ni tracé, ni coordonnées (la carte et le
-- GPX en ont besoin). Le verrou est ici et non dans la page : le visiteur ne reçoit pas ce qu'il ne doit pas voir. Tout
-- membre connecté qui a le lien voit tout, envoi d'entreprise compris (choix du fondateur, revient sur « sans compte » de D048).
-- L'expéditeur reçoit un e-mail à la première ouverture par quelqu'un d'autre que lui ou son équipe, une seule fois par lien.
BEGIN;

ALTER TABLE partages ADD COLUMN alerte_le timestamptz;   -- e-mail « lien ouvert » parti ; nul : pas encore

-- CREATE OR REPLACE garde les droits de 006 (anon et authenticated).
CREATE OR REPLACE FUNCTION itineraire_partage(p_jeton text) RETURNS jsonb LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE p partages; i itineraires; m entreprises; pr profils; r jsonb; a text; en boolean;
  lecteur uuid := auth.uid();
BEGIN
  IF p_jeton IS NULL OR p_jeton !~ '^[0-9a-f]{36}$' THEN RETURN NULL; END IF;
  SELECT * INTO p FROM partages WHERE jeton = p_jeton AND revoque_le IS NULL AND (expire_le IS NULL OR expire_le > now());
  IF NOT FOUND THEN RETURN NULL; END IF;
  SELECT * INTO i FROM itineraires WHERE id = p.itineraire_id;
  SELECT * INTO m FROM entreprises WHERE id = i.entreprise_id AND verifiee_le IS NOT NULL;

  -- Les ouvertures de l'auteur, de celui qui a créé le lien et de son équipe ne comptent pas.
  IF lecteur IS NULL OR NOT (lecteur = i.auteur_id OR lecteur = p.cree_par
      OR EXISTS (SELECT 1 FROM entreprise_membres em WHERE em.entreprise_id = i.entreprise_id AND em.membre_id = lecteur)) THEN
    UPDATE partages SET vues = vues + 1, vu_le = now() WHERE id = p.id;
    UPDATE partages SET alerte_le = now() WHERE id = p.id AND alerte_le IS NULL;   -- une fois, même si deux ouvertures se croisent
    IF FOUND THEN
      SELECT * INTO pr FROM profils WHERE id = coalesce(p.cree_par, i.auteur_id);
      SELECT email INTO a FROM auth.users WHERE id = pr.id;
      en := coalesce(pr.langue, 'fr') <> 'fr';
      PERFORM envoyer_courriel(a,
        CASE WHEN en THEN 'Your itinerary “' || i.titre || '” has just been opened'
             ELSE 'Votre itinéraire « ' || i.titre || ' » vient d''être ouvert' END,
        CASE WHEN en
          THEN 'Hello ' || coalesce(pr.pseudo, '') || E',\n\nSomeone has just opened the link to your itinerary “' || i.titre || '”.'
               || E'\nThe number of views of each link is in My itineraries: ' || reglage('site_url') || '/fr/compte/#itineraires'
               || E'\n\nFair winds,\nThe Portolea team\n\n--\nYou receive this e-mail because you sent this link from Portolea. '
               || 'It is sent only once, at the first opening.'
          ELSE 'Bonjour ' || coalesce(pr.pseudo, '') || E',\n\nQuelqu''un vient d''ouvrir le lien de votre itinéraire « ' || i.titre || ' ».'
               || E'\nLe nombre d''ouvertures de chaque lien est dans Mes itinéraires : ' || reglage('site_url') || '/fr/compte/#itineraires'
               || E'\n\nBon vent,\nL''équipe Portolea\n\n--\nVous recevez cet e-mail parce que vous avez envoyé ce lien depuis Portolea. '
               || 'Il n''est envoyé qu''une fois, à la première ouverture.' END);
    END IF;
  END IF;

  -- Aperçu sans compte : jour 1 entier sans tracé, jours suivants réduits à la date et aux escales, lieux sans coordonnées.
  r := i.resultat;
  IF lecteur IS NULL THEN
    r := r || jsonb_build_object(
      'jours', (SELECT coalesce(jsonb_agg(CASE WHEN n = 1 THEN j - 'trace' ELSE jsonb_build_object('date', j -> 'date', 'type', j -> 'type',
                  'de', j -> 'de', 'vers', j -> 'vers', 'nuit', j -> 'nuit', 'nuitsEnMer', j -> 'nuitsEnMer') END ORDER BY n), '[]')
                FROM jsonb_array_elements(r -> 'jours') WITH ORDINALITY AS t(j, n)),
      'lieux', (SELECT coalesce(jsonb_object_agg(k, v - 'la' - 'lo'), '{}') FROM jsonb_each(coalesce(r -> 'lieux', '{}')) AS l(k, v)));
  END IF;

  RETURN jsonb_build_object(
    'titre', i.titre, 'langue', i.langue, 'message', i.message, 'resultat', r, 'apercu', lecteur IS NULL,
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
