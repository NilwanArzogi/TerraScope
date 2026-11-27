# Sumber Data

Status: **kandidat**. Semua detail (tahun tersedia, lisensi, skema kelas) harus diverifikasi
langsung dari halaman resmi dataset sebelum dipakai di Phase 2. Jangan menulis angka tahun
atau lisensi di dokumentasi final sebelum diperiksa.

## Syarat dataset utama untuk change detection

- Dibuat dengan metode yang sama di semua tahun (konsisten), agar perbedaan antartahun
  mencerminkan perubahan lahan, bukan perubahan algoritma.
- Gratis dan lisensinya mengizinkan penggunaan ulang dengan atribusi.
- Resolusi cukup untuk skala kota (10-30 m).

## Kandidat

| Dataset | Resolusi | Catatan | Peran |
| --- | --- | --- | --- |
| Esri / Impact Observatory 10 m Annual Land Use Land Cover | 10 m | Seri tahunan dengan metode seragam; periksa rentang tahun, lisensi (kemungkinan CC BY 4.0), dan lokasi unduhan resmi | Kandidat utama |
| Copernicus Global Land Service CGLS-LC100 | 100 m | Seri tahunan, lebih kasar; periksa rentang tahun dan lisensi | Cadangan |
| Dynamic World (Sentinel-2) | 10 m | Perlu akun Google Earth Engine untuk ekspor; periksa syarat penggunaan | Opsional |
| ESA WorldCover 2020 dan 2021 | 10 m | Dua rilis dibuat dengan versi algoritma berbeda; ESA tidak menyarankannya untuk deteksi perubahan | Hanya visualisasi, bukan dasar change detection |

## Batas administrasi

Natural Earth hanya mencakup level provinsi (admin-1), sehingga tidak cukup untuk analisis
kota/kabupaten/kecamatan. Kandidat untuk level yang lebih rinci: OpenStreetMap (lisensi ODbL,
wajib atribusi dan share-alike) atau geoBoundaries (periksa lisensi). Putuskan di Phase 2.

## Rencana pemetaan kelas (draf, untuk Esri Annual LULC)

Skema kelas dataset asli harus dibaca dari metadata resmi, lalu dipetakan ke 6 kelas TerraScope:

| Kelas TerraScope | Kelas asli (draf) |
| --- | --- |
| tree_cover | Trees |
| cropland | Crops |
| grassland | Rangeland |
| water | Water |
| built_up | Built area |
| bare_land | Bare ground |
| (dikecualikan) | Flooded vegetation, Snow/ice, Clouds |

Kelas yang dikecualikan harus didokumentasikan dampaknya terhadap total luas wilayah.

## Area studi MVP (usulan)

Kota Medan dan sekitarnya, dengan dua tahun yang tersedia pada dataset terpilih.
Mulai dari area kecil sebelum memperluas ke tingkat provinsi.
