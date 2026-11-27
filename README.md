# TerraScope

Aplikasi web GIS untuk menjelajahi dan menganalisis pertumbuhan wilayah terbangun (urban growth) dan perubahan tutupan lahan dari dataset geospasial terbuka.

**Status: Phase 1 (scaffold).** Yang sudah ada: struktur project, PostgreSQL + PostGIS lewat Docker, backend Express + TypeScript + Zod dengan endpoint `/api/health`, frontend React + Vite + Tailwind dengan layout GIS (belum ada peta), dan skema database awal. Fitur analisis dan peta ditambahkan bertahap (lihat [docs/roadmap.md](docs/roadmap.md)).

## Teknologi

| Bagian | Teknologi |
| --- | --- |
| Frontend | React, TypeScript, Vite, Tailwind CSS, Lucide React |
| Backend | Node.js, Express, TypeScript, Zod |
| Database | PostgreSQL 16 + PostGIS 3.4 (Docker) |
| Pemrosesan GIS | Python, GeoPandas, Rasterio, Shapely, GDAL, QGIS |

## Prasyarat (Windows)

| Software | Versi | Cek di PowerShell |
| --- | --- | --- |
| Node.js (LTS) | 20 atau lebih baru | `node -v` |
| Git | terbaru | `git --version` |
| Docker Desktop | terbaru (aktifkan WSL 2) | `docker --version` dan `docker compose version` |
| Python | 3.10 atau lebih baru (untuk Phase 2) | `python --version` |
| QGIS | LTR terbaru (untuk Phase 2, opsional sekarang) | dibuka dari Start Menu |

## Instalasi

1. Buat folder `D:\Projects\TerraScope`, lalu ekstrak isi ZIP ke sana sehingga file `README.md` berada langsung di `D:\Projects\TerraScope\README.md`.
2. Buka folder tersebut di VS Code, lalu buka terminal (Terminal > New Terminal, PowerShell).
3. Salin file environment:

   ```powershell
   Copy-Item .env.example .env
   Copy-Item backend\.env.example backend\.env
   Copy-Item frontend\.env.example frontend\.env
   ```

   Ganti `change_me_terrascope` dengan password pilihan Anda. Password di `.env` (root) dan `DATABASE_URL` di `backend\.env` harus sama.

4. Inisialisasi git (opsional tetapi disarankan):

   ```powershell
   git init
   git add .
   git commit -m "chore: initial TerraScope scaffold"
   ```

## Menjalankan

Pastikan Docker Desktop sudah berjalan, lalu dari folder root:

```powershell
# 1. Database PostGIS
docker compose up -d
docker compose ps          # tunggu status "healthy"

# 2. Pasang dependensi (sekali saja)
npm run install:all

# 3. Backend (terminal 1)
npm run dev:backend

# 4. Frontend (terminal 2)
npm run dev:frontend
```

Buka http://localhost:5173. Panel "System status" di sidebar menunjukkan status API dan database.

## Verifikasi

- API: buka http://localhost:4000/api/health. Respons yang benar berisi `"status": "ok"` dan versi PostGIS.
- Tabel database:

  ```powershell
  docker compose exec db psql -U terrascope -d terrascope -c "\dt"
  ```

  (ganti `terrascope` bila Anda mengubah `POSTGRES_USER` atau `POSTGRES_DB`).
- Type check: `npm run typecheck`.

## Environment GIS (untuk Phase 2)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r gis\scripts\requirements.txt
python gis\scripts\check_environment.py
```

Jika PowerShell menolak menjalankan `Activate.ps1`, jalankan sekali: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

## Struktur Project

```
TerraScope/
├── frontend/          React + Vite + Tailwind (layout GIS, belum ada peta)
├── backend/           Express + TypeScript + Zod (REST API)
├── gis/
│   ├── scripts/       Skrip Python untuk pipeline pemrosesan
│   ├── data/          Dataset mentah (tidak di-commit)
│   ├── processed/     Hasil olahan (tidak di-commit)
│   └── documentation/ Sumber data dan alur pemrosesan
├── database/
│   ├── migrations/    SQL yang dijalankan otomatis saat database pertama dibuat
│   └── seeds/         Data hasil proses siap impor
├── docs/              Arsitektur dan roadmap
├── docker-compose.yml
└── README.md
```

## Pemecahan Masalah

| Masalah | Solusi |
| --- | --- |
| Port 5432 sudah dipakai (PostgreSQL lain di Windows) | Ubah `POSTGRES_PORT` di `.env` (mis. 5433) dan port pada `DATABASE_URL` di `backend\.env`, lalu `docker compose up -d` ulang |
| Sidebar menampilkan "API Unreachable" | Backend belum berjalan; jalankan `npm run dev:backend` |
| API berjalan tetapi database "Down" | Cek `docker compose ps` dan kecocokan password antara `.env` dan `backend\.env` |
| Tabel tidak ada setelah mengubah file di `database/migrations` | Migrasi hanya dijalankan saat volume masih kosong. Reset dengan `npm run db:reset` (menghapus semua data database) |
| Backend berhenti dengan "Invalid environment configuration" | `backend\.env` belum dibuat atau `DATABASE_URL` kosong |
| `npm` diblokir PowerShell | Jalankan `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` |

## Kebijakan Data

- Hanya dataset gratis dengan lisensi yang jelas; sumber, tahun, dan lisensi dicatat di `gis/documentation/data-sources.md`.
- Dataset utama untuk change detection harus konsisten antartahun. ESA WorldCover 2020 dan 2021 tidak dipakai sebagai dasar utama karena dibuat dengan versi algoritma yang berbeda.
- Tidak ada statistik buatan atau angka acak: semua grafik berasal dari data hasil proses.
- Perhitungan luas memakai CRS terproyeksi atau `geography`, tidak pernah dari derajat lintang/bujur.
- Dataset mentah dan raster hasil olahan tidak di-commit ke Git.

