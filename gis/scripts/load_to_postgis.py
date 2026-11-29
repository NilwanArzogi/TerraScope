"""Load the processed Kota Medan results into PostgreSQL/PostGIS.

Reads from gis/processed (created by the earlier scripts) and writes to the tables defined in
database/migrations. The database connection comes from DATABASE_URL in backend/.env.

WARNING: this script is a full reload. It empties dataset_metadata, admin_regions, land_cover_layers,
land_cover_statistics, change_detection_results and change_polygons first (land_cover_classes is kept),
then fills them again inside ONE transaction. If anything fails, nothing is changed.

Source values of the 9-class dataset are mapped to TerraScope classes by CLASS_MAP below.
Change polygons are created only for new built-up and built-up loss, split at kecamatan borders.
"""

import datetime as dt
import json
import re
import sys
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import psycopg
import rasterio
from dotenv import dotenv_values
from rasterio.features import rasterize, shapes
from shapely.geometry import MultiPolygon, mapping, shape
from shapely.validation import make_valid

from detect_change_medan import CHANGE_CODES, YEAR_FROM, YEAR_TO

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "gis" / "processed"
ENV_PATH = ROOT / "backend" / ".env"
TILE_CRS = "EPSG:32647"

CLASS_MAP = {2: 1, 5: 2, 11: 3, 1: 4, 7: 5, 8: 6, 4: 7}
POLYGON_CHANGE_TYPES = {"new_built_up": CHANGE_CODES["new_built_up"], "built_up_loss": CHANGE_CODES["built_up_loss"]}
CITY_NAME = "Kota Medan"
PIXEL_HA = 0.01 


def get_database_url() -> str:
    url = dotenv_values(ENV_PATH).get("DATABASE_URL")
    if not url:
        sys.exit(f"DATABASE_URL not found in {ENV_PATH}")
    return url


