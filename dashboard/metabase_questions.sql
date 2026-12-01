-- 12 pertanyaan (questions) untuk dashboard Metabase. Seluruhnya membaca view dwh.v_*.
-- Di Metabase: + Baru > Pertanyaan SQL > pilih database "eds" > tempel kueri > pilih visualisasi > Simpan.

-- ===== HALAMAN 1: Ringkasan Eksekutif =====
-- Q1 (visualisasi: Number, satu kartu per kolom; atau Table)
SELECT gmv, jumlah_transaksi, aov, intensitas_voucher_pct, cakupan_subsidi_pct, ulasan_negatif_pct
FROM dwh.v_kpi_ringkasan;
-- Q2 (Pie/Bar) distribusi transaksi per kelas wilayah
SELECT kelas_pengiriman, transaksi, porsi_transaksi_pct FROM dwh.v_beban_wilayah ORDER BY transaksi DESC;

-- ===== HALAMAN 2: Beban Logistik =====
-- Q3 (Bar, 2 seri) INSIGHT UTAMA: beban ongkir vs cakupan subsidi per kelas wilayah
SELECT kelas_pengiriman, rasio_ongkir_pct, cakupan_subsidi_pct,
       rata2_ongkir, rata2_subsidi, median_rasio_ongkir_pct
FROM dwh.v_beban_wilayah
ORDER BY rasio_ongkir_pct;
-- Q4 (Bar horizontal) 10 provinsi pembeli dengan rasio ongkir tertinggi (minimal 50 transaksi)
SELECT provinsi_pembeli, transaksi, rasio_ongkir_pct, cakupan_subsidi_pct
FROM dwh.v_provinsi_pembeli WHERE transaksi >= 50
ORDER BY rasio_ongkir_pct DESC LIMIT 10;

-- ===== HALAMAN 3: Platform dan Kategori =====
-- Q5 (Bar) GMV dan porsi per platform
SELECT nama_platform, gmv, porsi_gmv_pct, aov, cakupan_subsidi_pct FROM dwh.v_platform ORDER BY gmv DESC;
-- Q6 (Table/Bar) kategori: porsi GMV, AOV, dan median rasio ongkir
SELECT nama_kategori, transaksi, porsi_gmv_pct, aov, median_rasio_ongkir_pct
FROM dwh.v_kategori ORDER BY median_rasio_ongkir_pct DESC;
-- Q7 (Number) konsentrasi penjual: porsi transaksi penjual dari Pulau Jawa
SELECT SUM(porsi_transaksi_pct) AS porsi_penjual_jawa_pct FROM dwh.v_konsentrasi_penjual WHERE kelompok = 'Jawa';
-- Q8 (Bar) 10 provinsi penjual terbesar
SELECT provinsi_penjual, transaksi, porsi_transaksi_pct FROM dwh.v_konsentrasi_penjual ORDER BY transaksi DESC LIMIT 10;

-- ===== HALAMAN 4: Suara Pembeli dan Kualitas Data =====
-- Q9 (Bar) persentase ulasan negatif per kelas wilayah (DATA SINTETIS)
SELECT kelas_pengiriman, SUM(ulasan_negatif) * 100.0 / SUM(ulasan) AS negatif_pct
FROM dwh.v_ulasan_sentimen GROUP BY kelas_pengiriman ORDER BY negatif_pct DESC;
-- Q10 (Bar) ulasan negatif menurut rentang rasio ongkir
SELECT rentang_rasio_ongkir, SUM(ulasan) AS ulasan, ROUND(SUM(ulasan_negatif) * 100.0 / SUM(ulasan), 1) AS negatif_pct
FROM dwh.v_ulasan_sentimen GROUP BY rentang_rasio_ongkir;
-- Q11 (Bar) topik keluhan pada ulasan negatif
SELECT topik, ulasan, porsi_dalam_sentimen_pct FROM dwh.v_ulasan_topik WHERE sentimen = 'negatif' ORDER BY ulasan DESC;
-- Q12 (Table, beri aturan format: skor < ambang = merah) skor kualitas data eksekusi terakhir
SELECT kode_aturan, dimensi, sumber, baris_diuji, baris_lolos, skor, ambang, lolos_ambang
FROM dwh.v_dq_skor ORDER BY kode_aturan, sumber;
