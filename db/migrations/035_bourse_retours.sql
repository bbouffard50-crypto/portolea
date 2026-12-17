-- 035 — Bourse aux équipiers : retours du fondateur après ses essais sur dev (17/12/2026, D126).
-- 1. Annonces d'essai (colonne essai, jamais accordée aux membres) : la vue publique ne les montre jamais ; la vue
--    annonces_essais, lue par les sites de test seulement, les montre. Ni alerte ni Telegram pour elles ; pas de quota.
-- 2. L'équipier qui cherche un bateau embarque d'une île ou d'une zone (« Martinique » suffit) au lieu d'un port, l'arrivée
--    devient facultative, et la période peut être floue (un mois, une saison) : colonnes zone_depart, zone_arrivee, periode.
-- 3. Le marin pro qui cherche un embarquement payé (pro) ; le reste du formulaire reste celui de l'équipier.
-- 4. Le bateau se saisit dans le formulaire de l'annonce : type trimaran, de 1 à 5 photos (bucket public « bateaux »,
--    dossier du membre ; licence cédée par les CGU, comme les photos d'avis).
-- Après 034. Tester avec db/essais/035_pglite.mjs. Tout ou rien.
BEGIN;

-- 1-3. Annonces --------------------------------------------------------------------------------------------------------
-- Une zone du guide : {k: clé de zone (donnees.zones ext_key), n: son nom, la, lo: son centre}. Le nom suit la langue de l'auteur,
-- les pages le remplacent par celui de leur langue quand elles connaissent la clé.
CREATE FUNCTION annonce_zone_valide(z jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT jsonb_typeof(z) = 'object'
     AND (SELECT count(*) FROM jsonb_object_keys(z)) = 4
     AND jsonb_typeof(z -> 'k') = 'string' AND char_length(z ->> 'k') BETWEEN 1 AND 160
     AND jsonb_typeof(z -> 'n') = 'string' AND char_length(z ->> 'n') BETWEEN 1 AND 80
     AND jsonb_typeof(z -> 'la') = 'number' AND (z ->> 'la')::numeric BETWEEN -90 AND 90
     AND jsonb_typeof(z -> 'lo') = 'number' AND (z ->> 'lo')::numeric BETWEEN -180 AND 180
$$;

ALTER TABLE annonces
  ALTER COLUMN depart_cle DROP NOT NULL,
  ALTER COLUMN arrivee_cle DROP NOT NULL,
  ADD COLUMN zone_depart  jsonb CHECK (zone_depart IS NULL OR annonce_zone_valide(zone_depart)),
  ADD COLUMN zone_arrivee jsonb CHECK (zone_arrivee IS NULL OR annonce_zone_valide(zone_arrivee)),
  ADD COLUMN periode      text NOT NULL DEFAULT 'dates' CHECK (periode IN ('dates', 'mois', 'saison')),
  ADD COLUMN pro          boolean NOT NULL DEFAULT false,
  ADD COLUMN essai        boolean NOT NULL DEFAULT false,
  ADD CONSTRAINT annonces_un_depart CHECK ((depart_cle IS NULL) <> (zone_depart IS NULL)),
  ADD CONSTRAINT annonces_une_arrivee CHECK (arrivee_cle IS NULL OR zone_arrivee IS NULL),
  -- Un bateau qui cherche des équipiers dit ses ports et ses dates ; le flou est réservé à l'équipier.
  ADD CONSTRAINT annonces_trajet_bateau CHECK (sens = 'embarquement' OR (depart_cle IS NOT NULL AND arrivee_cle IS NOT NULL AND periode = 'dates')),
  ADD CONSTRAINT annonces_pro_equipier CHECK (NOT pro OR sens = 'embarquement');

GRANT INSERT (zone_depart, zone_arrivee, periode, pro) ON annonces TO authenticated;
GRANT UPDATE (zone_depart, zone_arrivee, periode, pro) ON annonces TO authenticated;

-- Photos d'un bateau de membre : cinq au plus, dans son dossier du bucket « bateaux ».
CREATE FUNCTION bateau_photos_valides(photos text[], m uuid) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT cardinality(photos) <= 5
     AND (cardinality(photos) = 0 OR m IS NOT NULL)
     AND NOT EXISTS (SELECT 1 FROM unnest(photos) p WHERE p !~ ('^' || m::text || '/[a-z0-9]{6,40}\.webp$'))
$$;
ALTER TABLE flotte ADD COLUMN photos text[] NOT NULL DEFAULT '{}';
ALTER TABLE flotte ADD CONSTRAINT flotte_photos_valides CHECK (bateau_photos_valides(photos, membre_id));
GRANT INSERT (photos) ON flotte TO authenticated;
GRANT UPDATE (photos) ON flotte TO authenticated;

-- 029, départ et arrivée facultatifs (une zone à la place) ; une annonce d'essai n'a pas de quota.
CREATE OR REPLACE FUNCTION annonce_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE regle text;
BEGIN
  IF NEW.depart_cle IS NULL THEN NEW.depart_id := NULL;
  ELSIF TG_OP = 'INSERT' OR NEW.depart_cle IS DISTINCT FROM OLD.depart_cle THEN
    SELECT id INTO NEW.depart_id FROM lieux WHERE ext_key = NEW.depart_cle;
    IF NEW.depart_id IS NULL THEN RAISE EXCEPTION 'lieu_inconnu'; END IF;
  END IF;
  IF NEW.arrivee_cle IS NULL THEN NEW.arrivee_id := NULL;
  ELSIF TG_OP = 'INSERT' OR NEW.arrivee_cle IS DISTINCT FROM OLD.arrivee_cle THEN
    SELECT id INTO NEW.arrivee_id FROM lieux WHERE ext_key = NEW.arrivee_cle;
    IF NEW.arrivee_id IS NULL THEN RAISE EXCEPTION 'lieu_inconnu'; END IF;
  END IF;
  -- Le bateau d'une annonce est un bateau du membre (028), jamais celui d'un autre ni d'une entreprise.
  IF NEW.bateau_id IS NOT NULL AND (TG_OP = 'INSERT' OR NEW.bateau_id IS DISTINCT FROM OLD.bateau_id)
     AND NOT EXISTS (SELECT 1 FROM flotte WHERE id = NEW.bateau_id AND membre_id = NEW.membre_id) THEN
    RAISE EXCEPTION 'bateau_inconnu';
  END IF;
  IF TG_OP = 'INSERT' OR NEW.texte IS DISTINCT FROM OLD.texte OR NEW.caisse IS DISTINCT FROM OLD.caisse THEN
    regle := annonce_controle(NEW.texte || ' ' || coalesce((SELECT string_agg(p ->> 'l', ' ') FROM jsonb_array_elements(NEW.caisse -> 'postes') p), ''));
    IF regle IS NOT NULL THEN RAISE EXCEPTION 'annonce_refusee_%', regle; END IF;
  END IF;
  IF TG_OP = 'INSERT' THEN
    IF NEW.date_debut < current_date THEN RAISE EXCEPTION 'annonce_passee'; END IF;
    IF NOT NEW.essai THEN
      IF (SELECT count(*) FROM annonces WHERE membre_id = NEW.membre_id AND statut = 'publiee') >= 10 THEN RAISE EXCEPTION 'quota_annonces'; END IF;
      IF (SELECT count(*) FROM annonces WHERE membre_id = NEW.membre_id AND cree_le > now() - interval '1 day') >= 5 THEN RAISE EXCEPTION 'quota_annonces_jour'; END IF;
    END IF;
    NEW.statut := 'publiee';
    NEW.cree_le := now();
  ELSE
    -- Suspendue par un modérateur (signalement) : le membre ne la republie pas lui-même.
    IF NEW.statut IS DISTINCT FROM OLD.statut AND (NEW.statut = 'suspendue' OR OLD.statut = 'suspendue') AND NOT est_moderateur() THEN
      RAISE EXCEPTION 'reserve_aux_moderateurs';
    END IF;
  END IF;
  NEW.modifie_le := now();
  RETURN NEW;
END $$;

-- Toutes les annonces lisibles, essais compris : lue par les sites de test (dev, aperçus) seulement.
-- Mêmes colonnes que la vue de 033, puis les cinq de cette migration ; départ et arrivée en jointure externe (zones).
CREATE VIEW annonces_essais AS
  SELECT a.id, a.membre_id, a.sens, a.depart_cle, d.nom AS depart_nom, d.lat AS depart_lat, d.lon AS depart_lon, d.pays AS depart_pays,
         a.arrivee_cle, r.nom AS arrivee_nom, r.lat AS arrivee_lat, r.lon AS arrivee_lon, r.pays AS arrivee_pays,
         a.escales, a.date_debut, a.date_fin, a.dates_souples, a.places, a.experience, a.caisse, a.langues, a.texte, a.langue,
         a.statut, a.cree_le, a.modifie_le, a.itineraire_id IS NOT NULL AS depuis_itineraire,
         p.pseudo AS auteur, p.cree_le AS auteur_depuis,
         CASE WHEN b.id IS NULL THEN NULL ELSE jsonb_strip_nulls(jsonb_build_object('nom', b.nom, 'modele', b.modele, 'annee', b.annee,
           'type', b.type, 'longueur_m', b.longueur_m, 'tirant_m', b.tirant_m, 'pavillon', b.pavillon, 'fiche', b.fiche,
           'photos', CASE WHEN cardinality(b.photos) > 0 THEN to_jsonb(b.photos) END)) END AS bateau,
         a.regate, a.postes, a.jauge_kg,
         a.zone_depart, a.zone_arrivee, a.periode, a.pro, a.essai
    FROM annonces a
    JOIN profils p ON p.id = a.membre_id
    LEFT JOIN lieux d ON d.id = a.depart_id
    LEFT JOIN lieux r ON r.id = a.arrivee_id
    LEFT JOIN flotte b ON b.id = a.bateau_id AND b.membre_id = a.membre_id
   WHERE a.statut IN ('publiee', 'pourvue') AND a.date_fin >= current_date - 90;
GRANT SELECT ON annonces_essais TO anon, authenticated;

-- La vue publique (le site en production, l'assemblage des pages) : jamais une annonce d'essai.
CREATE OR REPLACE VIEW annonces_publiques AS SELECT * FROM annonces_essais WHERE NOT essai;

-- 030 : l'avis croisé d'un voyage parti d'une zone garde son trajet (jointures externes, nom de la zone).
CREATE OR REPLACE VIEW avis_equipage_publics AS
  SELECT v.id, v.cible_id, v.role, v.note, v.criteres, v.texte, v.milles, v.cree_le,
         coalesce(p.pseudo, 'membre supprimé') AS auteur, a.date_debut AS voyage_le,
         coalesce(d.nom, a.zone_depart ->> 'n') AS depart_nom, coalesce(r.nom, a.zone_arrivee ->> 'n') AS arrivee_nom
    FROM avis_equipage v
    JOIN annonces a ON a.id = v.annonce_id
    LEFT JOIN lieux d ON d.id = a.depart_id
    LEFT JOIN lieux r ON r.id = a.arrivee_id
    LEFT JOIN profils p ON p.id = v.auteur_id
   WHERE v.cree_le < now() - interval '14 days'
      OR EXISTS (SELECT 1 FROM avis_equipage w WHERE w.annonce_id = v.annonce_id AND w.auteur_id = v.cible_id AND w.cible_id = v.auteur_id);

-- 031 et 032 : ni alerte ni Telegram pour une annonce d'essai ; noms et positions d'une zone, arrivée facultative.
DROP TRIGGER annonce_alertes ON annonces;
DROP TRIGGER annonce_telegram ON annonces;

CREATE OR REPLACE FUNCTION annonce_alertes() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE
  d lieux; r lieux; x record; a text; en boolean; lien text; trajet text; dn text; rn text;
  dla double precision; dlo double precision; rla double precision; rlo double precision;
BEGIN
  SELECT * INTO d FROM lieux WHERE id = NEW.depart_id;
  SELECT * INTO r FROM lieux WHERE id = NEW.arrivee_id;
  dn := coalesce(d.nom, NEW.zone_depart ->> 'n'); rn := coalesce(r.nom, NEW.zone_arrivee ->> 'n');
  dla := coalesce(d.lat, (NEW.zone_depart ->> 'la')::double precision); dlo := coalesce(d.lon, (NEW.zone_depart ->> 'lo')::double precision);
  rla := coalesce(r.lat, (NEW.zone_arrivee ->> 'la')::double precision); rlo := coalesce(r.lon, (NEW.zone_arrivee ->> 'lo')::double precision);
  trajet := CASE WHEN rn IS NULL OR rn = dn THEN dn ELSE dn || ' → ' || rn END;
  FOR x IN
    SELECT DISTINCT ON (t.membre_id) t.membre_id, t.langue, p.pseudo
      FROM alertes_trajets t JOIN profils p ON p.id = t.membre_id
     WHERE t.membre_id <> NEW.membre_id
       AND (t.sens IS NULL OR t.sens = NEW.sens)
       AND t.cree_le > now() - interval '1 year'
       AND (t.au IS NULL OR t.au >= current_date)
       AND milles_entre(t.depart_lat, t.depart_lon, dla, dlo) <= t.rayon_nm
       AND (t.arrivee_lat IS NULL OR rla IS NULL OR milles_entre(t.arrivee_lat, t.arrivee_lon, rla, rlo) <= t.rayon_nm)
       AND (t.du IS NULL OR NEW.date_fin >= t.du - CASE WHEN NEW.dates_souples THEN 7 ELSE 0 END)
       AND (t.au IS NULL OR NEW.date_debut <= t.au + CASE WHEN NEW.dates_souples THEN 7 ELSE 0 END)
       AND NOT EXISTS (SELECT 1 FROM alertes_envois e WHERE e.membre_id = t.membre_id AND e.annonce_id = NEW.id)
       AND (SELECT count(*) FROM alertes_envois e WHERE e.membre_id = t.membre_id AND e.envoye_le > now() - interval '1 day') < 10
     ORDER BY t.membre_id, t.id
  LOOP
    INSERT INTO alertes_envois (membre_id, annonce_id) VALUES (x.membre_id, NEW.id);
    SELECT email INTO a FROM auth.users WHERE id = x.membre_id;
    CONTINUE WHEN a IS NULL;
    en := x.langue <> 'fr';
    lien := reglage('site_url') || '/' || x.langue || '/equipiers/annonce/' || NEW.id || '/';
    PERFORM envoyer_courriel(a,
      CASE WHEN en THEN 'New listing on your route: ' || trajet ELSE 'Nouvelle annonce sur votre trajet : ' || trajet END,
      CASE WHEN en
        THEN 'Hello ' || x.pseudo || E',\n\nA new crew listing matches your alert: ' || trajet || ', from ' || NEW.date_debut || ' to ' || NEW.date_fin
             || CASE WHEN NEW.sens = 'equipiers' THEN ' (a boat looking for crew).' ELSE ' (a sailor looking for a boat).' END || E'\n\nRead it: ' || lien
        ELSE 'Bonjour ' || x.pseudo || E',\n\nUne nouvelle annonce correspond à votre alerte : ' || trajet || ', du ' || to_char(NEW.date_debut, 'DD/MM/YYYY')
             || ' au ' || to_char(NEW.date_fin, 'DD/MM/YYYY')
             || CASE WHEN NEW.sens = 'equipiers' THEN ' (un bateau cherche des équipiers).' ELSE ' (un équipier cherche un bateau).' END || E'\n\nLa lire : ' || lien END
      || pied_courriel(en, CASE WHEN en THEN 'You receive this e-mail because you set a route alert. Delete it in your account, under « My listings ».'
                           ELSE 'Vous recevez cet e-mail parce que vous avez créé une alerte de trajet. Supprimez-la dans votre espace, onglet « Mes annonces ».' END));
  END LOOP;
  RETURN NEW;
END $$;

CREATE OR REPLACE FUNCTION annonce_telegram() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE jeton text := reglage('telegram_jeton'); canal text := reglage('telegram_canal'); d text; r text; texte text;
BEGIN
  IF jeton IS NULL OR canal IS NULL OR jeton LIKE 'REMPLACER%' OR NOT membre_verifie(NEW.membre_id) THEN RETURN NEW; END IF;
  d := coalesce((SELECT nom FROM lieux WHERE id = NEW.depart_id), NEW.zone_depart ->> 'n');
  r := coalesce((SELECT nom FROM lieux WHERE id = NEW.arrivee_id), NEW.zone_arrivee ->> 'n');
  texte := '⛵ ' || CASE WHEN r IS NULL OR r = d THEN d ELSE d || ' → ' || r END
    || E'\n' || to_char(NEW.date_debut, 'DD/MM/YYYY') || ' → ' || to_char(NEW.date_fin, 'DD/MM/YYYY') || CASE WHEN NEW.dates_souples OR NEW.periode <> 'dates' THEN ' (±)' ELSE '' END
    || E'\n' || CASE WHEN NEW.sens = 'equipiers'
         THEN 'Bateau cherche ' || NEW.places || ' équipier' || CASE WHEN NEW.places > 1 THEN 's' ELSE '' END || ' · Boat looking for ' || NEW.places || ' crew'
         ELSE 'Équipier cherche un bateau · Crew looking for a boat' END
    || E'\n' || reglage('site_url') || '/' || NEW.langue || '/equipiers/annonce/' || NEW.id || '/';
  PERFORM net.http_post(url := 'https://api.telegram.org/bot' || jeton || '/sendMessage',
    body := jsonb_build_object('chat_id', canal, 'text', texte, 'disable_notification', true),
    headers := jsonb_build_object('Content-Type', 'application/json'), timeout_milliseconds := 5000);
  RETURN NEW;
END $$;

CREATE TRIGGER annonce_alertes AFTER INSERT ON annonces FOR EACH ROW WHEN (NEW.statut = 'publiee' AND NOT NEW.essai) EXECUTE FUNCTION annonce_alertes();
CREATE TRIGGER annonce_telegram AFTER INSERT ON annonces FOR EACH ROW WHEN (NEW.statut = 'publiee' AND NOT NEW.essai) EXECUTE FUNCTION annonce_telegram();

-- 4. Le bateau saisi dans l'annonce ----------------------------------------------------------------------------------------
ALTER TABLE flotte DROP CONSTRAINT flotte_type_check;
ALTER TABLE flotte ADD CONSTRAINT flotte_type_check CHECK (type IN ('cata', 'mono', 'trimaran', 'moteur_lent', 'moteur_semi', 'moteur_rapide'));

-- 028 : le trimaran est un multicoque pour le générateur d'itinéraire (profils.bateau).
CREATE OR REPLACE FUNCTION flotte_membre_apres() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE m uuid := coalesce(NEW.membre_id, OLD.membre_id); b flotte;
BEGIN
  IF m IS NULL THEN RETURN NULL; END IF;
  IF TG_OP = 'DELETE' AND OLD.par_defaut THEN
    UPDATE flotte SET par_defaut = true WHERE id = (SELECT id FROM flotte WHERE membre_id = m ORDER BY cree_le DESC, id DESC LIMIT 1);
  END IF;
  SELECT * INTO b FROM flotte WHERE membre_id = m AND par_defaut;
  UPDATE profils SET bateau = CASE WHEN b.id IS NULL THEN NULL ELSE jsonb_strip_nulls(jsonb_build_object(
      'nom', b.nom, 'type', CASE WHEN b.type IN ('cata', 'trimaran') THEN 'catamaran' WHEN b.type = 'mono' THEN 'voilier' ELSE 'moteur' END,
      'longueur_m', b.longueur_m, 'tirant_eau_m', b.tirant_m)) END
    WHERE id = m;
  RETURN NULL;
END $$;

-- Bucket public : les photos accompagnent les annonces ; le membre écrit et efface dans son dossier seulement.
INSERT INTO storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
  VALUES ('bateaux', 'bateaux', true, 1048576, ARRAY['image/webp']);
CREATE POLICY bateaux_envoyer ON storage.objects FOR INSERT TO authenticated
  WITH CHECK (bucket_id = 'bateaux' AND (storage.foldername(name))[1] = auth.uid()::text);
CREATE POLICY bateaux_effacer ON storage.objects FOR DELETE TO authenticated
  USING (bucket_id = 'bateaux' AND (storage.foldername(name))[1] = auth.uid()::text);

NOTIFY pgrst, 'reload schema';

COMMIT;
