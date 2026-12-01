-- View analitik (Dokumen Desain Subbab 7.6). Dashboard hanya membaca view ini.
CREATE VIEW dwh.v_kpi_ringkasan AS
SELECT COUNT(*)                                              AS jumlah_transaksi,
       SUM(nilai_bruto)                                      AS gmv,
       ROUND(AVG(nilai_bruto))                               AS aov,
       SUM(diskon)                                           AS total_diskon,
       ROUND(100.0 * SUM(diskon) / SUM(nilai_bruto), 2)      AS intensitas_voucher_pct,
       SUM(ongkir)                                           AS total_ongkir,
       SUM(subsidi)                                          AS total_subsidi,
       ROUND(100.0 * SUM(subsidi) / SUM(ongkir), 2)          AS cakupan_subsidi_pct,
       SUM(beban_ongkir_pembeli)                             AS beban_ongkir_pembeli,
       (SELECT ROUND(100.0 * COUNT(*) FILTER (WHERE sentimen = 'negatif') / NULLIF(COUNT(*), 0), 2)
          FROM dwh.fact_ulasan)                              AS ulasan_negatif_pct
FROM dwh.fact_transaksi;

CREATE VIEW dwh.v_beban_wilayah AS
SELECT w.kelas_pengiriman,
       COUNT(*)                                               AS transaksi,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)     AS porsi_transaksi_pct,
       ROUND(AVG(f.ongkir))                                   AS rata2_ongkir,
       ROUND(AVG(f.subsidi))                                  AS rata2_subsidi,
       ROUND(100.0 * SUM(f.ongkir) / SUM(f.nilai_bruto), 1)   AS rasio_ongkir_pct,
       ROUND(100.0 * SUM(f.subsidi) / SUM(f.ongkir), 1)       AS cakupan_subsidi_pct,
       ROUND((100 * percentile_cont(0.5) WITHIN GROUP (ORDER BY f.rasio_ongkir))::numeric, 1) AS median_rasio_ongkir_pct
FROM dwh.fact_transaksi f
JOIN dwh.dim_wilayah_kirim w ON w.wilayah_kirim_key = f.wilayah_kirim_key
GROUP BY w.kelas_pengiriman;

CREATE VIEW dwh.v_platform AS
SELECT p.nama_platform,
       COUNT(*)                                                         AS transaksi,
       SUM(f.nilai_bruto)                                               AS gmv,
       ROUND(100.0 * SUM(f.nilai_bruto) / SUM(SUM(f.nilai_bruto)) OVER (), 2) AS porsi_gmv_pct,
       ROUND(AVG(f.nilai_bruto))                                        AS aov,
       ROUND(100.0 * SUM(f.subsidi) / SUM(f.ongkir), 1)                 AS cakupan_subsidi_pct
FROM dwh.fact_transaksi f
JOIN dwh.dim_platform p ON p.platform_key = f.platform_key
GROUP BY p.nama_platform;

CREATE VIEW dwh.v_kategori AS
SELECT k.nama_kategori,
       COUNT(*)                                                         AS transaksi,
       SUM(f.nilai_bruto)                                               AS gmv,
       ROUND(100.0 * SUM(f.nilai_bruto) / SUM(SUM(f.nilai_bruto)) OVER (), 2) AS porsi_gmv_pct,
       ROUND(AVG(f.nilai_bruto))                                        AS aov,
       ROUND((100 * percentile_cont(0.5) WITHIN GROUP (ORDER BY f.rasio_ongkir))::numeric, 1) AS median_rasio_ongkir_pct
FROM dwh.fact_transaksi f
JOIN dwh.dim_kategori k ON k.kategori_key = f.kategori_key
GROUP BY k.nama_kategori;

CREATE VIEW dwh.v_provinsi_pembeli AS
SELECT pv.nama AS provinsi_pembeli, pv.pulau, pv.kelompok,
       COUNT(*)                                              AS transaksi,
       SUM(f.nilai_bruto)                                    AS gmv,
       SUM(f.ongkir)                                         AS total_ongkir,
       SUM(f.beban_ongkir_pembeli)                           AS beban_ongkir_pembeli,
       ROUND(100.0 * SUM(f.ongkir) / SUM(f.nilai_bruto), 1)  AS rasio_ongkir_pct,
       ROUND(100.0 * SUM(f.subsidi) / SUM(f.ongkir), 1)      AS cakupan_subsidi_pct
FROM dwh.fact_transaksi f
JOIN dwh.dim_provinsi pv ON pv.provinsi_key = f.provinsi_pembeli_key
GROUP BY pv.nama, pv.pulau, pv.kelompok;

CREATE VIEW dwh.v_konsentrasi_penjual AS
SELECT pv.nama AS provinsi_penjual, pv.pulau, pv.kelompok,
       COUNT(*)                                            AS transaksi,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2)  AS porsi_transaksi_pct,
       SUM(f.nilai_bruto)                                  AS gmv
FROM dwh.fact_transaksi f
JOIN dwh.dim_provinsi pv ON pv.provinsi_key = f.provinsi_penjual_key
GROUP BY pv.nama, pv.pulau, pv.kelompok;

CREATE VIEW dwh.v_ulasan_sentimen AS
SELECT w.kelas_pengiriman,
       CASE WHEN f.rasio_ongkir >= 0.3 THEN 'ongkir >= 30% nilai' ELSE 'ongkir < 30% nilai' END AS rentang_rasio_ongkir,
       COUNT(*)                                                                AS ulasan,
       COUNT(*) FILTER (WHERE u.sentimen = 'negatif')                          AS ulasan_negatif,
       ROUND(100.0 * COUNT(*) FILTER (WHERE u.sentimen = 'negatif') / COUNT(*), 1) AS negatif_pct
FROM dwh.fact_ulasan u
JOIN dwh.fact_transaksi f ON f.transaksi_key = u.transaksi_key
JOIN dwh.dim_wilayah_kirim w ON w.wilayah_kirim_key = f.wilayah_kirim_key
GROUP BY w.kelas_pengiriman, 2;

CREATE VIEW dwh.v_ulasan_topik AS
SELECT sentimen, topik, COUNT(*) AS ulasan,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (PARTITION BY sentimen), 1) AS porsi_dalam_sentimen_pct
FROM dwh.fact_ulasan
GROUP BY sentimen, topik;

CREATE VIEW dwh.v_dq_skor AS
SELECT l.run_id, l.kode_aturan, r.dimensi, r.deskripsi, l.sumber, l.baris_diuji, l.baris_lolos,
       l.skor, r.ambang, l.lolos_ambang
FROM meta.dq_log l
JOIN meta.dq_rule r ON r.kode = l.kode_aturan
WHERE l.run_id = (SELECT run_id FROM meta.load_log WHERE status = 'SELESAI' ORDER BY selesai DESC, load_id DESC LIMIT 1);
