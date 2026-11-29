"""Compute land-cover and built-up statistics per kecamatan (2017 -> 2023).

Input : gis/processed/medan_kecamatan.geojson, lulc_medan_<year>.tif
Output (all in gis/processed, not committed to Git):
  kecamatan_summary_<from>_<to>.csv      built-up area, growth and change types per kecamatan
  kecamatan_landcover_<from>_<to>.csv    area of every land-cover class per kecamatan and year
  kecamatan_transitions_<from>_<to>.csv  from-class / to-class area per kecamatan

Areas are pixel counts x pixel area (10 m x 10 m = 0.01 ha) in EPSG:32647, never degrees.
Uses classify_change() from detect_change_medan.py, so pixels with nodata/clouds/snow are excluded.
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize

from detect_change_medan import BUILT, CHANGE_CODES, CLASS_NAMES, YEAR_FROM, YEAR_TO, classify_change

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "gis" / "processed"
BOUNDARY_PATH = PROCESSED / "medan_kecamatan.geojson"
TILE_CRS = "EPSG:32647"


def compute_stats(boundary_path: Path, path_from: Path, path_to: Path, out_dir: Path) -> None:
    gdf = gpd.read_file(boundary_path).sort_values("name").reset_index(drop=True).to_crs(TILE_CRS)
    names = gdf["name"].tolist()
    n_regions = len(names)

    with rasterio.open(path_from) as src_a, rasterio.open(path_to) as src_b:
        if (src_a.shape, src_a.transform, src_a.crs) != (src_b.shape, src_b.transform, src_b.crs):
            raise ValueError("The two rasters do not share the same grid.")
        a, b = src_a.read(1), src_b.read(1)
        transform, shape = src_a.transform, src_a.shape
        pixel_ha = abs(src_a.res[0] * src_a.res[1]) / 10_000

    shapes = [(geom, i + 1) for i, geom in enumerate(gdf.geometry)]
    labels = rasterize(shapes, out_shape=shape, transform=transform, fill=0, dtype="uint8").astype("int32")

    change, valid = classify_change(a, b)
    unassigned = int(np.count_nonzero(valid & (labels == 0)))
    print(f"Valid pixels without a kecamatan: {unassigned:,} ({unassigned * pixel_ha:,.2f} ha)")

    def count(mask: np.ndarray) -> np.ndarray:
        return np.bincount(labels[mask], minlength=n_regions + 1)[1:]

    valid_px = count(valid)
    built_a, built_b = count(valid & (a == BUILT)), count(valid & (b == BUILT))
    new_px = count(change == CHANGE_CODES["new_built_up"])
    loss_px = count(change == CHANGE_CODES["built_up_loss"])
    remained_px = count(change == CHANGE_CODES["remained_built_up"])

    with np.errstate(divide="ignore", invalid="ignore"):
        growth_pct = np.where(built_a > 0, (built_b - built_a) / built_a * 100, np.nan)

    summary = pd.DataFrame(
        {
            "kecamatan": names,
            "polygon_area_ha": (gdf.area / 10_000).round(2),
            "analysed_area_ha": (valid_px * pixel_ha).round(2),
            f"built_up_{YEAR_FROM}_ha": (built_a * pixel_ha).round(2),
            f"built_up_{YEAR_TO}_ha": (built_b * pixel_ha).round(2),
            "net_change_ha": ((built_b - built_a) * pixel_ha).round(2),
            "growth_pct": np.round(growth_pct, 2),
            "new_built_up_ha": (new_px * pixel_ha).round(2),
            "built_up_loss_ha": (loss_px * pixel_ha).round(2),
            "remained_built_up_ha": (remained_px * pixel_ha).round(2),
            f"built_share_{YEAR_FROM}_pct": np.round(built_a / np.maximum(valid_px, 1) * 100, 2),
            f"built_share_{YEAR_TO}_pct": np.round(built_b / np.maximum(valid_px, 1) * 100, 2),
        }
    )

    rows = []
    for year, arr in ((YEAR_FROM, a), (YEAR_TO, b)):
        keys = labels[valid] * 16 + arr[valid].astype("int32")
        table = np.bincount(keys, minlength=(n_regions + 1) * 16).reshape(n_regions + 1, 16)
        for region in range(1, n_regions + 1):
            for value in range(16):
                if table[region, value] > 0:
                    rows.append(
                        {
                            "kecamatan": names[region - 1],
                            "year": year,
                            "class_value": value,
                            "class_name": CLASS_NAMES.get(value, "Unknown"),
                            "area_ha": round(float(table[region, value]) * pixel_ha, 2),
                        }
                    )
    landcover = pd.DataFrame(rows)

    keys = labels[valid] * 256 + a[valid].astype("int32") * 16 + b[valid].astype("int32")
    table = np.bincount(keys, minlength=(n_regions + 1) * 256)
    rows = []
    for code in np.nonzero(table)[0]:
        region, rest = divmod(int(code), 256)
        if region == 0:
            continue
        from_value, to_value = divmod(rest, 16)
        rows.append(
            {
                "kecamatan": names[region - 1],
                "from_value": from_value,
                "from_class": CLASS_NAMES.get(from_value, "Unknown"),
                "to_value": to_value,
                "to_class": CLASS_NAMES.get(to_value, "Unknown"),
                "area_ha": round(float(table[code]) * pixel_ha, 2),
            }
        )
    transitions = pd.DataFrame(rows)

    suffix = f"{YEAR_FROM}_{YEAR_TO}"
    summary.to_csv(out_dir / f"kecamatan_summary_{suffix}.csv", index=False)
    landcover.to_csv(out_dir / f"kecamatan_landcover_{suffix}.csv", index=False)
    transitions.to_csv(out_dir / f"kecamatan_transitions_{suffix}.csv", index=False)

    show = summary.sort_values("new_built_up_ha", ascending=False)
    print(f"\nBuilt-up change per kecamatan, {YEAR_FROM} -> {YEAR_TO} (sorted by new built-up area):")
    print(
        show[["kecamatan", f"built_up_{YEAR_FROM}_ha", f"built_up_{YEAR_TO}_ha", "net_change_ha",
              "growth_pct", "new_built_up_ha", "built_up_loss_ha"]].to_string(index=False)
    )
    print(f"\nTotal built-up {YEAR_FROM}: {summary[f'built_up_{YEAR_FROM}_ha'].sum():,.1f} ha")
    print(f"Total built-up {YEAR_TO}: {summary[f'built_up_{YEAR_TO}_ha'].sum():,.1f} ha")
    print(f"Saved 3 CSV files to {out_dir}")


def main() -> None:
    compute_stats(
        BOUNDARY_PATH,
        PROCESSED / f"lulc_medan_{YEAR_FROM}.tif",
        PROCESSED / f"lulc_medan_{YEAR_TO}.tif",
        PROCESSED,
    )


if __name__ == "__main__":
    main()