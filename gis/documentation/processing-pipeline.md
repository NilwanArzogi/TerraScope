# Alur Pemrosesan GIS (rencana Phase 2)

1. Unduh atau impor dataset asli ke `gis/data/`.
2. Validasi file (dapat dibuka, CRS terbaca, nodata terdefinisi).
3. Baca metadata: resolusi, CRS, tahun, skema kelas, lisensi.
4. Reproyeksi bila perlu (CRS terproyeksi untuk perhitungan luas, mis. UTM zona 47N / EPSG:32647 untuk Sumatera Utara bagian timur; periksa zona sesuai area studi).
5. Clip ke area studi.
6. Normalisasi kelas ke 6 kelas TerraScope.
7. Hitung luas per kelas per wilayah (hektar).
8. Change detection antara dua tahun (analisis raster, tanpa vektorisasi yang tidak perlu).
9. Simpan keluaran ke `gis/processed/`.
10. Impor hasil ke PostGIS (tabel pada `database/migrations/002_core_schema.sql`).
11. Sajikan lewat API backend.

Asumsi dan keterbatasan dicatat di sini setiap kali skrip baru ditambahkan.
