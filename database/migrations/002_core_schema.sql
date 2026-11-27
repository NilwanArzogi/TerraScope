CREATE TABLE dataset_metadata (
  id                   SERIAL PRIMARY KEY,
  name                 TEXT        NOT NULL,
  source               TEXT        NOT NULL,
  source_url           TEXT,
  license              TEXT        NOT NULL,
  data_year            INTEGER,
  spatial_resolution_m NUMERIC,
  crs                  TEXT,
  coverage             TEXT,
  processing_date      DATE,
  is_processed         BOOLEAN     NOT NULL DEFAULT FALSE,  
  derived_from_id      INTEGER REFERENCES dataset_metadata(id),
  notes                TEXT,
  created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE admin_regions (
  id                SERIAL PRIMARY KEY,
  code              TEXT UNIQUE,
  name              TEXT    NOT NULL,
  level             TEXT    NOT NULL CHECK (level IN ('province', 'regency', 'city', 'district')),
  parent_id         INTEGER REFERENCES admin_regions(id),
  source_dataset_id INTEGER REFERENCES dataset_metadata(id),
  area_ha           NUMERIC(14, 2),
  geom              geometry(MultiPolygon, 4326) NOT NULL,
  CONSTRAINT admin_regions_geom_valid CHECK (ST_IsValid(geom))
);
CREATE INDEX admin_regions_geom_gix ON admin_regions USING GIST (geom);
CREATE INDEX admin_regions_level_idx ON admin_regions (level);
CREATE INDEX admin_regions_parent_idx ON admin_regions (parent_id);

CREATE TABLE land_cover_classes (
  id   SMALLINT PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL
);
INSERT INTO land_cover_classes (id, code, name) VALUES
  (1, 'tree_cover', 'Tree cover'),
  (2, 'cropland',   'Cropland'),
  (3, 'grassland',  'Grassland'),
  (4, 'water',      'Water'),
  (5, 'built_up',   'Built-up area'),
  (6, 'bare_land',  'Bare land');

CREATE TABLE land_cover_layers (
  id         SERIAL PRIMARY KEY,
  dataset_id INTEGER NOT NULL REFERENCES dataset_metadata(id),
  year       INTEGER NOT NULL,
  file_path  TEXT    NOT NULL,
  notes      TEXT,
  UNIQUE (dataset_id, year)
);

CREATE TABLE land_cover_statistics (
  id          BIGSERIAL PRIMARY KEY,
  region_id   INTEGER  NOT NULL REFERENCES admin_regions(id) ON DELETE CASCADE,
  layer_id    INTEGER  NOT NULL REFERENCES land_cover_layers(id) ON DELETE CASCADE,
  class_id    SMALLINT NOT NULL REFERENCES land_cover_classes(id),
  area_ha     NUMERIC(14, 2) NOT NULL CHECK (area_ha >= 0),
  pixel_count BIGINT,
  UNIQUE (region_id, layer_id, class_id)
);

CREATE TABLE change_detection_results (
  id            BIGSERIAL PRIMARY KEY,
  region_id     INTEGER  NOT NULL REFERENCES admin_regions(id) ON DELETE CASCADE,
  from_layer_id INTEGER  NOT NULL REFERENCES land_cover_layers(id),
  to_layer_id   INTEGER  NOT NULL REFERENCES land_cover_layers(id),
  from_class_id SMALLINT NOT NULL REFERENCES land_cover_classes(id),
  to_class_id   SMALLINT NOT NULL REFERENCES land_cover_classes(id),
  area_ha       NUMERIC(14, 2) NOT NULL CHECK (area_ha >= 0),
  UNIQUE (region_id, from_layer_id, to_layer_id, from_class_id, to_class_id)
);

CREATE TABLE change_polygons (
  id            BIGSERIAL PRIMARY KEY,
  from_layer_id INTEGER  NOT NULL REFERENCES land_cover_layers(id),
  to_layer_id   INTEGER  NOT NULL REFERENCES land_cover_layers(id),
  region_id     INTEGER  REFERENCES admin_regions(id),
  change_type   TEXT     NOT NULL CHECK (change_type IN
                  ('new_built_up', 'remained_built_up', 'built_up_loss', 'other_transition')),
  from_class_id SMALLINT NOT NULL REFERENCES land_cover_classes(id),
  to_class_id   SMALLINT NOT NULL REFERENCES land_cover_classes(id),
  area_ha       NUMERIC(14, 2),
  geom          geometry(MultiPolygon, 4326) NOT NULL,
  CONSTRAINT change_polygons_geom_valid CHECK (ST_IsValid(geom))
);
CREATE INDEX change_polygons_geom_gix ON change_polygons USING GIST (geom);
CREATE INDEX change_polygons_type_idx ON change_polygons (from_layer_id, to_layer_id, change_type);
