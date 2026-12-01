-- Jalankan: docker compose exec db psql -U eds -d eds -f /scripts/cek_nilai_kontrol.sql
SELECT ukuran, hasil, harapan, CASE WHEN hasil = harapan THEN 'LULUS' ELSE 'GAGAL' END AS status FROM (
  SELECT 1 AS n, 'jumlah transaksi' AS ukuran, COUNT(*)::text AS hasil, '10000' AS harapan FROM dwh.fact_transaksi
  UNION ALL SELECT 2, 'total nilai bruto',   SUM(nilai_bruto)::text, '3196933000' FROM dwh.fact_transaksi
  UNION ALL SELECT 3, 'total diskon',        SUM(diskon)::text,      '167644000'  FROM dwh.fact_transaksi
  UNION ALL SELECT 4, 'total ongkir',        SUM(ongkir)::text,      '391123000'  FROM dwh.fact_transaksi
  UNION ALL SELECT 5, 'total subsidi',       SUM(subsidi)::text,     '159402000'  FROM dwh.fact_transaksi
  UNION ALL SELECT 6, 'ulasan bersih',       COUNT(*)::text,         '1844'       FROM dwh.fact_ulasan
  UNION ALL SELECT 7, 'dim_provinsi',        COUNT(*)::text,         '38'         FROM dwh.dim_provinsi
  UNION ALL SELECT 8, 'dim_platform',        COUNT(*)::text,         '5'          FROM dwh.dim_platform
  UNION ALL SELECT 9, 'dim_kategori',        COUNT(*)::text,         '7'          FROM dwh.dim_kategori
  UNION ALL SELECT 10, 'dim_wilayah_kirim',  COUNT(*)::text,         '4'          FROM dwh.dim_wilayah_kirim
  UNION ALL SELECT 11, 'antar-pulau tidak konsisten (CONS-03)', COUNT(*)::text, '215'
         FROM dwh.fact_transaksi f JOIN dwh.dim_wilayah_kirim w ON w.wilayah_kirim_key = f.wilayah_kirim_key
         WHERE w.kelas_pengiriman = 'Antar-Pulau Jawa-Luar Jawa' AND NOT f.flag_konsisten_wilayah
) t ORDER BY n;
