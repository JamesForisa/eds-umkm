"""Uji unit dan uji penerimaan tanpa database.
Jalankan dari akar repositori:  pytest -q   (atau: docker compose run --rm etl pytest -q /app/tests)
"""
import os
import sys

import pandas as pd

AKAR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(AKAR, 'etl'))
sys.path.insert(0, AKAR)  # di dalam kontainer kode ETL berada langsung di /app
os.environ.setdefault('DATA_DIR', os.path.join(AKAR, 'data', 'raw'))

import main as pipeline  # noqa: E402
import quality as q  # noqa: E402
import text as tx  # noqa: E402

PULAU = {'Jawa Tengah': 'Jawa', 'Jawa Barat': 'Jawa', 'Bali': 'Bali-Nusa Tenggara', 'Papua': 'Papua'}


def _s1(**ubah):
    baris = {'transaksi_id': 'TRX_UMKM_2026_00001', 'kategori_produk': 'Kuliner', 'platform_ecommerce': 'Shopee',
             'provinsi_penjual': 'Jawa Tengah', 'provinsi_pembeli': 'Jawa Tengah',
             'wilayah_pengiriman': 'Intra-Kota', 'nilai_transaksi_bruto_idr': '100000',
             'diskon_voucher_platform_idr': '5000', 'ongkos_kirim_riil_idr': '10000',
             'subsidi_gratis_ongkir_idr': '8000'}
    baris.update(ubah)
    return baris


# ---------------- teks
def test_masking_telepon_dan_email():
    t = tx.mask_pii('Hubungi 081234567890, +62 812-3456-7890 atau a.b@x.co.id')
    assert '[TELEPON]' in t and '[EMAIL]' in t and '0812' not in t and '@' not in t


def test_sentimen_dan_topik():
    assert tx.sentimen('Ongkirnya mahal sekali, kecewa') == 'negatif'
    assert tx.sentimen('Barangnya bagus, puas') == 'positif'
    assert tx.topik('Ongkirnya mahal sekali') == 'ongkir'
    assert tx.topik('Packing rapi dan aman') == 'kemasan'


# ---------------- aturan kualitas S1
def test_baris_valid_lolos_dan_metrik_konsisten():
    bersih, reject, _ = q.proses_transaksi(pd.DataFrame([_s1()]), PULAU)
    assert len(bersih) == 1 and len(reject) == 0
    assert bool(bersih.iloc[0]['flag_konsisten_wilayah']) is True


def test_aturan_penolakan():
    raw = pd.DataFrame([
        _s1(transaksi_id='TRX_UMKM_2026_00002', platform_ecommerce=''),            # COMP-01
        _s1(transaksi_id='SALAH'),                                                  # VAL-01
        _s1(transaksi_id='TRX_UMKM_2026_00004', diskon_voucher_platform_idr='999999'),   # ACC-01
        _s1(transaksi_id='TRX_UMKM_2026_00005'),
        _s1(transaksi_id='TRX_UMKM_2026_00005'),                                    # UNIQ-01
    ])
    bersih, reject, _ = q.proses_transaksi(raw, PULAU)
    assert len(bersih) == 1
    assert sorted(reject['kode_aturan']) == ['ACC-01', 'COMP-01', 'UNIQ-01', 'VAL-01']


def test_konsistensi_label_wilayah():
    raw = pd.DataFrame([
        _s1(transaksi_id='TRX_UMKM_2026_00006', wilayah_pengiriman='Antar-Pulau Jawa-Luar Jawa',
            provinsi_pembeli='Jawa Barat'),                                         # satu pulau -> tidak konsisten
        _s1(transaksi_id='TRX_UMKM_2026_00007', wilayah_pengiriman='Antar-Pulau Jawa-Luar Jawa',
            provinsi_pembeli='Papua'),                                              # konsisten
    ])
    bersih, _, logs = q.proses_transaksi(raw, PULAU)
    assert bersih['flag_konsisten_wilayah'].tolist() == [False, True]
    cons3 = [x for x in logs if x['kode_aturan'] == 'CONS-03'][0]
    assert (cons3['baris_diuji'], cons3['baris_lolos']) == (2, 1)


def test_skema_salah_menggagalkan_eksekusi():
    try:
        q.proses_transaksi(pd.DataFrame([{'a': 1}]), PULAU)
    except ValueError as e:
        assert 'ERR-02' in str(e)
    else:
        raise AssertionError('seharusnya gagal')


# ---------------- uji penerimaan pada data sebenarnya (nilai kontrol Dokumen Desain Subbab 11.2)
def test_nilai_kontrol_data_sebenarnya():
    d = pipeline.baca_berkas()
    h = pipeline.olah(d, '2026-12-01')
    k = pipeline.nilai_kontrol(h)
    assert k['jumlah_transaksi'] == 10000
    assert k['total_nilai_bruto'] == 3196933000
    assert k['total_diskon'] == 167644000
    assert k['total_ongkir'] == 391123000
    assert k['total_subsidi'] == 159402000
    assert k['ulasan_bersih'] == 1844
    assert k['transaksi_antar_pulau_tidak_konsisten'] == 215
    assert len(h['s1_reject']) == 0 and len(h['s3_reject']) == 196


def test_skor_kualitas_data_sebenarnya():
    h = pipeline.olah(pipeline.baca_berkas(), '2026-12-01')
    skor = {(x['kode_aturan'], x['sumber']): q.skor(x)[0] for x in h['logs']}
    assert skor[('CONS-03', 'S1')] == 95.55
    assert skor[('COMP-01', 'S1')] == skor[('UNIQ-01', 'S1')] == skor[('VAL-01', 'S1')] == 100.0
    assert skor[('VAL-02', 'S3')] == 95.98
