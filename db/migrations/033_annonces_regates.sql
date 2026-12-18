-- 033 — Bourse aux équipiers, lot 6 (D120, docs/BOURSE-EQUIPIERS.md § 2.2 n° 12 et § 3.2 « Par régate ») : une annonce peut
-- viser une régate du calendrier (data/review/evenements.csv, genres regate et course_au_large ; l'identifiant est celui du CSV,
-- la page /fr/regates/{slug}/ lit les annonces par ce champ), dire les postes à bord cherchés ou proposés, et le poids
-- d'équipage total que la jauge autorise (une règle de classe, jamais un critère sur la personne). La vue publique les montre.
-- Après 032. Tester avec db/essais/033_pglite.mjs. Tout ou rien.
BEGIN;

ALTER TABLE annonces
  ADD COLUMN regate text CHECK (regate ~ '^[a-z0-9-]+(/[a-z0-9-]+){1,3}$' AND char_length(regate) <= 200),
  ADD COLUMN postes text[] NOT NULL DEFAULT '{}' CHECK (postes <@ ARRAY['barreur', 'tacticien', 'navigateur', 'regleur', 'piano',
    'embraqueur', 'numero_un', 'mat', 'equipier']::text[] AND cardinality(postes) <= 9),
  ADD COLUMN jauge_kg smallint CHECK (jauge_kg BETWEEN 100 AND 2000);

GRANT INSERT (regate, postes, jauge_kg) ON annonces TO authenticated;
GRANT UPDATE (regate, postes, jauge_kg) ON annonces TO authenticated;
CREATE INDEX annonces_regate_idx ON annonces (regate) WHERE regate IS NOT NULL;

-- Même vue que 029, trois colonnes de plus à la fin (CREATE OR REPLACE n'accepte que des ajouts en fin de liste).
CREATE OR REPLACE VIEW annonces_publiques AS
  SELECT a.id, a.membre_id, a.sens, a.depart_cle, d.nom AS depart_nom, d.lat AS depart_lat, d.lon AS depart_lon, d.pays AS depart_pays,
         a.arrivee_cle, r.nom AS arrivee_nom, r.lat AS arrivee_lat, r.lon AS arrivee_lon, r.pays AS arrivee_pays,
         a.escales, a.date_debut, a.date_fin, a.dates_souples, a.places, a.experience, a.caisse, a.langues, a.texte, a.langue,
         a.statut, a.cree_le, a.modifie_le, a.itineraire_id IS NOT NULL AS depuis_itineraire,
         p.pseudo AS auteur, p.cree_le AS auteur_depuis,
         CASE WHEN b.id IS NULL THEN NULL ELSE jsonb_strip_nulls(jsonb_build_object('nom', b.nom, 'modele', b.modele, 'annee', b.annee,
           'type', b.type, 'longueur_m', b.longueur_m, 'tirant_m', b.tirant_m, 'pavillon', b.pavillon, 'fiche', b.fiche)) END AS bateau,
         a.regate, a.postes, a.jauge_kg
    FROM annonces a
    JOIN profils p ON p.id = a.membre_id
    JOIN lieux d ON d.id = a.depart_id
    JOIN lieux r ON r.id = a.arrivee_id
    LEFT JOIN flotte b ON b.id = a.bateau_id AND b.membre_id = a.membre_id
   WHERE a.statut IN ('publiee', 'pourvue') AND a.date_fin >= current_date - 90;

NOTIFY pgrst, 'reload schema';

COMMIT;
