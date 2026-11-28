"""Download kecamatan boundaries around Kota Medan from OpenStreetMap (Overpass API).

Output files:
  gis/data/osm_medan_kecamatan_raw.json   raw Overpass response (not committed to Git)
  gis/processed/medan_kecamatan.geojson   the 21 official kecamatan as GeoJSON (not committed to Git)

Data: (c) OpenStreetMap contributors, ODbL. https://www.openstreetmap.org/copyright
"""

import json
from pathlib import Path

import requests
from shapely.geometry import LineString, MultiPolygon, mapping
from shapely.ops import linemerge, polygonize, unary_union
from shapely.validation import make_valid

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
SEARCH_BBOX = (3.40, 98.50, 3.85, 98.85)
ADMIN_LEVEL_KECAMATAN = "6"

OFFICIAL_KECAMATAN = [
    "Medan Kota", "Medan Sunggal", "Medan Helvetia", "Medan Denai", "Medan Barat",
    "Medan Deli", "Medan Tuntungan", "Medan Belawan", "Medan Amplas", "Medan Area",
    "Medan Johor", "Medan Marelan", "Medan Labuhan", "Medan Tembung", "Medan Maimun",
    "Medan Polonia", "Medan Baru", "Medan Perjuangan", "Medan Petisah", "Medan Timur",
    "Medan Selayang",
]

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RAW_PATH = PROJECT_ROOT / "gis" / "data" / "osm_medan_kecamatan_raw.json"
OUT_PATH = PROJECT_ROOT / "gis" / "processed" / "medan_kecamatan.geojson"


def normalize(name: str) -> str:
    """Lowercase, remove the word 'kecamatan' and extra spaces, so names can be compared."""
    name = name.lower().replace("kecamatan", "")
    return " ".join(name.split())


def fetch_relations() -> list[dict]:
    south, west, north, east = SEARCH_BBOX
    query = f"""
    [out:json][timeout:120];
    rel["boundary"="administrative"]["admin_level"="{ADMIN_LEVEL_KECAMATAN}"]({south},{west},{north},{east});
    out geom;
    """
    response = requests.post(
        OVERPASS_URL,
        data={"data": query},
        headers={"User-Agent": "TerraScope/0.1 (learning project)"},
        timeout=180,
    )
    response.raise_for_status()
    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAW_PATH.write_text(response.text, encoding="utf-8")
    return response.json()["elements"]


def polygonal_only(geometry):
    """Keep only polygon parts of a geometry and return a MultiPolygon (or None)."""
    if geometry.is_empty:
        return None
    if geometry.geom_type == "Polygon":
        return MultiPolygon([geometry])
    if geometry.geom_type == "MultiPolygon":
        return geometry
    parts = [g for g in getattr(geometry, "geoms", []) if g.geom_type in ("Polygon", "MultiPolygon")]
    if not parts:
        return None
    return polygonal_only(unary_union(parts))


def relation_to_multipolygon(relation: dict):
    """Build a MultiPolygon from the outer/inner ways of an OSM relation."""
    outer_lines, inner_lines = [], []
    for member in relation.get("members", []):
        if member.get("type") != "way" or "geometry" not in member:
            continue
        coords = [(p["lon"], p["lat"]) for p in member["geometry"]]
        if len(coords) < 2:
            continue
        (inner_lines if member.get("role") == "inner" else outer_lines).append(LineString(coords))

    if not outer_lines:
        return None
    outers = unary_union(list(polygonize(linemerge(outer_lines))))
    if outers.is_empty:
        return None
    shape = outers
    if inner_lines:
        inners = unary_union(list(polygonize(linemerge(inner_lines))))
        if not inners.is_empty:
            shape = shape.difference(inners)
    if not shape.is_valid:
        shape = make_valid(shape)
    return polygonal_only(shape)


def main() -> None:
    print("Downloading kecamatan boundaries from OpenStreetMap...")
    relations = fetch_relations()
    print(f"Relations with admin_level={ADMIN_LEVEL_KECAMATAN} in search box: {len(relations)}")

    wanted = {normalize(n): n for n in OFFICIAL_KECAMATAN}
    features = []
    for rel in relations:
        tags = rel.get("tags", {})
        name = tags.get("name", "")
        key = normalize(name)
        if key not in wanted:
            continue
        geometry = relation_to_multipolygon(rel)
        if geometry is None:
            print(f"  WARNING: could not build geometry for {name} (relation {rel['id']})")
            continue
        features.append(
            {
                "type": "Feature",
                "properties": {"name": wanted[key], "osm_relation_id": rel["id"], "osm_name": name},
                "geometry": mapping(geometry),
            }
        )

    found = {f["properties"]["name"] for f in features}
    missing = [n for n in OFFICIAL_KECAMATAN if n not in found]
    print(f"Matched official kecamatan: {len(found)} of {len(OFFICIAL_KECAMATAN)}")
    if missing:
        print("Missing:", ", ".join(missing))
        other_names = sorted({r.get("tags", {}).get("name", "(no name)") for r in relations})
        print("All admin_level 6 names found in the box:", ", ".join(other_names))

    collection = {
        "type": "FeatureCollection",
        "attribution": "(c) OpenStreetMap contributors, ODbL",
        "features": features,
    }
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUT_PATH.write_text(json.dumps(collection), encoding="utf-8")
    print(f"Saved {len(features)} features to {OUT_PATH}")


if __name__ == "__main__":
    main()