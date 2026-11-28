"""Detect land-cover change in Kota Medan between two clipped rasters (default 2017 -> 2023).

Input : gis/processed/lulc_medan_<year>.tif  (from clip_lulc_medan.py)
Output: gis/processed/change_medan_<from>_<to>.tif       change-type raster (uint8, nodata = 0)
        gis/processed/transition_medan_<from>_<to>.csv   from-class / to-class area table (hectares)

Change raster values: 1 new built-up, 2 remained built-up, 3 built-up loss,
4 other transition (between non-built classes), 5 unchanged non-built.
Pixels that are nodata, snow/ice or clouds in either year are excluded (value 0).
Analysis uses the original 9-class values; normalization to TerraScope classes comes later.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import rasterio

ROOT = Path(__file__).resolve().parents[2]
PROCESSED = ROOT / "gis" / "processed"
YEAR_FROM, YEAR_TO = 2017, 2023

BUILT = 7 
EXCLUDED_VALUES = [0, 9, 10]  

CLASS_NAMES = {
    1: "Water", 2: "Trees", 4: "Flooded vegetation", 5: "Crops", 7: "Built area",
    8: "Bare ground", 9: "Snow/ice", 10: "Clouds", 11: "Rangeland",
}

CHANGE_CODES = {
    "new_built_up": 1,
    "remained_built_up": 2,
    "built_up_loss": 3,
    "other_transition": 4,
    "unchanged_non_built": 5,
}


def classify_change(a: np.ndarray, b: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the change-type raster and the mask of pixels that can be compared."""
    valid = ~np.isin(a, EXCLUDED_VALUES) & ~np.isin(b, EXCLUDED_VALUES)
    built_a, built_b = a == BUILT, b == BUILT

    change = np.zeros(a.shape, dtype="uint8")
    change[valid & ~built_a & built_b] = CHANGE_CODES["new_built_up"]
    change[valid & built_a & built_b] = CHANGE_CODES["remained_built_up"]
    change[valid & built_a & ~built_b] = CHANGE_CODES["built_up_loss"]
    change[valid & ~built_a & ~built_b & (a != b)] = CHANGE_CODES["other_transition"]
    change[valid & ~built_a & ~built_b & (a == b)] = CHANGE_CODES["unchanged_non_built"]
    return change, valid


def transition_table(a: np.ndarray, b: np.ndarray, valid: np.ndarray, pixel_ha: float) -> pd.DataFrame:
    """Area (ha) of every from-class -> to-class combination."""
    pairs = a[valid].astype("int32") * 100 + b[valid].astype("int32")
    codes, counts = np.unique(pairs, return_counts=True)
    rows = []
    for code, count in zip(codes, counts):
        from_value, to_value = int(code // 100), int(code % 100)
        rows.append(
            {
                "from_value": from_value,
                "from_class": CLASS_NAMES.get(from_value, "Unknown"),
                "to_value": to_value,
                "to_class": CLASS_NAMES.get(to_value, "Unknown"),
                "pixels": int(count),
                "area_ha": round(float(count) * pixel_ha, 2),
            }
        )
    return pd.DataFrame(rows).sort_values("area_ha", ascending=False).reset_index(drop=True)


def detect_change(path_from: Path, path_to: Path, out_raster: Path, out_csv: Path) -> None:
    with rasterio.open(path_from) as src_a, rasterio.open(path_to) as src_b:
        if (src_a.shape, src_a.transform, src_a.crs) != (src_b.shape, src_b.transform, src_b.crs):
            raise ValueError("The two rasters do not share the same grid. Re-run clip_lulc_medan.py.")
        a, b = src_a.read(1), src_b.read(1)
        profile = src_a.profile.copy()
        pixel_ha = abs(src_a.res[0] * src_a.res[1]) / 10_000

    change, valid = classify_change(a, b)

    profile.update(dtype="uint8", count=1, nodata=0, compress="deflate")
    with rasterio.open(out_raster, "w", **profile) as dst:
        dst.write(change, 1)
        dst.update_tags(
            description="1 new built-up, 2 remained built-up, 3 built-up loss, 4 other transition, 5 unchanged non-built",
            source_years=f"{YEAR_FROM}->{YEAR_TO}",
            license="CC BY 4.0 (land cover); ODbL (boundary)",
        )

    table = transition_table(a, b, valid, pixel_ha)
    table.to_csv(out_csv, index=False)

    built_from = float(np.count_nonzero(valid & (a == BUILT))) * pixel_ha
    built_to = float(np.count_nonzero(valid & (b == BUILT))) * pixel_ha
    print(f"Compared pixels: {np.count_nonzero(valid):,} of {a.size:,} ({np.count_nonzero(valid) * pixel_ha:,.1f} ha)")
    print(f"Excluded pixels (nodata/clouds/snow): {np.count_nonzero(~valid):,}")
    print(f"\nBuilt-up area {YEAR_FROM}: {built_from:,.1f} ha")
    print(f"Built-up area {YEAR_TO}: {built_to:,.1f} ha")
    print(f"Net change: {built_to - built_from:+,.1f} ha ({(built_to - built_from) / built_from * 100:+.2f}%)")
    print("\nChange types:")
    for name, code in CHANGE_CODES.items():
        area = float(np.count_nonzero(change == code)) * pixel_ha
        print(f"  {name:<22} {area:>10,.1f} ha")
    print("\nTop 8 transitions where the class changed:")
    changed = table[table["from_value"] != table["to_value"]].head(8)
    print(changed[["from_class", "to_class", "area_ha"]].to_string(index=False))
    print(f"\nSaved: {out_raster.name}, {out_csv.name}")


def main() -> None:
    detect_change(
        PROCESSED / f"lulc_medan_{YEAR_FROM}.tif",
        PROCESSED / f"lulc_medan_{YEAR_TO}.tif",
        PROCESSED / f"change_medan_{YEAR_FROM}_{YEAR_TO}.tif",
        PROCESSED / f"transition_medan_{YEAR_FROM}_{YEAR_TO}.csv",
    )


if __name__ == "__main__":
    main()