def slugify(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def to_multipolygon(geometry) -> MultiPolygon:
    geometry = make_valid(geometry) if not geometry.is_valid else geometry
    if geometry.geom_type == "Polygon":
        return MultiPolygon([geometry])
    if geometry.geom_type == "MultiPolygon":
        return geometry
    parts = [g for g in geometry.geoms if g.geom_type in ("Polygon", "MultiPolygon")]
    polygons = []
    for part in parts:
        polygons.extend(part.geoms if part.geom_type == "MultiPolygon" else [part])
    return MultiPolygon(polygons)


def add_dataset(cur, **fields) -> int:
    columns = ", ".join(fields)
    placeholders = ", ".join(f"%({key})s" for key in fields)
    cur.execute(f"INSERT INTO dataset_metadata ({columns}) VALUES ({placeholders}) RETURNING id", fields)
    return cur.fetchone()[0]


def insert_metadata(cur, today: dt.date) -> dict:
    lulc_common = {
        "source": "Impact Observatory / Esri / Microsoft (Planetary Computer, io-lulc-annual-v02)",
        "source_url": "https://planetarycomputer.microsoft.com/dataset/io-lulc-annual-v02",
        "spatial_resolution_m": 10,
        "crs": "EPSG:32647",
    }
    ids = {}
    for year in (YEAR_FROM, YEAR_TO):
        raw = add_dataset(
            cur, name=f"10m Annual Land Use Land Cover (9-class) V2, {year}", license="CC BY 4.0",
            data_year=year, coverage="UTM tile 47N", is_processed=False, **lulc_common,
        )
        ids[f"lulc_{year}"] = add_dataset(
            cur, name=f"Land cover clipped to Kota Medan, {year}", license="CC BY 4.0 (derived)",
            data_year=year, coverage="Kota Medan", is_processed=True, processing_date=today,
            derived_from_id=raw, notes="Clipped to the OSM-derived boundary; pixels outside set to nodata.",
            **lulc_common,
        )
    ids["boundary"] = add_dataset(
        cur, name="Kota Medan kecamatan boundaries", source="OpenStreetMap contributors (Overpass API)",
        source_url="https://www.openstreetmap.org/copyright", license="ODbL 1.0", spatial_resolution_m=None,
        crs="EPSG:4326", coverage="21 kecamatan of Kota Medan", is_processed=True, processing_date=today,
        notes="Assembled from OSM relations (admin_level=6). Not official boundaries: about 278 km2 versus 265.10 km2 reported by BPS.",
    )
    ids["change"] = add_dataset(
        cur, name=f"Land-cover change {YEAR_FROM}-{YEAR_TO}, Kota Medan",
        source="Derived from the two clipped land-cover rasters", license="CC BY 4.0 (land cover), ODbL (boundaries)",
        data_year=YEAR_TO, spatial_resolution_m=10, crs="EPSG:32647", coverage="Kota Medan",
        is_processed=True, processing_date=today, derived_from_id=ids[f"lulc_{YEAR_TO}"],
        notes="Indicative only: not validated against field data. Classification noise is possible, especially near the coast.",
    )
    return ids


def insert_regions(cur, boundary_dataset_id: int) -> dict[str, int]:
    gdf = gpd.read_file(PROCESSED / "medan_kecamatan.geojson").sort_values("name")
    region_ids = {}
    for _, row in gdf.iterrows():
        geometry = to_multipolygon(row.geometry)
        cur.execute(
            """INSERT INTO admin_regions (code, name, level, source_dataset_id, geom)
               VALUES (%s, %s, 'district', %s, ST_Multi(ST_SetSRID(ST_GeomFromGeoJSON(%s), 4326)))
               RETURNING id""",
            (slugify(row["name"]), row["name"], boundary_dataset_id, json.dumps(mapping(geometry))),
        )
        region_ids[row["name"]] = cur.fetchone()[0]

    cur.execute(
        """INSERT INTO admin_regions (code, name, level, source_dataset_id, geom)
           SELECT %s, %s, 'city', %s, ST_Multi(ST_CollectionExtract(ST_Union(geom), 3))
           FROM admin_regions WHERE level = 'district' RETURNING id""",
        (slugify(CITY_NAME), CITY_NAME, boundary_dataset_id),
    )
    region_ids[CITY_NAME] = cur.fetchone()[0]
    cur.execute("UPDATE admin_regions SET parent_id = %s WHERE level = 'district'", (region_ids[CITY_NAME],))
    cur.execute("UPDATE admin_regions SET area_ha = ROUND((ST_Area(geom::geography) / 10000)::numeric, 2)")
    return region_ids


def insert_layers(cur, dataset_ids: dict) -> dict[int, int]:
    layer_ids = {}
    for year in (YEAR_FROM, YEAR_TO):
        cur.execute(
            "INSERT INTO land_cover_layers (dataset_id, year, file_path, notes) VALUES (%s, %s, %s, %s) RETURNING id",
            (dataset_ids[f"lulc_{year}"], year, f"gis/processed/lulc_medan_{year}.tif",
             "GeoTIFF kept on disk; only the reference is stored in the database."),
        )
        layer_ids[year] = cur.fetchone()[0]
    return layer_ids


def insert_statistics(cur, region_ids: dict, layer_ids: dict) -> int:
    df = pd.read_csv(PROCESSED / f"kecamatan_landcover_{YEAR_FROM}_{YEAR_TO}.csv")
    unknown = set(df["class_value"]) - set(CLASS_MAP)
    if unknown:
        raise ValueError(f"Source class values without a mapping: {sorted(unknown)}")
    df["class_id"] = df["class_value"].map(CLASS_MAP)

    city = df.groupby(["year", "class_id"], as_index=False)["area_ha"].sum()
    city["kecamatan"] = CITY_NAME
    df = pd.concat([df[["kecamatan", "year", "class_id", "area_ha"]], city], ignore_index=True)

    rows = [
        (region_ids[r.kecamatan], layer_ids[int(r.year)], int(r.class_id), round(float(r.area_ha), 2),
         int(round(r.area_ha / PIXEL_HA)))
        for r in df.itertuples()
    ]
    cur.executemany(
        "INSERT INTO land_cover_statistics (region_id, layer_id, class_id, area_ha, pixel_count) VALUES (%s, %s, %s, %s, %s)",
        rows,
    )
    return len(rows)


def insert_transitions(cur, region_ids: dict, layer_ids: dict) -> int:
    df = pd.read_csv(PROCESSED / f"kecamatan_transitions_{YEAR_FROM}_{YEAR_TO}.csv")
    df["from_id"] = df["from_value"].map(CLASS_MAP)
    df["to_id"] = df["to_value"].map(CLASS_MAP)
    if df[["from_id", "to_id"]].isna().any().any():
        raise ValueError("Transition table contains source class values without a mapping.")

    city = df.groupby(["from_id", "to_id"], as_index=False)["area_ha"].sum()
    city["kecamatan"] = CITY_NAME
    df = pd.concat([df[["kecamatan", "from_id", "to_id", "area_ha"]], city], ignore_index=True)

    rows = [
        (region_ids[r.kecamatan], layer_ids[YEAR_FROM], layer_ids[YEAR_TO], int(r.from_id), int(r.to_id),
         round(float(r.area_ha), 2))
        for r in df.itertuples()
    ]
    cur.executemany(
        """INSERT INTO change_detection_results
           (region_id, from_layer_id, to_layer_id, from_class_id, to_class_id, area_ha)
           VALUES (%s, %s, %s, %s, %s, %s)""",
        rows,
    )
    return len(rows)


def insert_change_polygons(cur, region_ids: dict, layer_ids: dict) -> int:
    """Polygonize new built-up and built-up loss, split by kecamatan and by from/to class."""
    gdf = gpd.read_file(PROCESSED / "medan_kecamatan.geojson").sort_values("name").reset_index(drop=True)
    names = gdf["name"].tolist()
    gdf_utm = gdf.to_crs(TILE_CRS)

    with rasterio.open(PROCESSED / f"change_medan_{YEAR_FROM}_{YEAR_TO}.tif") as src_c, \
         rasterio.open(PROCESSED / f"lulc_medan_{YEAR_FROM}.tif") as src_a, \
         rasterio.open(PROCESSED / f"lulc_medan_{YEAR_TO}.tif") as src_b:
        change, a, b = src_c.read(1), src_a.read(1).astype("int32"), src_b.read(1).astype("int32")
        transform = src_c.transform
        labels = rasterize(
            [(geom, i + 1) for i, geom in enumerate(gdf_utm.geometry)],
            out_shape=change.shape, transform=transform, fill=0, dtype="uint8",
        ).astype("int32")

    combined = (labels * 256 + a * 16 + b).astype("int32")

    records = []
    for change_type, code in POLYGON_CHANGE_TYPES.items():
        mask = (change == code) & (labels > 0)
        for geom, value in shapes(combined, mask=mask, transform=transform, connectivity=8):
            value = int(value)
            region, rest = divmod(value, 256)
            from_value, to_value = divmod(rest, 16)
            polygon = shape(geom)
            records.append(
                (change_type, names[region - 1], CLASS_MAP[from_value], CLASS_MAP[to_value], polygon.area / 10_000, polygon)
            )

    if not records:
        return 0
    geo = gpd.GeoSeries([r[5] for r in records], crs=TILE_CRS).to_crs(4326)
    rows = [
        (layer_ids[YEAR_FROM], layer_ids[YEAR_TO], region_ids[r[1]], r[0], r[2], r[3], round(r[4], 2),
         to_multipolygon(g).wkb)
        for r, g in zip(records, geo)
    ]
    cur.executemany(
        """INSERT INTO change_polygons
           (from_layer_id, to_layer_id, region_id, change_type, from_class_id, to_class_id, area_ha, geom)
           VALUES (%s, %s, %s, %s, %s, %s, %s, ST_Multi(ST_SetSRID(ST_GeomFromWKB(%s), 4326)))""",
        rows,
    )
    return len(rows)


def verify(cur) -> None:
    print("\nVerification:")
    for table in ("dataset_metadata", "admin_regions", "land_cover_layers", "land_cover_statistics",
                  "change_detection_results", "change_polygons"):
        cur.execute(f"SELECT count(*) FROM {table}")
        print(f"  {table:<26} {cur.fetchone()[0]:>8,} rows")

    cur.execute("SELECT count(*) FROM admin_regions WHERE NOT ST_IsValid(geom)")
    print(f"  invalid region geometries   {cur.fetchone()[0]}")
    cur.execute("SELECT count(*) FROM change_polygons WHERE NOT ST_IsValid(geom)")
    print(f"  invalid change geometries   {cur.fetchone()[0]}")

    cur.execute(
        """SELECT l.year, s.area_ha FROM land_cover_statistics s
           JOIN land_cover_layers l ON l.id = s.layer_id
           JOIN admin_regions r ON r.id = s.region_id
           WHERE r.level = 'city' AND s.class_id = 5 ORDER BY l.year"""
    )
    for year, area in cur.fetchall():
        print(f"  built-up {year} (city, from database): {float(area):,.1f} ha")

    cur.execute("SELECT change_type, ROUND(SUM(area_ha)::numeric, 1) FROM change_polygons GROUP BY change_type ORDER BY 1")
    for change_type, area in cur.fetchall():
        print(f"  change polygons {change_type:<15} {float(area):,.1f} ha")

    summary = pd.read_csv(PROCESSED / f"kecamatan_summary_{YEAR_FROM}_{YEAR_TO}.csv")
    print(f"  (CSV check) new built-up {summary['new_built_up_ha'].sum():,.1f} ha, "
          f"built-up loss {summary['built_up_loss_ha'].sum():,.1f} ha")


def main() -> None:
    today = dt.date.today()
    with psycopg.connect(get_database_url()) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """TRUNCATE change_polygons, change_detection_results, land_cover_statistics,
                   land_cover_layers, admin_regions, dataset_metadata RESTART IDENTITY CASCADE"""
            )
            dataset_ids = insert_metadata(cur, today)
            region_ids = insert_regions(cur, dataset_ids["boundary"])
            layer_ids = insert_layers(cur, dataset_ids)
            print(f"Regions inserted: {len(region_ids)} (kecamatan + city)")
            print(f"Land-cover statistics rows: {insert_statistics(cur, region_ids, layer_ids):,}")
            print(f"Transition rows: {insert_transitions(cur, region_ids, layer_ids):,}")
            print(f"Change polygons: {insert_change_polygons(cur, region_ids, layer_ids):,}")
            verify(cur)
        conn.commit()
    print("\nDone. All data committed to the database.")


if __name__ == "__main__":
    main()