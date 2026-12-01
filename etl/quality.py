"""Aturan kualitas data (Bab 8 Dokumen Desain) untuk S1 (transaksi) dan S3 (ulasan)."""
import re
import pandas as pd
import transform as tf
import text as tx

ID_POLA = r'^TRX_UMKM_2026_\d{5}$'
KOLOM_S1 = ['transaksi_id', 'kategori_produk', 'platform_ecommerce', 'provinsi_penjual',
            'provinsi_pembeli', 'wilayah_pengiriman', 'nilai_transaksi_bruto_idr',
            'diskon_voucher_platform_idr', 'ongkos_kirim_riil_idr', 'subsidi_gratis_ongkir_idr']
KOLOM_S3 = ['ulasan_id', 'transaksi_id', 'rating', 'tanggal_ulasan', 'teks']
GANTI_NAMA = {'kategori_produk': 'kategori', 'platform_ecommerce': 'platform',
              'wilayah_pengiriman': 'wilayah', 'nilai_transaksi_bruto_idr': 'nilai_bruto',
              'diskon_voucher_platform_idr': 'diskon', 'ongkos_kirim_riil_idr': 'ongkir',
              'subsidi_gratis_ongkir_idr': 'subsidi'}

# kode: (dimensi, deskripsi, ambang %, jenis)
ATURAN = {
    'COMP-01': ('Completeness', 'Kolom wajib tidak kosong', 100, 'Penolakan'),
    'UNIQ-01': ('Uniqueness', 'transaksi_id unik; ulasan tidak duplikat', 100, 'Penolakan'),
    'VAL-01': ('Validity', 'Format ID benar; bruto > 0; diskon, ongkir, subsidi valid', 100, 'Penolakan'),
    'VAL-02': ('Validity', 'Teks ulasan minimal 10 karakter', 95, 'Penolakan'),
    'ACC-01': ('Accuracy', 'Diskon <= bruto dan subsidi <= ongkir', 100, 'Penolakan'),
    'CONS-01': ('Consistency', 'Intra-Kota: provinsi penjual = pembeli', 100, 'Penandaan'),
    'CONS-02': ('Consistency', 'Antar-Kota Satu Pulau: pulau sama, provinsi beda', 100, 'Penandaan'),
    'CONS-03': ('Consistency', 'Antar-Pulau: pulau penjual <> pembeli', 98, 'Penandaan'),
    'TIME-01': ('Timeliness', 'Tanggal ulasan <= tanggal muat', 100, 'Penolakan'),
    'TIME-02': ('Timeliness', 'Berkas dimuat <= 24 jam setelah diterima', 100, 'Peringatan'),
    'REC-01': ('Accuracy', 'Rekonsiliasi jumlah dan total nilai raw vs warehouse', 100, 'Operasional'),
    'REF-01': ('Consistency', 'transaksi_id ulasan ada pada transaksi', 100, 'Operasional'),
}


def _catat(logs, kode, sumber, diuji, lolos):
    logs.append({'kode_aturan': kode, 'sumber': sumber, 'baris_diuji': int(diuji), 'baris_lolos': int(lolos)})


def cek_skema(df, kolom, nama):
    hilang = [k for k in kolom if k not in df.columns]
    if hilang:
        raise ValueError(f'ERR-02: skema {nama} tidak sesuai, kolom hilang: {hilang}')


