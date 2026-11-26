-- 003 — Calendrier événementiel des escales (D039) : régates, carnavals, festivals, fêtes patronales, rendez-vous hebdomadaires.
-- Source de vérité en attendant PostGIS : data/review/evenements.csv (mêmes colonnes, chargé par site/evenements.py).
BEGIN;

CREATE TYPE evenement_genre AS ENUM (
  'regate', 'course_au_large', 'carnaval', 'festival', 'fete_patronale', 'fete_hebdo',
  'fete_nationale', 'religieux', 'gastronomie', 'culture'
);

CREATE TABLE evenement (
  id          bigserial PRIMARY KEY,
  ext_key     text NOT NULL UNIQUE,                 -- identifiant stable, ex. 'mq/tour-des-yoles-rondes'
  nom         text NOT NULL,
  genre       evenement_genre NOT NULL,
  zone_id     bigint NOT NULL REFERENCES zone(id),  -- île ou région où ça se passe
  ville       text,                                 -- commune ou baie
  geom        geometry(Point, 4326),                -- site de l'événement : un repère, jamais un point d'approche
  mois        smallint[] NOT NULL CHECK (array_length(mois, 1) BETWEEN 1 AND 12),
  quand       text NOT NULL,                        -- « fin juillet – début août », « tous les vendredis soir »
  prochaine   daterange,                            -- dates de la prochaine édition quand elles sont publiées
  texte       text NOT NULL,                        -- rédigé par Portolea, jamais copié
  conseil     text,                                 -- effet sur le mouillage (baie bondée, zone de course…)
  source      text NOT NULL,                        -- usage interne et page Crédits seulement
  source_url  text,
  confiance   text NOT NULL CHECK (confiance IN ('haute', 'moyenne', 'faible')),
  collecte_le date NOT NULL,
  relu        boolean NOT NULL DEFAULT false,
  updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX evenement_zone_idx ON evenement (zone_id);
CREATE INDEX evenement_geom_gix ON evenement USING gist (geom);

-- Lieux concernés : rattachés à la main (étape d'une régate, bourg de la fête) ou par distance (≤ 10 M) à l'import.
CREATE TABLE evenement_place (
  evenement_id bigint NOT NULL REFERENCES evenement(id) ON DELETE CASCADE,
  place_id     bigint NOT NULL REFERENCES place(id) ON DELETE CASCADE,
  distance_nm  numeric(5, 1),                       -- du lieu au site de l'événement
  PRIMARY KEY (evenement_id, place_id)
);
CREATE INDEX evenement_place_place_idx ON evenement_place (place_id);

-- Lecture publique des événements relus ; écriture par l'admin seulement.
ALTER TABLE evenement ENABLE ROW LEVEL SECURITY;
ALTER TABLE evenement_place ENABLE ROW LEVEL SECURITY;
CREATE POLICY evenement_public ON evenement FOR SELECT TO anon, authenticated USING (relu);
CREATE POLICY evenement_place_public ON evenement_place FOR SELECT TO anon, authenticated USING (true);

COMMIT;
