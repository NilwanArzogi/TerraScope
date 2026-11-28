"""Check LULC 10 m availability around Kota Medan (reads metadata only)."""

import planetary_computer
import pystac_client
import rasterio

STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
COLLECTION = "io-lulc-annual-v02"
MEDAN_BBOX = [98.55, 3.45, 98.80, 3.75]
YEARS = [2017, 2023]
TILE_CODE = "47N"  


def main() -> None:
    catalog = pystac_client.Client.open(STAC_URL, modifier=planetary_computer.sign_inplace)

    for year in YEARS:
        search = catalog.search(
            collections=[COLLECTION],
            bbox=MEDAN_BBOX,
            datetime=f"{year}-01-01/{year}-12-31",
        )
        wanted_id = f"{TILE_CODE}-{year}"
        items = [item for item in search.items() if item.id == wanted_id]

        if not items:
            print(f"\nYear {year}: tile {wanted_id} NOT found")
            continue

        item = items[0]
        print(f"\nYear {year}: tile {item.id} found")
        print(f"  bbox: {item.bbox}")
        with rasterio.open(item.assets["data"].href) as src:
            print(f"  crs: {src.crs}, resolution: {src.res}, dtype: {src.dtypes[0]}, nodata: {src.nodata}")
            print(f"  size: {src.width} x {src.height}")


if __name__ == "__main__":
    main()