# Panduan Dashboard Metabase (4 halaman)

## A. Sambungkan database (sekali saja)

1. Jalankan `docker compose up -d metabase`, buka http://localhost:3000, tunggu halaman pengaturan awal.
2. Buat akun admin (bebas), pilih bahasa. Pada "Tambahkan data Anda" pilih **PostgreSQL** dan isi:

| Isian | Nilai |
|---|---|
| Nama tampilan | eds |
| Host | `db` (bukan localhost, karena Metabase berjalan di kontainer) |
| Port | 5432 |
| Nama database | `eds` |
| Username | `analis_demo` |
| Password | nilai `ANALYST_PASSWORD` pada `.env` (bawaan: `analis_dev_2026`) |

3. Simpan. Buka **Admin > Databases > eds > Sync database schema now** bila tabel belum muncul.

## B. Buat 12 pertanyaan

Untuk tiap Q1 sampai Q12 pada `dashboard/metabase_questions.sql`: **+ Baru > Pertanyaan SQL > database eds >
tempel kueri > Visualisasikan > pilih jenis grafik > Simpan** (beri nama sesuai nomor, misal "Q3 Beban vs subsidi
per wilayah"). Jenis grafik tertera pada komentar tiap kueri.

## C. Susun 4 dashboard

**+ Baru > Dasbor**, lalu tambahkan pertanyaan:

| Dasbor | Pertanyaan | Filter yang ditambahkan |
|---|---|---|
| 1. Ringkasan Eksekutif | Q1 (kartu angka: gmv, jumlah_transaksi, aov, intensitas_voucher_pct, cakupan_subsidi_pct, ulasan_negatif_pct), Q2 | tidak ada |
| 2. Beban Logistik | Q3, Q4 | tidak ada |
| 3. Platform dan Kategori | Q5, Q6, Q7, Q8 | tidak ada |
| 4. Suara Pembeli dan Kualitas Data | Q9, Q10, Q11, Q12 | tidak ada |

Catatan: kueri bersumber dari view agregat, sehingga filter platform/kategori/wilayah pada level baris tidak
tersedia untuk semua kartu. Untuk filter interaktif, buat varian kueri dengan variabel Metabase
(`WHERE ... [[AND kolom = {{variabel}}]]`) langsung pada `dwh.fact_transaksi` bila diperlukan.

## D. Angka yang harus muncul (untuk verifikasi replikasi)

| Kartu | Nilai |
|---|---|
| gmv | 3.196.933.000 |
| jumlah_transaksi | 10.000 |
| aov | 319.693 |
| intensitas_voucher_pct | 5,24 |
| cakupan_subsidi_pct | 40,75 |
| Q3: 3T | rasio ongkir 26,7%; cakupan subsidi 30,9% |
| Q3: Intra-Kota | rasio ongkir 3,4%; cakupan subsidi 71,9% |
| Q7 porsi penjual Jawa | 64,42 |
| Q9: 3T | negatif 41,1% (data sintetis) |
| Q12: CONS-03 | skor 95,55 (di bawah ambang 98) |

## E. Opsi: akses khusus tampilan (viewer)

Buat koneksi kedua dengan `viewer_demo` (password `VIEWER_PASSWORD`) untuk pengguna yang hanya boleh membaca
lima view agregat (sesuai kebijakan akses pada Dokumen Desain Subbab 10.3).
