"""Sanity-check the Kota Medan kecamatan boundaries (reads only, changes nothing)."""

from pathlib import Path

import geopandas as gpd

BOUNDARY_PATH = Path(__file__).resolve().parents[2] / "gis" / "processed" / "medan_kecamatan.geojson"
PROJECTED_CRS = "EPSG:32647"  
OVERLAP_THRESHOLD_HA = 1.0


def main() -> None:
    gdf = gpd.read_file(BOUNDARY_PATH)
    print(f"Features: {len(gdf)}, CRS: {gdf.crs}")
    print("All geometries valid:", bool(gdf.is_valid.all()))

    projected = gdf.to_crs(PROJECTED_CRS)
    gdf["area_ha"] = projected.area / 10_000 

    print("\nArea per kecamatan (hectares):")
    print(gdf[["name", "area_ha"]].sort_values("name").round(1).to_string(index=False))
    total_ha = gdf["area_ha"].sum()
    print(f"\nTotal area: {total_ha:,.0f} ha ({total_ha / 100:,.0f} km2)")

    geoms = projected.geometry.values
    names = gdf["name"].tolist()
    overlaps = []
    for i in range(len(geoms)):
        for j in range(i + 1, len(geoms)):
            overlap_ha = geoms[i].intersection(geoms[j]).area / 10_000
            if overlap_ha > OVERLAP_THRESHOLD_HA:
                overlaps.append((names[i], names[j], round(overlap_ha, 1)))

    print(f"\nOverlaps bigger than {OVERLAP_THRESHOLD_HA} ha: {len(overlaps)}")
    for a, b, area in overlaps:
        print(f"  {a} / {b}: {area} ha")


if __name__ == "__main__":
    main()