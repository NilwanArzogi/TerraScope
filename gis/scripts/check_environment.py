"""Memeriksa apakah lingkungan Python siap untuk pipeline GIS TerraScope.

Jalankan dari folder root project:
    python gis/scripts/check_environment.py
"""

from __future__ import annotations

import importlib
import shutil
import sys

REQUIRED_PACKAGES = ["numpy", "pandas", "shapely", "pyproj", "geopandas", "rasterio", "requests"]


def check_python() -> bool:
    ok = sys.version_info >= (3, 10)
    print(f"[{'OK' if ok else 'FAIL'}] Python {sys.version.split()[0]} (minimal 3.10)")
    return ok


def check_packages() -> bool:
    all_ok = True
    for name in REQUIRED_PACKAGES:
        try:
            module = importlib.import_module(name)
            version = getattr(module, "__version__", "unknown")
            print(f"[OK]   {name} {version}")
        except ImportError:
            print(f"[FAIL] {name} belum terpasang (pip install -r gis/scripts/requirements.txt)")
            all_ok = False
    return all_ok


def check_gdal() -> None:
    try:
        import rasterio

        print(f"[OK]   GDAL (via rasterio) {rasterio.__gdal_version__}")
    except Exception:  
        print("[WARN] Versi GDAL tidak terbaca dari rasterio")

    gdalinfo = shutil.which("gdalinfo")
    if gdalinfo:
        print(f"[OK]   gdalinfo ditemukan: {gdalinfo}")
    else:
        print("[INFO] gdalinfo tidak ada di PATH (opsional; tersedia lewat QGIS atau OSGeo4W)")


def main() -> int:
    print("TerraScope - pemeriksaan lingkungan GIS\n")
    ok = check_python()
    ok = check_packages() and ok
    check_gdal()
    print("\nHasil:", "siap digunakan" if ok else "ada yang perlu diperbaiki")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
