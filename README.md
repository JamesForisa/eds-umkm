# EDS UMKM: Platform Analitik Beban Logistik dan Subsidi Ongkir UMKM E-Commerce

Prototipe Enterprise Data System (mata kuliah EDS). Tiga sumber data (CSV, JSON, teks ulasan) diproses oleh
pipeline ETL Python, dimuat ke data warehouse PostgreSQL (model bintang), diukur kualitasnya, lalu disajikan
lewat dashboard Metabase. Desain lengkap: lihat *Dokumen Desain Sistem* dan *Laporan Akhir*.

## 1. Sumber data

| Berkas (`data/raw/`) | Jenis | Isi | Asal |
|---|---|---|---|
| `transaksi.csv` | Terstruktur | 10.000 transaksi, 10 kolom | Dataset Kaggle *Indonesia UMKM E-commerce Consumer Behavior 2026* (kolom terpilih; penulis: luthfimuthathohirin) |
| `referensi_wilayah.json` | Semi-terstruktur | 38 provinsi, pulau, kelompok, 4 aturan klasifikasi | Dibangkitkan `scripts/buat_data_tambahan.py` (kompilasi mahasiswa) |
| `ulasan_pelanggan.jsonl` | Tidak terstruktur | 2.040 ulasan mentah (teks bebas) | **Data sintetis** deterministik (seed 42) yang ditautkan ke `transaksi_id` |

> Ulasan adalah data sintetis untuk mendemonstrasikan pengelolaan data tidak terstruktur. Hasil sentimen
> bukan temuan empiris. Dataset kecil (kurang dari 2 MB) sehingga disertakan langsung pada repositori.

## 2. Prasyarat

- Docker Desktop (atau Docker Engine + Compose v2), Git. Ruang disk sekitar 2 GB. Port 5432 dan 3000 bebas.
- Tidak perlu memasang Python, PostgreSQL, atau Metabase secara manual.

## 3. Langkah replikasi (hasil harus sama dengan yang dilaporkan)

```bash
git clone <URL_REPOSITORI> eds-umkm && cd eds-umkm
cp .env.example .env            # Windows CMD: copy .env.example .env
docker compose up -d db         # membuat skema, view, peran, dan akun (otomatis, ~20 detik)
docker compose run --rm etl     # menjalankan pipeline ETL (build image pertama kali ~1-2 menit)
docker compose exec db psql -U eds -d eds -f /scripts/cek_nilai_kontrol.sql
```

Keluaran langkah terakhir harus memuat **LULUS** pada seluruh 11 baris:

| Ukuran | Nilai harapan |
|---|---|
| jumlah transaksi | 10000 |
| total nilai bruto | 3196933000 |
| total diskon | 167644000 |
| total ongkir | 391123000 |
| total subsidi | 159402000 |
| ulasan bersih | 1844 |
| dim_provinsi / dim_platform / dim_kategori / dim_wilayah_kirim | 38 / 5 / 7 / 4 |
| antar-pulau tidak konsisten (CONS-03) | 215 |

Ringkasan keluaran ETL (`docker compose run --rm etl`) juga mencetak skor kualitas. Nilai penting:
CONS-03 = 95,55% (di bawah ambang 98%, ini temuan yang disengaja), VAL-02 S3 = 95,98%, reject transaksi = 0,
reject ulasan = 196.

### Dashboard (Metabase)

```bash
docker compose up -d metabase   # buka http://localhost:3000 (start pertama 1-3 menit)
```

Ikuti `docs/PANDUAN_METABASE.md` (koneksi database dan pembuatan 4 halaman dashboard dari
`dashboard/metabase_questions.sql`).

## 4. Pengujian

```bash
docker compose run --rm etl pytest -q /app/tests          # 8 uji (aturan kualitas, masking, nilai kontrol)
docker compose run --rm etl python main.py --dry-run      # seluruh logika tanpa database, mencetak nilai kontrol
```

Tanpa Docker (Python 3.12): `pip install -r etl/requirements.txt && pytest -q` dari akar repositori.

Idempotensi: jalankan `docker compose run --rm etl` dua kali; jumlah baris `dwh.fact_transaksi` tetap 10000.

## 5. Struktur repositori

```
docker-compose.yml        layanan db (PostgreSQL 16), etl (Python), metabase
.env.example              contoh konfigurasi (salin menjadi .env)
data/raw/                 landing zone: tiga berkas sumber
etl/                      main.py (orkestrasi), quality.py (aturan DQ), transform.py, text.py, kamus.py
sql/                      01_schema (raw, stg, dwh, meta), 02_views, 03_roles, 04_users.sh
scripts/                  buat_data_tambahan.py (pembangkit S2, S3), cek_nilai_kontrol.sql
tests/                    test_etl.py
dashboard/                metabase_questions.sql (12 pertanyaan dashboard)
docs/                     PANDUAN_METABASE.md
```

## 6. Arsitektur singkat

`data/raw` (landing) → ETL Python (extract, validasi, transformasi) → PostgreSQL `raw` → `stg` → `dwh`
(model bintang: 2 fakta, 4 dimensi) + `meta` (load_log, dq_log, dq_rule, data_dictionary) → view `dwh.v_*` →
Metabase. Akses basis data memakai empat peran (`role_engineer`, `role_steward`, `role_analyst`, `role_viewer`);
ETL berjalan sebagai `etl_user`, dashboard sebagai `analis_demo` atau `viewer_demo`.

## 7. Pemecahan masalah

| Gejala | Penyebab | Tindakan |
|---|---|---|
| `port is already allocated` | Port 5432 atau 3000 terpakai | Hentikan layanan lain, atau ubah angka kiri pada `ports` di `docker-compose.yml` |
| `password authentication failed` | `.env` diubah setelah volume dibuat | `docker compose down -v` lalu ulangi dari langkah 2 (menghapus data) |
| Skema tidak ada / `relation ... does not exist` | Skrip `sql/` hanya jalan saat volume baru | `docker compose down -v` lalu `docker compose up -d db` |
| `permission denied` oleh `etl_user` | Peran tidak terbentuk | Periksa `docker compose logs db`; sebagai cadangan jalankan ETL dengan `-e DB_USER=eds -e DB_PASSWORD=<POSTGRES_PASSWORD>` |
| `ERR-06: koneksi gagal` | Database belum siap | Tunggu hingga `docker compose ps` menampilkan db `healthy`, ulangi ETL |
| TIME-02 tampil di bawah ambang | Berkas lebih dari 24 jam sejak diterima (waktu modifikasi berkas) | Wajar; aturan berjenis peringatan dan tidak mengubah data. Atur `SLA_JAM` bila perlu |
| Windows: `bad interpreter` pada `04_users.sh` | Akhir baris CRLF | Pastikan `.gitattributes` terbaca (`git config core.autocrlf false`) lalu kloning ulang |

Reset penuh: `docker compose down -v`.

## 8. Mengganti data

Untuk memakai data lain, letakkan berkas dengan skema yang sama pada `data/raw/` (nama berkas tetap), lalu
jalankan ETL. Nilai kontrol pada langkah 3 hanya berlaku untuk data yang disertakan. Untuk membangkitkan ulang
S2 dan S3: `python scripts/buat_data_tambahan.py` (hasil identik secara bit dengan berkas yang disertakan).

## 9. Catatan keamanan

`.env` tidak ikut repositori (lihat `.gitignore`). Port database dan Metabase hanya dibuka ke `localhost`.
Teks ulasan dimasking dari nomor telepon dan email sebelum masuk ke `dwh`.
