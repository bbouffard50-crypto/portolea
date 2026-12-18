-- 029 — Annonces de la bourse aux équipiers (D120 lot 2, docs/BOURSE-EQUIPIERS.md § 2, § 3.2) : un bateau cherche des
-- équipiers, ou un équipier cherche un bateau, sur un trajet daté (port de départ et d'arrivée = fiches Portolea, D103).
-- Contrôle avant publication par règles, sans IA (idée neuve 9) : critère d'âge ou de genre, acompte, numéro, e-mail ou lien
-- dans le texte ; la base refuse et nomme la règle, la page le dit au membre. Partage des frais sans bénéfice : la caisse de
-- bord est structurée (postes par jour et par personne), Portolea n'encaisse rien. Lecture publique par la vue
-- annonces_publiques (colonnes choisies, pseudo de l'auteur), écriture par le membre seulement. Après 028_mes_bateaux.sql.
-- Tester avec db/essais/029_pglite.mjs. Tout ou rien.
BEGIN;

-- Escales : [{k: clé de fiche, n: nom, d: 'AAAA-MM-JJ' ou absent}], vingt au plus. Copie du programme, sans contrôle des clés
-- (une escale retirée du guide ne doit pas bloquer l'annonce) ; départ et arrivée, eux, sont rattachés à lieux.
CREATE FUNCTION annonce_escales_valides(e jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT jsonb_typeof(e) = 'array' AND jsonb_array_length(e) <= 20 AND NOT EXISTS (
    SELECT 1 FROM jsonb_array_elements(e) x
     WHERE jsonb_typeof(x) <> 'object'
        OR EXISTS (SELECT 1 FROM jsonb_object_keys(x) c WHERE c NOT IN ('k', 'n', 'd'))
        OR coalesce(char_length(x ->> 'k'), 0) NOT BETWEEN 3 AND 200
        OR coalesce(char_length(x ->> 'n'), 0) NOT BETWEEN 1 AND 120
        OR (x ? 'd' AND coalesce(x ->> 'd', '') !~ '^\d{4}-\d{2}-\d{2}$'))
$$;

-- Caisse de bord : {devise, postes: [{l: libellé, m: montant par jour et par personne}]}, huit postes au plus.
CREATE FUNCTION annonce_caisse_valide(c jsonb) RETURNS boolean LANGUAGE sql IMMUTABLE AS $$
  SELECT c = '{}'::jsonb OR (
    jsonb_typeof(c) = 'object'
    AND NOT EXISTS (SELECT 1 FROM jsonb_object_keys(c) k WHERE k NOT IN ('devise', 'postes'))
    AND coalesce(c ->> 'devise', '') IN ('EUR', 'USD', 'XCD', 'GBP', 'CHF', 'PLN')
    AND jsonb_typeof(c -> 'postes') = 'array' AND jsonb_array_length(c -> 'postes') BETWEEN 1 AND 8
    AND NOT EXISTS (
      SELECT 1 FROM jsonb_array_elements(c -> 'postes') p
       WHERE jsonb_typeof(p) <> 'object'
          OR EXISTS (SELECT 1 FROM jsonb_object_keys(p) k WHERE k NOT IN ('l', 'm'))
          OR coalesce(char_length(p ->> 'l'), 0) NOT BETWEEN 1 AND 40
          OR jsonb_typeof(p -> 'm') <> 'number' OR (p ->> 'm')::numeric NOT BETWEEN 0 AND 300))
$$;

-- Règles de publication (D120, idée neuve 9) : renvoie la première règle enfreinte, ou NULL. Le texte est lu dans les six
-- langues du site ; les expressions visent un critère (« cherche une équipière », « 25-40 ans », « women only »), pas un mot
-- isolé (« avec ma femme » passe). Les mêmes règles sont montrées sous le champ ; la base décide.
CREATE FUNCTION annonce_controle(t text) RETURNS text LANGUAGE sql IMMUTABLE AS $$
  SELECT CASE
    WHEN t IS NULL OR t = '' THEN NULL
    WHEN t ~ '\+?\d[\d .\-()]{7,}\d' OR t ~ '[^\s@]+@[^\s@]+\.[^\s@]+'
      OR t ~* '(https?://|www\.|wa\.me|t\.me/|\m(whats ?app|telegram|signal|messenger|instagram|insta)\M)' THEN 'numero'
    WHEN t ~* '\m(acomptes?|arrhes|deposits?|anzahlung|vorkasse|kaution|dep[oó]sitos?|se[ñn]al|zaliczk\w*|caparra|acconto)\M'
      OR t ~* '(payer|paiement|régler|virement|verser)\s+(d''avance|à l''avance|avant (le|l''embarquement|le départ|de venir))'
      OR t ~* '\m(pay|paid|payment|transfer)\s+(in advance|upfront|up front|before (boarding|departure|arrival))' THEN 'acompte'
    WHEN t ~* '\m\d{2}\s*(-|–|à|a|et|to|and|bis|und|do|y|e)\s*\d{2}\s*(ans|years?|yrs|yo|jahre|años|anni|lat)\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))'
      OR t ~* '\m(moins|plus|maxi?mum|minimum|max|min)\s+(de\s+)?\d{2}\s*ans\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))'
      OR t ~* '\m\d{2}\s*ans\s+(maxi?mum|minimum|max|min|et moins|et plus|au plus|au moins)\M'
      OR t ~* '\m(under|over|below|above|max|maximum|minimum)\s+\d{2}\s*(years?|yrs|yo|y/o)\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))' OR t ~* '\maged\s+\d{2}'
      OR t ~* '\m(unter|über|ueber|höchstens|maximal|mindestens)\s+\d{2}\s*(jahre|jahren)\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))'
      OR t ~* '\m(menos|más|mas)\s+de\s+\d{2}\s*años\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))' OR t ~* '\m(meno|più)\s+di\s+\d{2}\s*anni\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))'
      OR t ~* '\m(poniżej|powyżej)\s+\d{2}\s*(lat|roku)\M(?!\s*(de |d''|d’|of |experience|d.exp|di |do[sś]|erfahrung|segel|on |à la|sur ))'
      OR t ~* '\m(âge|age|alter|edad|età|wiek)\s+(requis|maxi?mum|minimum|limite|max|min|maximal|máxima|massima|wymagany)\M' THEN 'age'
    WHEN t ~* '\m(cherche|recherche|recrute|souhaite|préfère|prefere|looking for|seeking|want|wanted|suche|suchen|busco|buscamos|cerco|cerchiamo|szukam|szukamy)\s+(une?\s+|a\s+|eine?\s+|una?\s+|des\s+|some\s+)?(\w+\s+){0,2}(femmes?|filles?|équipières?|equipieres?|hommes?|girls?|wom[ae]n|female|ladies|lady|frau(en)?|mädchen|seglerin(nen)?|mujer(es)?|chicas?|tripulante mujer|kobiet[ay]?|dziewczyn[ay]?|donn[ae]|ragazz[ae]|marinaia)\M'
      OR t ~* '\m(femmes?|filles?|hommes?|girls?|wom[ae]n|men|ladies|female|male|frauen|männer|mujeres|hombres|chicas|kobiety|mężczyźni|donne|uomini|ragazze)\s+(seulement|uniquement|only|nur|solamente|sólo|solo|tylko|soltanto)\M'
      OR t ~* '\m(seulement|uniquement|only|nur|solamente|sólo|solo|tylko|soltanto)\s+(des\s+|de\s+|für\s+|para\s+|per\s+|dla\s+)?(femmes|filles|hommes|girls|women|men|ladies|frauen|männer|mujeres|hombres|chicas|kobiet|mężczyzn|donne|uomini|ragazze)\M'
      OR t ~* '\m(female|male|women|girl|lady) (crew|sailor|deckhand|skipper)s?\M' THEN 'genre'
  END
$$;

CREATE TABLE annonces (
  id            bigserial PRIMARY KEY,
  membre_id     uuid NOT NULL REFERENCES profils(id) ON DELETE CASCADE,
  sens          text NOT NULL CHECK (sens IN ('equipiers', 'embarquement')),  -- un bateau cherche des équipiers / un équipier cherche un bateau
  bateau_id     bigint REFERENCES flotte(id) ON DELETE SET NULL,               -- un bateau de Mes bateaux (028), le sien seulement
  depart_cle    text NOT NULL, depart_id uuid REFERENCES lieux(id),
  arrivee_cle   text NOT NULL, arrivee_id uuid REFERENCES lieux(id),
  escales       jsonb NOT NULL DEFAULT '[]' CHECK (annonce_escales_valides(escales)),
  date_debut    date NOT NULL,
  date_fin      date NOT NULL,
  dates_souples boolean NOT NULL DEFAULT false,
  places        smallint NOT NULL DEFAULT 1 CHECK (places BETWEEN 1 AND 20),
  experience    text NOT NULL DEFAULT 'aucune' CHECK (experience IN ('aucune', 'navigue', 'quarts', 'confirme')),
  caisse        jsonb NOT NULL DEFAULT '{}' CHECK (annonce_caisse_valide(caisse)),
  langues       text[] NOT NULL DEFAULT '{}' CHECK (cardinality(langues) <= 8 AND array_to_string(langues, ',') ~ '^([a-z]{2}(,[a-z]{2})*)?$'),
  texte         text NOT NULL DEFAULT '' CHECK (char_length(texte) <= 2000),
  langue        char(2) NOT NULL DEFAULT 'fr' CHECK (langue IN ('fr', 'en', 'de', 'es', 'pl', 'it')),
  itineraire_id uuid REFERENCES itineraires(id) ON DELETE SET NULL,         -- l'annonce née d'un itinéraire (idée neuve 1)
  statut        text NOT NULL DEFAULT 'publiee' CHECK (statut IN ('publiee', 'pourvue', 'retiree', 'suspendue')),
  cree_le       timestamptz NOT NULL DEFAULT now(),
  modifie_le    timestamptz NOT NULL DEFAULT now(),
  CHECK (date_fin >= date_debut AND date_fin <= date_debut + 366),
  CHECK (depart_cle <> arrivee_cle OR jsonb_array_length(escales) > 0)   -- une boucle a au moins une escale
);
CREATE INDEX annonces_membre_idx ON annonces (membre_id);
CREATE INDEX annonces_dates_idx ON annonces (date_debut) WHERE statut IN ('publiee', 'pourvue');
CREATE INDEX annonces_depart_idx ON annonces (depart_id);
CREATE INDEX annonces_arrivee_idx ON annonces (arrivee_id);

-- Départ et arrivée : une fiche Portolea ou rien (même règle que rattacher_lieu, 025, pour deux colonnes).
CREATE FUNCTION annonce_avant() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER SET search_path = public AS $$
DECLARE regle text;
BEGIN
  IF TG_OP = 'INSERT' OR NEW.depart_cle IS DISTINCT FROM OLD.depart_cle THEN
    SELECT id INTO NEW.depart_id FROM lieux WHERE ext_key = NEW.depart_cle;
    IF NEW.depart_id IS NULL THEN RAISE EXCEPTION 'lieu_inconnu'; END IF;
  END IF;
  IF TG_OP = 'INSERT' OR NEW.arrivee_cle IS DISTINCT FROM OLD.arrivee_cle THEN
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
    IF (SELECT count(*) FROM annonces WHERE membre_id = NEW.membre_id AND statut = 'publiee') >= 10 THEN RAISE EXCEPTION 'quota_annonces'; END IF;
    IF (SELECT count(*) FROM annonces WHERE membre_id = NEW.membre_id AND cree_le > now() - interval '1 day') >= 5 THEN RAISE EXCEPTION 'quota_annonces_jour'; END IF;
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
CREATE TRIGGER annonce_avant BEFORE INSERT OR UPDATE ON annonces FOR EACH ROW
  WHEN (pg_trigger_depth() = 0) EXECUTE FUNCTION annonce_avant();
REVOKE EXECUTE ON FUNCTION annonce_avant() FROM public, anon, authenticated;

ALTER TABLE annonces ENABLE ROW LEVEL SECURITY;
CREATE POLICY annonces_lire ON annonces FOR SELECT TO authenticated USING (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY annonces_ajouter ON annonces FOR INSERT TO authenticated WITH CHECK (membre_id = auth.uid());
CREATE POLICY annonces_modifier ON annonces FOR UPDATE TO authenticated
  USING (membre_id = auth.uid() OR est_moderateur()) WITH CHECK (membre_id = auth.uid() OR est_moderateur());
CREATE POLICY annonces_supprimer ON annonces FOR DELETE TO authenticated USING (membre_id = auth.uid());
GRANT SELECT, DELETE ON annonces TO authenticated;
GRANT INSERT (membre_id, sens, bateau_id, depart_cle, arrivee_cle, escales, date_debut, date_fin, dates_souples, places,
              experience, caisse, langues, texte, langue, itineraire_id) ON annonces TO authenticated;
GRANT UPDATE (sens, bateau_id, depart_cle, arrivee_cle, escales, date_debut, date_fin, dates_souples, places, experience, caisse,
              langues, texte, langue, itineraire_id, statut) ON annonces TO authenticated;
GRANT USAGE ON SEQUENCE annonces_id_seq TO authenticated;

-- Lecture publique : annonces ouvertes ou pourvues, et 90 jours après la fin (§ 3.2 : « passée », puis hors moteurs).
-- Pseudo de l'auteur et fiche publique du bateau (028) ; ni e-mail, ni itinéraire privé, ni lieux en uuid.
CREATE VIEW annonces_publiques AS
  SELECT a.id, a.membre_id, a.sens, a.depart_cle, d.nom AS depart_nom, d.lat AS depart_lat, d.lon AS depart_lon, d.pays AS depart_pays,
         a.arrivee_cle, r.nom AS arrivee_nom, r.lat AS arrivee_lat, r.lon AS arrivee_lon, r.pays AS arrivee_pays,
         a.escales, a.date_debut, a.date_fin, a.dates_souples, a.places, a.experience, a.caisse, a.langues, a.texte, a.langue,
         a.statut, a.cree_le, a.modifie_le, a.itineraire_id IS NOT NULL AS depuis_itineraire,
         p.pseudo AS auteur, p.cree_le AS auteur_depuis,
         CASE WHEN b.id IS NULL THEN NULL ELSE jsonb_strip_nulls(jsonb_build_object('nom', b.nom, 'modele', b.modele, 'annee', b.annee,
           'type', b.type, 'longueur_m', b.longueur_m, 'tirant_m', b.tirant_m, 'pavillon', b.pavillon, 'fiche', b.fiche)) END AS bateau
    FROM annonces a
    JOIN profils p ON p.id = a.membre_id
    JOIN lieux d ON d.id = a.depart_id
    JOIN lieux r ON r.id = a.arrivee_id
    LEFT JOIN flotte b ON b.id = a.bateau_id AND b.membre_id = a.membre_id
   WHERE a.statut IN ('publiee', 'pourvue') AND a.date_fin >= current_date - 90;
GRANT SELECT ON annonces_publiques TO anon, authenticated;

-- Signaler une annonce (DSA, notice and action) : même file que les avis et les photos.
ALTER TABLE signalements DROP CONSTRAINT signalements_objet_check;
ALTER TABLE signalements ADD CONSTRAINT signalements_objet_check CHECK (objet IN ('avis', 'photo', 'lieu', 'suggestion', 'annonce'));

-- Export des données (RGPD art. 20) : 028 plus les annonces du membre.
CREATE OR REPLACE FUNCTION mes_donnees() RETURNS jsonb
LANGUAGE sql SECURITY INVOKER STABLE SET search_path = public AS $$
  SELECT jsonb_build_object(
    'profil', (SELECT to_jsonb(p) FROM profils p WHERE p.id = auth.uid()),
    'consentements', (SELECT coalesce(jsonb_agg(to_jsonb(c)), '[]') FROM consentements c WHERE c.membre_id = auth.uid()),
    'listes', (SELECT coalesce(jsonb_agg(jsonb_build_object('nom', l.nom, 'lieux',
                 (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM lieux_sauvegardes s WHERE s.liste_id = l.id))), '[]')
               FROM listes l WHERE l.membre_id = auth.uid()),
    'avis', (SELECT coalesce(jsonb_agg(to_jsonb(a)), '[]') FROM avis a WHERE a.membre_id = auth.uid()),
    'photos', (SELECT coalesce(jsonb_agg(to_jsonb(p)), '[]') FROM photos p WHERE p.membre_id = auth.uid()),
    'suggestions', (SELECT coalesce(jsonb_agg(to_jsonb(s)), '[]') FROM suggestions s WHERE s.membre_id = auth.uid()),
    'signalements', (SELECT coalesce(jsonb_agg(to_jsonb(g)), '[]') FROM signalements g WHERE g.membre_id = auth.uid()),
    'entreprise', (SELECT jsonb_build_object('nom', e.nom, 'role', m.role, 'depuis', m.ajoute_le)
                   FROM entreprise_membres m JOIN entreprises e ON e.id = m.entreprise_id WHERE m.membre_id = auth.uid()),
    'itineraires', (SELECT coalesce(jsonb_agg(jsonb_build_object('titre', i.titre, 'langue', i.langue, 'message', i.message,
                      'parametres', i.parametres, 'cree_le', i.cree_le, 'entreprise', i.entreprise_id IS NOT NULL)), '[]')
                    FROM itineraires i WHERE i.auteur_id = auth.uid()),
    'retours_itineraires', (SELECT coalesce(jsonb_agg(to_jsonb(r) - 'membre_id'), '[]') FROM itineraire_retours r
                            WHERE r.membre_id = auth.uid()),
    'bateaux', (SELECT coalesce(jsonb_agg(to_jsonb(b) - 'membre_id' - 'entreprise_id' - 'lieu_id'), '[]') FROM flotte b
                WHERE b.membre_id = auth.uid()),
    'annonces', (SELECT coalesce(jsonb_agg(to_jsonb(a) - 'membre_id' - 'depart_id' - 'arrivee_id'), '[]') FROM annonces a
                 WHERE a.membre_id = auth.uid()));
$$;

NOTIFY pgrst, 'reload schema';

COMMIT;
