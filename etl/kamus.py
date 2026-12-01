"""Deskripsi kolom untuk meta.data_dictionary (metadata teknis). Format: (skema, tabel, kolom): (deskripsi, klasifikasi, pemilik)."""
DIR = 'Direktur Program KPUD'
KLAS = 'Internal'
DESKRIPSI = {
    ('dwh', 'fact_transaksi', 'transaksi_id'): ('Kunci alami transaksi dari S1', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'nilai_bruto'): ('Nilai transaksi bruto (Rp)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'diskon'): ('Diskon voucher platform (Rp)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'ongkir'): ('Ongkos kirim riil (Rp)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'subsidi'): ('Subsidi gratis ongkir (Rp)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'nilai_neto'): ('Nilai bruto dikurangi diskon (BR-01)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'beban_ongkir_pembeli'): ('Ongkir dikurangi subsidi (BR-02)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'rasio_ongkir'): ('Ongkir dibagi nilai bruto (BR-03)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'flag_konsisten_wilayah'): ('Hasil uji konsistensi label wilayah (BR-05 s.d. BR-07)', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'flag_pencilan'): ('Nilai bruto di atas Q3 + 1,5 x IQR', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'run_id'): ('Eksekusi pipeline yang memuat baris ini', KLAS, DIR),
    ('dwh', 'fact_transaksi', 'sumber_berkas'): ('Berkas sumber baris ini', KLAS, DIR),
    ('dwh', 'fact_ulasan', 'ulasan_id'): ('Kunci alami ulasan dari S3', KLAS, 'Kepala Layanan Pendampingan'),
    ('dwh', 'fact_ulasan', 'rating'): ('Rating pembeli 1 sampai 5', KLAS, 'Kepala Layanan Pendampingan'),
    ('dwh', 'fact_ulasan', 'teks_masking'): ('Teks ulasan setelah masking telepon dan email (BR-09)', KLAS, 'Kepala Layanan Pendampingan'),
    ('dwh', 'fact_ulasan', 'sentimen'): ('Sentimen hasil leksikon (BR-08)', KLAS, 'Kepala Layanan Pendampingan'),
    ('dwh', 'fact_ulasan', 'topik'): ('Topik hasil kata kunci', KLAS, 'Kepala Layanan Pendampingan'),
    ('dwh', 'dim_provinsi', 'pulau'): ('Kelompok pulau dari S2', 'Publik', 'Kepala Riset dan Kebijakan'),
    ('dwh', 'dim_provinsi', 'kelompok'): ('Jawa atau Luar Jawa', 'Publik', 'Kepala Riset dan Kebijakan'),
    ('raw', 'ulasan', 'teks'): ('Teks ulasan mentah, berpotensi memuat data pribadi', 'Terbatas', 'Kepala Layanan Pendampingan'),
}
