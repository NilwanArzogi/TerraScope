"""Clip the 10 m land-cover tiles (2017 and 2023) to the Kota Medan boundary.

Input : gis/processed/medan_kecamatan.geojson  (from download_medan_boundaries.py)
Source: Planetary Computer collection io-lulc-annual-v02, tile 47N (read remotely, only the Medan window)
Output: gis/processed/lulc_medan_<year>.tif    (uint8, EPSG:32647, 10 m, nodata = 0, not committed to Git)

Land-cover data: Impact Observatory / Esri / Microsoft, CC BY 4.0.
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import planetary_computer
import pystac_client
import rasterio
from rasterio.features import geometry_mask
from rasterio.windows import Window

ROOT = Path(__file__).resolve().parents[2]
BOUNDARY_PATH = ROOT / "gis" / "processed" / "medan_kecamatan.geojson"
OUT_DIR = ROOT / "gis" / "processed"

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "io-lulc-annual-v02"
TILE_CODE = "47N"
TILE_CRS = "EPSG:32647"
YEARS = [2017, 2023]

# Class values of the 9-class dataset (value 0 = nodata)
CLASS_NAMES = {
    1: "Water",
    2: "Trees",
    4: "Flooded vegetation",
    5: "Crops",
    7: "Built area",
    8: "Bare ground",
    9: "Snow/ice",
    10: "Clouds",
    11: "Rangeland",
}


def load_city() -> tuple[list[float], object]:
    """Return the search bbox (lon/lat) and the merged Kota Medan polygon in the tile CRS."""
    gdf = gpd.read_file(BOUNDARY_PATH)
    bbox = [float(v) for v in gdf.total_bounds]
    city = gdf.to_crs(TILE_CRS).geometry.union_all()
    return bbox, city


def clip_to_city(src: rasterio.io.DatasetReader, city, out_path: Path, year: int) -> None:
    """Read only the window around the city, blank pixels outside the boundary, and save a GeoTIFF."""
    minx, miny, maxx, maxy = city.bounds
    row_start, col_start = src.index(minx, maxy)  
    row_stop, col_stop = src.index(maxx, miny) 
    window = Window.from_slices((row_start, row_stop + 1), (col_start, col_stop + 1))

    data = src.read(1, window=window)
    transform = src.window_transform(window)

    inside = geometry_mask([city], out_shape=data.shape, transform=transform, invert=True)
    data = np.where(inside, data, 0).astype("uint8")

    profile = {
        "driver": "GTiff",
        "height": data.shape[0],
        "width": data.shape[1],
        "count": 1,
        "dtype": "uint8",
        "crs": src.crs,
        "transform": transform,
        "nodata": 0,
        "compress": "deflate",
    }
    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(data, 1)
        dst.update_tags(
            source="Impact Observatory / Esri / Microsoft, 10m Annual LULC (9-class) V2",
            license="CC BY 4.0",
            year=str(year),
            clipped_to="Kota Medan (OpenStreetMap kecamatan boundaries, ODbL)",
        )

    pixel_ha = abs(src.res[0] * src.res[1]) / 10_000
    print(f"  saved {out_path.name}: {data.shape[1]} x {data.shape[0]} pixels")
    print(f"  boundary area: {city.area / 10_000:,.0f} ha, pixel area: {pixel_ha} ha")
    values, counts = np.unique(data[inside], return_counts=True)
    total_ha = 0.0
    for value, count in zip(values, counts):
        name = CLASS_NAMES.get(int(value), "UNKNOWN" if value else "nodata inside boundary")
        area_ha = count * pixel_ha
        total_ha += area_ha
        print(f"    class {int(value):>2} {name:<24} {count:>9,} px  {area_ha:>10,.1f} ha")
    print(f"  total inside boundary: {total_ha:,.0f} ha")


def main() -> None:
    bbox, city = load_city()
    catalog = pystac_client.Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    for year in YEARS:
        print(f"\nYear {year}")
        search = catalog.search(
            collections=[COLLECTION], bbox=bbox, datetime=f"{year}-01-01/{year}-12-31"
        )
        wanted_id = f"{TILE_CODE}-{year}"
        items = [item for item in search.items() if item.id == wanted_id]
        if not items:
            print(f"  tile {wanted_id} NOT found, skipping")
            continue
        with rasterio.open(items[0].assets["data"].href) as src:
            clip_to_city(src, city, OUT_DIR / f"lulc_medan_{year}.tif", year)


if __name__ == "__main__":
    main()