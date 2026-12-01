-- Skema EDS UMKM (Dokumen Desain Bab 7). Dijalankan otomatis oleh PostgreSQL saat inisialisasi pertama.
CREATE SCHEMA IF NOT EXISTS raw;
CREATE SCHEMA IF NOT EXISTS stg;
CREATE SCHEMA IF NOT EXISTS dwh;
CREATE SCHEMA IF NOT EXISTS meta;

-- ============ META ============
CREATE TABLE meta.load_log (
  load_id         SERIAL PRIMARY KEY,
  run_id          TEXT NOT NULL,
  nama_berkas     TEXT NOT NULL,
  ukuran_byte     BIGINT,
  jumlah_baris    INT,
  checksum_sha256 TEXT,
  status          TEXT NOT NULL CHECK (status IN ('SELESAI', 'GAGAL')),
  mulai           TIMESTAMPTZ,
  selesai         TIMESTAMPTZ,
  catatan         TEXT
);
CREATE TABLE meta.dq_rule (
  kode      TEXT PRIMARY KEY,
  dimensi   TEXT NOT NULL,
  deskripsi TEXT NOT NULL,
  ambang    NUMERIC(5,2) NOT NULL,
  jenis     TEXT NOT NULL
);
CREATE TABLE meta.dq_log (
  dq_id        SERIAL PRIMARY KEY,
  run_id       TEXT NOT NULL,
  kode_aturan  TEXT NOT NULL REFERENCES meta.dq_rule (kode),
  sumber       TEXT NOT NULL,
  baris_diuji  INT NOT NULL,
  baris_lolos  INT NOT NULL,
  skor         NUMERIC(6,2) NOT NULL,
  lolos_ambang BOOLEAN NOT NULL,
  dicatat_pada TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE meta.data_dictionary (
  skema       TEXT NOT NULL,
  tabel       TEXT NOT NULL,
  kolom       TEXT NOT NULL,
  tipe        TEXT,
  deskripsi   TEXT,
  klasifikasi TEXT,
  pemilik     TEXT,
  PRIMARY KEY (skema, tabel, kolom)
);

-- ============ RAW (salinan apa adanya, semua TEXT) ============
CREATE TABLE raw.transaksi (
  transaksi_id TEXT, kategori_produk TEXT, platform_ecommerce TEXT, provinsi_penjual TEXT,
  provinsi_pembeli TEXT, wilayah_pengiriman TEXT, nilai_transaksi_bruto_idr TEXT,
  diskon_voucher_platform_idr TEXT, ongkos_kirim_riil_idr TEXT, subsidi_gratis_ongkir_idr TEXT,
  sumber_berkas TEXT, run_id TEXT, dimuat_pada TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE raw.referensi_provinsi (
  nama TEXT, pulau TEXT, kelompok TEXT, sumber_berkas TEXT, run_id TEXT, dimuat_pada TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE raw.aturan_klasifikasi (
  kelas TEXT, definisi TEXT, sumber_berkas TEXT, run_id TEXT, dimuat_pada TIMESTAMPTZ DEFAULT now()
);
CREATE TABLE raw.ulasan (
  ulasan_id TEXT, transaksi_id TEXT, rating TEXT, tanggal_ulasan TEXT, teks TEXT,
  sumber_berkas TEXT, run_id TEXT, dimuat_pada TIMESTAMPTZ DEFAULT now()
);

-- ============ STAGING (bersih, bertipe benar; dikosongkan tiap eksekusi) ============
CREATE TABLE stg.transaksi (
  transaksi_id TEXT, kategori TEXT, platform TEXT, provinsi_penjual TEXT, provinsi_pembeli TEXT,
  wilayah TEXT, nilai_bruto BIGINT, diskon BIGINT, ongkir BIGINT, subsidi BIGINT,
  pulau_penjual TEXT, pulau_pembeli TEXT, flag_konsisten_wilayah BOOLEAN, flag_pencilan BOOLEAN,
  sumber_berkas TEXT, run_id TEXT
);
CREATE TABLE stg.ulasan (
  ulasan_id TEXT, transaksi_id TEXT, rating SMALLINT, tanggal_ulasan DATE, teks_masking TEXT,
  sentimen TEXT, topik TEXT, panjang_teks INT, sumber_berkas TEXT, run_id TEXT
);
CREATE TABLE stg.reject_transaksi (
  reject_id SERIAL PRIMARY KEY, run_id TEXT NOT NULL, kode_aturan TEXT NOT NULL, isi_baris JSONB
);
CREATE TABLE stg.reject_ulasan (
  reject_id SERIAL PRIMARY KEY, run_id TEXT NOT NULL, kode_aturan TEXT NOT NULL, isi_baris JSONB
);

-- ============ WAREHOUSE (model bintang) ============
CREATE TABLE dwh.dim_provinsi (
  provinsi_key SERIAL PRIMARY KEY,
  nama         TEXT UNIQUE NOT NULL,
  pulau        TEXT NOT NULL,
  kelompok     TEXT NOT NULL CHECK (kelompok IN ('Jawa', 'Luar Jawa'))
);
CREATE TABLE dwh.dim_platform (
  platform_key  SERIAL PRIMARY KEY,
  nama_platform TEXT UNIQUE NOT NULL
);
CREATE TABLE dwh.dim_kategori (
  kategori_key  SERIAL PRIMARY KEY,
  nama_kategori TEXT UNIQUE NOT NULL
);
CREATE TABLE dwh.dim_wilayah_kirim (
  wilayah_kirim_key SERIAL PRIMARY KEY,
  kelas_pengiriman  TEXT UNIQUE NOT NULL,
  definisi          TEXT
);

CREATE TABLE dwh.fact_transaksi (
  transaksi_key        SERIAL PRIMARY KEY,
  transaksi_id         TEXT UNIQUE NOT NULL CHECK (transaksi_id ~ '^TRX_UMKM_2026_[0-9]{5}$'),
  platform_key         INT NOT NULL REFERENCES dwh.dim_platform (platform_key),
  kategori_key         INT NOT NULL REFERENCES dwh.dim_kategori (kategori_key),
  wilayah_kirim_key    INT NOT NULL REFERENCES dwh.dim_wilayah_kirim (wilayah_kirim_key),
  provinsi_penjual_key INT NOT NULL REFERENCES dwh.dim_provinsi (provinsi_key),
  provinsi_pembeli_key INT NOT NULL REFERENCES dwh.dim_provinsi (provinsi_key),
  nilai_bruto          BIGINT NOT NULL CHECK (nilai_bruto > 0),
  diskon               BIGINT NOT NULL CHECK (diskon >= 0),
  ongkir               BIGINT NOT NULL CHECK (ongkir > 0),
  subsidi              BIGINT NOT NULL CHECK (subsidi >= 0),
  nilai_neto           BIGINT GENERATED ALWAYS AS (nilai_bruto - diskon) STORED,
  beban_ongkir_pembeli BIGINT GENERATED ALWAYS AS (ongkir - subsidi) STORED,
  rasio_ongkir         NUMERIC(8,4) GENERATED ALWAYS AS (ongkir::numeric / nilai_bruto) STORED,
  flag_konsisten_wilayah BOOLEAN NOT NULL,
  flag_pencilan        BOOLEAN NOT NULL,
  run_id               TEXT NOT NULL,
  sumber_berkas        TEXT NOT NULL,
  CHECK (diskon <= nilai_bruto AND subsidi <= ongkir)
);
CREATE TABLE dwh.fact_ulasan (
  ulasan_key     SERIAL PRIMARY KEY,
  ulasan_id      TEXT UNIQUE NOT NULL,
  transaksi_key  INT NOT NULL REFERENCES dwh.fact_transaksi (transaksi_key),
  rating         SMALLINT NOT NULL CHECK (rating BETWEEN 1 AND 5),
  tanggal_ulasan DATE NOT NULL,
  teks_masking   TEXT NOT NULL,
  sentimen       TEXT NOT NULL CHECK (sentimen IN ('positif', 'negatif', 'netral')),
  topik          TEXT,
  panjang_teks   INT CHECK (panjang_teks >= 10),
  run_id         TEXT NOT NULL,
  sumber_berkas  TEXT NOT NULL
);

CREATE INDEX ix_ft_platform  ON dwh.fact_transaksi (platform_key);
CREATE INDEX ix_ft_kategori  ON dwh.fact_transaksi (kategori_key);
CREATE INDEX ix_ft_wilayah   ON dwh.fact_transaksi (wilayah_kirim_key);
CREATE INDEX ix_ft_penjual   ON dwh.fact_transaksi (provinsi_penjual_key);
CREATE INDEX ix_ft_pembeli   ON dwh.fact_transaksi (provinsi_pembeli_key);
CREATE INDEX ix_fu_transaksi ON dwh.fact_ulasan (transaksi_key);
CREATE INDEX ix_fu_tanggal   ON dwh.fact_ulasan (tanggal_ulasan);
