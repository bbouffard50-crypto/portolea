-- 001 — Noyau lieux : zone, place, place_attributes.
-- Coordonnées en WGS 84 (SRID 4326). Repères seulement, jamais des points d'approche.
BEGIN;

CREATE EXTENSION IF NOT EXISTS postgis;

-- Hiérarchie géographique générique : Antilles (pays › archipel › île)
-- comme Méditerranée (pays › région › commune, ex. France › PACA › Cannes).
CREATE TYPE zone_niveau AS ENUM ('pays', 'region', 'archipel', 'ile', 'commune');

CREATE TABLE zone (
  id         bigserial PRIMARY KEY,
  ext_key    text NOT NULL UNIQUE,             -- chemin stable, ex. 'BS/archipel:Exumas/ile:Staniel Cay'
  parent_id  bigint REFERENCES zone(id),
  niveau     zone_niveau NOT NULL,
  nom        text NOT NULL,
  pays       char(2) NOT NULL,                 -- ISO 3166-1, hérité du sommet
  geom       geometry(MultiPolygon, 4326),     -- contour facultatif, à charger plus tard
  CHECK ((niveau = 'pays') = (parent_id IS NULL))
);
CREATE INDEX zone_parent_idx ON zone (parent_id);
CREATE INDEX zone_geom_gix ON zone USING gist (geom);

-- Types MVP + types prévus par CLAUDE.md §5. « poi » couvre les repères (île, baie, localité).
CREATE TYPE place_type AS ENUM (
  'mouillage', 'port_marina', 'plongee_spot', 'plongee_ecole',
  'hebergement', 'restauration', 'reparation', 'poi'
);

-- 'ok' : coordonnée connue ; 'approx' : position provisoire à vérifier (ex. bourg voisin) ;
-- 'nc' : lieu connu mais pas encore géoréférencé (geom NULL).
CREATE TYPE coord_status AS ENUM ('ok', 'approx', 'nc');

CREATE TABLE place (
  id            bigserial PRIMARY KEY,
  ext_key       text NOT NULL UNIQUE,          -- clé d'import stable, ex. 'caraibes-gps/1.01/Dinner Key Marina'
  zone_id       bigint NOT NULL REFERENCES zone(id),  -- zone la plus précise (île, commune…)
  type          place_type NOT NULL,
  sous_type     text,                          -- libellé d'origine (« Repère d'île / îlot »…)
  nom           text NOT NULL,
  geom          geometry(Point, 4326),
  coord_status  coord_status NOT NULL,
  note          text,                          -- note interne du fondateur
  source        text,                          -- facultatif, sert à la page Crédits (OSM, GeoNames…)
  source_hash   text NOT NULL,                 -- hash de la ligne source : pas d'UPDATE si inchangée
  created_at    timestamptz NOT NULL DEFAULT now(),
  updated_at    timestamptz NOT NULL DEFAULT now(),
  CHECK ((coord_status = 'nc') = (geom IS NULL))
);
CREATE INDEX place_geom_gix ON place USING gist (geom);
CREATE INDEX place_zone_idx ON place (zone_id);
CREATE INDEX place_type_idx ON place (type);

-- Attributs structurés (profondeur, fond, abri, équipements, tarifs), remplis depuis les guides.
CREATE TABLE place_attributes (
  place_id   bigint NOT NULL REFERENCES place(id) ON DELETE CASCADE,
  cle        text NOT NULL,
  valeur     jsonb NOT NULL,
  source     text,
  updated_at timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (place_id, cle)
);

COMMIT;