def proses_transaksi(raw, pulau):
    """Validasi, penolakan, pengayaan S1. Mengembalikan (bersih, reject, logs)."""
    cek_skema(raw, KOLOM_S1, 'S1 transaksi')
    df = raw[KOLOM_S1].copy()
    for c in KOLOM_S1:
        df[c] = df[c].astype(str).str.strip()
    n, logs = len(df), []
    uang = df[KOLOM_S1[6:]].apply(pd.to_numeric, errors='coerce')
    bruto, diskon, ongkir, subsidi = (uang[c] for c in KOLOM_S1[6:])

    ok_comp = (df[KOLOM_S1] != '').all(axis=1)
    ok_uniq = ~df.duplicated('transaksi_id', keep='first')
    ok_val = (df['transaksi_id'].str.match(ID_POLA) & uang.notna().all(axis=1)
              & (bruto > 0) & (diskon >= 0) & (ongkir > 0) & (subsidi >= 0))
    ok_acc = (diskon <= bruto) & (subsidi <= ongkir)
    for kode, m in [('COMP-01', ok_comp), ('UNIQ-01', ok_uniq), ('VAL-01', ok_val), ('ACC-01', ok_acc)]:
        _catat(logs, kode, 'S1', n, m.sum())

    kode = pd.Series('', index=df.index)
    for k, m in [('COMP-01', ok_comp), ('VAL-01', ok_val), ('UNIQ-01', ok_uniq), ('ACC-01', ok_acc)]:
        kode = kode.mask((kode == '') & ~m, k)
    reject = df[kode != ''].copy()
    reject['kode_aturan'] = kode[kode != '']

    bersih = df[kode == ''].rename(columns=GANTI_NAMA).copy()
    for c in ['nilai_bruto', 'diskon', 'ongkir', 'subsidi']:
        bersih[c] = pd.to_numeric(bersih[c]).astype('int64')
    bersih = tf.uji_konsistensi(tf.tambah_pulau(bersih, pulau))
    bersih = tf.tandai_pencilan(bersih)

    w = bersih['wilayah']
    for kd, nama, kol in [('CONS-01', 'Intra-Kota', 'ok_intra'),
                          ('CONS-02', 'Antar-Kota Satu Pulau', 'ok_satu_pulau'),
                          ('CONS-03', 'Antar-Pulau Jawa-Luar Jawa', 'ok_antar_pulau')]:
        sub = bersih[w == nama]
        _catat(logs, kd, 'S1', len(sub), sub[kol].sum())
    bersih = bersih.drop(columns=['ok_intra', 'ok_satu_pulau', 'ok_antar_pulau'])
    return bersih, reject, logs


def proses_ulasan(raw, id_valid, tanggal_muat):
    """Validasi, masking, dan analitik teks S3. Mengembalikan (bersih, reject, logs)."""
    cek_skema(raw, KOLOM_S3, 'S3 ulasan')
    df = raw[KOLOM_S3].copy()
    df['teks'] = df['teks'].astype(str).map(tx.mask_pii)
    n, logs = len(df), []
    kosong = df['teks'].str.strip() == ''
    pendek = (df['teks'].str.len() < 10) & ~kosong
    dup = df.duplicated(['transaksi_id', 'teks', 'rating'], keep='first')
    tgl = pd.to_datetime(df['tanggal_ulasan'], errors='coerce')
    masa_depan = tgl > pd.Timestamp(tanggal_muat)
    _catat(logs, 'COMP-01', 'S3', n, (~kosong).sum())
    _catat(logs, 'VAL-02', 'S3', n, (~pendek).sum())
    _catat(logs, 'UNIQ-01', 'S3', n, (~dup).sum())
    _catat(logs, 'TIME-01', 'S3', n, (~masa_depan).sum())

    rating = pd.to_numeric(df['rating'], errors='coerce')
    kode = pd.Series('', index=df.index)
    kode = kode.mask(kosong, 'COMP-01')
    kode = kode.mask((kode == '') & (df['teks'].str.len() < 10), 'VAL-02')
    kode = kode.mask((kode == '') & (rating.isna() | ~rating.between(1, 5)), 'VAL-02')
    masih = kode == ''
    dup_urut = df[masih].duplicated(['transaksi_id', 'teks', 'rating'], keep='first')
    kode.loc[dup_urut[dup_urut].index] = 'UNIQ-01'
    kode = kode.mask((kode == '') & (tgl.isna() | masa_depan), 'TIME-01')
    ada = df['transaksi_id'].isin(id_valid)
    n_uji_ref = int((kode == '').sum())
    kode = kode.mask((kode == '') & ~ada, 'REF-01')
    _catat(logs, 'REF-01', 'S3', n_uji_ref, (kode == '').sum())

    reject = df[kode != ''].copy()
    reject['kode_aturan'] = kode[kode != '']
    bersih = df[kode == ''].copy()
    bersih['rating'] = pd.to_numeric(bersih['rating']).astype('int64')
    bersih['tanggal_ulasan'] = pd.to_datetime(bersih['tanggal_ulasan']).dt.strftime('%Y-%m-%d')
    bersih = bersih.rename(columns={'teks': 'teks_masking'})
    bersih['sentimen'] = bersih['teks_masking'].map(tx.sentimen)
    bersih['topik'] = bersih['teks_masking'].map(tx.topik)
    bersih['panjang_teks'] = bersih['teks_masking'].str.len()
    return bersih, reject, logs


def skor(log):
    s = round(100.0 * log['baris_lolos'] / log['baris_diuji'], 2) if log['baris_diuji'] else 100.0
    return s, s >= ATURAN[log['kode_aturan']][2]
