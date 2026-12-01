"""Pipeline ETL EDS UMKM (Dokumen Desain Bab 6).

Pemakaian:
    python main.py              # jalankan penuh ke PostgreSQL
    python main.py --dry-run    # jalankan seluruh logika tanpa database, cetak nilai kontrol
"""
import argparse
import hashlib
import json
import os
import sys
import time
from datetime import datetime, date

import pandas as pd

import kamus
import quality as q
import transform as tf

DATA_DIR = os.environ.get('DATA_DIR', 'data/raw')
BERKAS = {'S1': 'transaksi.csv', 'S2': 'referensi_wilayah.json', 'S3': 'ulasan_pelanggan.jsonl'}
SLA_JAM = float(os.environ.get('SLA_JAM', '24'))


# ---------------------------------------------------------------- Extract (E1, E2)
def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for blok in iter(lambda: f.read(1 << 20), b''):
            h.update(blok)
    return h.hexdigest()


def baca_berkas():
    path = {k: os.path.join(DATA_DIR, v) for k, v in BERKAS.items()}
    for k, p in path.items():
        if not os.path.exists(p):
            raise FileNotFoundError(f'ERR-01: berkas {k} tidak ditemukan: {p}')
    s1 = pd.read_csv(path['S1'], dtype=str, keep_default_na=False)
    with open(path['S3'], encoding='utf-8') as f:
        s3 = pd.DataFrame([json.loads(b) for b in f if b.strip()]).astype(str)
    prov, aturan, pulau = tf.muat_referensi(path['S2'])
    info = []
    for k, p in path.items():
        n = {'S1': len(s1), 'S2': len(prov), 'S3': len(s3)}[k]
        jam = (time.time() - os.path.getmtime(p)) / 3600
        info.append({'kode': k, 'nama_berkas': os.path.basename(p), 'ukuran_byte': os.path.getsize(p),
                     'jumlah_baris': n, 'checksum_sha256': sha256(p), 'umur_jam': jam})
    return {'s1': s1, 's3': s3, 'prov': prov, 'aturan': aturan, 'pulau': pulau, 'info': info}


# ---------------------------------------------------------------- Validate + Transform (V, T)
def olah(d, tanggal_muat):
    s1_bersih, s1_reject, logs = q.proses_transaksi(d['s1'], d['pulau'])
    s3_bersih, s3_reject, logs3 = q.proses_ulasan(d['s3'], set(s1_bersih['transaksi_id']), tanggal_muat)
    logs += logs3
    for i in d['info']:
        logs.append({'kode_aturan': 'TIME-02', 'sumber': i['kode'], 'baris_diuji': 1,
                     'baris_lolos': int(i['umur_jam'] <= SLA_JAM)})
    return {'s1_bersih': s1_bersih, 's1_reject': s1_reject, 's3_bersih': s3_bersih,
            's3_reject': s3_reject, 'logs': logs}


def nilai_kontrol(h):
    b = h['s1_bersih']
    antar = b[b['wilayah'] == 'Antar-Pulau Jawa-Luar Jawa']
    return {'jumlah_transaksi': len(b), 'total_nilai_bruto': int(b['nilai_bruto'].sum()),
            'total_diskon': int(b['diskon'].sum()), 'total_ongkir': int(b['ongkir'].sum()),
            'total_subsidi': int(b['subsidi'].sum()), 'ulasan_bersih': len(h['s3_bersih']),
            'transaksi_antar_pulau_tidak_konsisten': int((~antar['flag_konsisten_wilayah']).sum())}


# ---------------------------------------------------------------- Load (L1-L3)
def _py(v):
    """Ubah skalar numpy/pandas menjadi tipe Python murni agar dapat diadaptasi psycopg2."""
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    return v.item() if hasattr(v, 'item') else v


def _baris(df, kolom):
    return [tuple(_py(v) for v in r) for r in df[kolom].itertuples(index=False, name=None)]


def _masuk(cur, tabel, kolom, df, extra):
    from psycopg2.extras import execute_values
    if len(df) == 0:
        return
    df = df.copy()
    for k, v in extra.items():
        df[k] = v
    kol = list(kolom) + list(extra)
    execute_values(cur, f'INSERT INTO {tabel} ({", ".join(kol)}) VALUES %s', _baris(df, kol), page_size=2000)


SQL_DIM = [
    """INSERT INTO dwh.dim_provinsi (nama, pulau, kelompok)
       SELECT nama, pulau, kelompok FROM raw.referensi_provinsi
       ON CONFLICT (nama) DO UPDATE SET pulau = EXCLUDED.pulau, kelompok = EXCLUDED.kelompok""",
    """INSERT INTO dwh.dim_platform (nama_platform)
       SELECT DISTINCT platform FROM stg.transaksi ON CONFLICT (nama_platform) DO NOTHING""",
    """INSERT INTO dwh.dim_kategori (nama_kategori)
       SELECT DISTINCT kategori FROM stg.transaksi ON CONFLICT (nama_kategori) DO NOTHING""",
    """INSERT INTO dwh.dim_wilayah_kirim (kelas_pengiriman, definisi)
       SELECT DISTINCT s.wilayah, a.definisi FROM stg.transaksi s
       LEFT JOIN raw.aturan_klasifikasi a ON a.kelas = s.wilayah
       ON CONFLICT (kelas_pengiriman) DO UPDATE SET definisi = EXCLUDED.definisi""",
]
SQL_FAKTA_TRANSAKSI = """
INSERT INTO dwh.fact_transaksi
  (transaksi_id, platform_key, kategori_key, wilayah_kirim_key, provinsi_penjual_key,
   provinsi_pembeli_key, nilai_bruto, diskon, ongkir, subsidi, flag_konsisten_wilayah,
   flag_pencilan, run_id, sumber_berkas)
SELECT s.transaksi_id, p.platform_key, k.kategori_key, w.wilayah_kirim_key, ps.provinsi_key,
       pb.provinsi_key, s.nilai_bruto, s.diskon, s.ongkir, s.subsidi, s.flag_konsisten_wilayah,
       s.flag_pencilan, s.run_id, s.sumber_berkas
FROM stg.transaksi s
JOIN dwh.dim_platform p ON p.nama_platform = s.platform
JOIN dwh.dim_kategori k ON k.nama_kategori = s.kategori
JOIN dwh.dim_wilayah_kirim w ON w.kelas_pengiriman = s.wilayah
JOIN dwh.dim_provinsi ps ON ps.nama = s.provinsi_penjual
JOIN dwh.dim_provinsi pb ON pb.nama = s.provinsi_pembeli
ON CONFLICT (transaksi_id) DO UPDATE SET
  platform_key = EXCLUDED.platform_key, kategori_key = EXCLUDED.kategori_key,
  wilayah_kirim_key = EXCLUDED.wilayah_kirim_key,
  provinsi_penjual_key = EXCLUDED.provinsi_penjual_key,
  provinsi_pembeli_key = EXCLUDED.provinsi_pembeli_key,
  nilai_bruto = EXCLUDED.nilai_bruto, diskon = EXCLUDED.diskon, ongkir = EXCLUDED.ongkir,
  subsidi = EXCLUDED.subsidi, flag_konsisten_wilayah = EXCLUDED.flag_konsisten_wilayah,
  flag_pencilan = EXCLUDED.flag_pencilan, run_id = EXCLUDED.run_id,
  sumber_berkas = EXCLUDED.sumber_berkas"""
SQL_FAKTA_ULASAN = """
INSERT INTO dwh.fact_ulasan
  (ulasan_id, transaksi_key, rating, tanggal_ulasan, teks_masking, sentimen, topik,
   panjang_teks, run_id, sumber_berkas)
SELECT u.ulasan_id, f.transaksi_key, u.rating, u.tanggal_ulasan, u.teks_masking, u.sentimen,
       u.topik, u.panjang_teks, u.run_id, u.sumber_berkas
FROM stg.ulasan u JOIN dwh.fact_transaksi f ON f.transaksi_id = u.transaksi_id
ON CONFLICT (ulasan_id) DO UPDATE SET
  transaksi_key = EXCLUDED.transaksi_key, rating = EXCLUDED.rating,
  tanggal_ulasan = EXCLUDED.tanggal_ulasan, teks_masking = EXCLUDED.teks_masking,
  sentimen = EXCLUDED.sentimen, topik = EXCLUDED.topik, panjang_teks = EXCLUDED.panjang_teks,
  run_id = EXCLUDED.run_id, sumber_berkas = EXCLUDED.sumber_berkas"""
SQL_KAMUS = """
INSERT INTO meta.data_dictionary (skema, tabel, kolom, tipe, deskripsi, klasifikasi, pemilik)
SELECT c.table_schema, c.table_name, c.column_name, c.data_type, '-', 'Internal', 'Direktur Program KPUD'
FROM information_schema.columns c
JOIN information_schema.tables t ON t.table_schema = c.table_schema AND t.table_name = c.table_name
WHERE t.table_type = 'BASE TABLE' AND c.table_schema IN ('raw', 'stg', 'dwh', 'meta')
ON CONFLICT (skema, tabel, kolom) DO UPDATE SET tipe = EXCLUDED.tipe"""


def koneksi():
    import psycopg2
    param = dict(host=os.environ.get('DB_HOST', 'db'), port=os.environ.get('DB_PORT', '5432'),
                 dbname=os.environ.get('DB_NAME', 'eds'), user=os.environ.get('DB_USER', 'etl_user'),
                 password=os.environ.get('DB_PASSWORD', ''))
    for percobaan in range(1, 4):
        try:
            return psycopg2.connect(**param)
        except psycopg2.OperationalError as e:
            print(f'ERR-06: koneksi gagal (percobaan {percobaan}/3): {e}'.strip())
            if percobaan == 3:
                raise
            time.sleep(5)


def muat_ke_db(conn, run_id, d, h, mulai):
    sumber = {'S1': BERKAS['S1'], 'S2': BERKAS['S2'], 'S3': BERKAS['S3']}
    ex = lambda k: {'sumber_berkas': sumber[k], 'run_id': run_id}
    cur = conn.cursor()
    cur.execute('TRUNCATE raw.transaksi, raw.referensi_provinsi, raw.aturan_klasifikasi, raw.ulasan, '
                'stg.transaksi, stg.ulasan, stg.reject_transaksi, stg.reject_ulasan')
    # E2: raw apa adanya
    _masuk(cur, 'raw.transaksi', q.KOLOM_S1, d['s1'][q.KOLOM_S1], ex('S1'))
    _masuk(cur, 'raw.referensi_provinsi', ['nama', 'pulau', 'kelompok'], d['prov'], ex('S2'))
    _masuk(cur, 'raw.aturan_klasifikasi', ['kelas', 'definisi'], d['aturan'], ex('S2'))
    _masuk(cur, 'raw.ulasan', q.KOLOM_S3, d['s3'][q.KOLOM_S3], ex('S3'))
    # staging
    kol_t = ['transaksi_id', 'kategori', 'platform', 'provinsi_penjual', 'provinsi_pembeli', 'wilayah',
             'nilai_bruto', 'diskon', 'ongkir', 'subsidi', 'pulau_penjual', 'pulau_pembeli',
             'flag_konsisten_wilayah', 'flag_pencilan']
    _masuk(cur, 'stg.transaksi', kol_t, h['s1_bersih'], ex('S1'))
    kol_u = ['ulasan_id', 'transaksi_id', 'rating', 'tanggal_ulasan', 'teks_masking', 'sentimen',
             'topik', 'panjang_teks']
    _masuk(cur, 'stg.ulasan', kol_u, h['s3_bersih'], ex('S3'))
    from psycopg2.extras import Json
    for tabel, rj in [('stg.reject_transaksi', h['s1_reject']), ('stg.reject_ulasan', h['s3_reject'])]:
        for _, r in rj.iterrows():
            cur.execute(f'INSERT INTO {tabel} (run_id, kode_aturan, isi_baris) VALUES (%s, %s, %s)',
                        (run_id, r['kode_aturan'], Json({k: str(v) for k, v in r.drop('kode_aturan').items()})))
    # katalog aturan + log kualitas
    for kode, (dim, desk, ambang, jenis) in q.ATURAN.items():
        cur.execute("""INSERT INTO meta.dq_rule (kode, dimensi, deskripsi, ambang, jenis) VALUES (%s,%s,%s,%s,%s)
                       ON CONFLICT (kode) DO UPDATE SET dimensi=EXCLUDED.dimensi, deskripsi=EXCLUDED.deskripsi,
                       ambang=EXCLUDED.ambang, jenis=EXCLUDED.jenis""", (kode, dim, desk, ambang, jenis))
    # L1, L2
    for sql in SQL_DIM:
        cur.execute(sql)
    cur.execute(SQL_FAKTA_TRANSAKSI)
    cur.execute(SQL_FAKTA_ULASAN)
    # L3: rekonsiliasi REC-01 (stg vs dwh pada run ini; raw = stg + reject)
    cur.execute('SELECT COUNT(*), COALESCE(SUM(nilai_bruto),0), COALESCE(SUM(diskon),0), '
                'COALESCE(SUM(ongkir),0), COALESCE(SUM(subsidi),0) FROM stg.transaksi')
    a = cur.fetchone()
    cur.execute('SELECT COUNT(*), COALESCE(SUM(nilai_bruto),0), COALESCE(SUM(diskon),0), '
                'COALESCE(SUM(ongkir),0), COALESCE(SUM(subsidi),0) FROM dwh.fact_transaksi WHERE run_id = %s', (run_id,))
    b = cur.fetchone()
    cur.execute('SELECT COUNT(*) FROM stg.ulasan'); ua = cur.fetchone()[0]
    cur.execute('SELECT COUNT(*) FROM dwh.fact_ulasan WHERE run_id = %s', (run_id,)); ub = cur.fetchone()[0]
    cur.execute('SELECT COUNT(*) FROM raw.transaksi'); r_raw = cur.fetchone()[0]
    cek = [x == y for x, y in zip(a, b)] + [ua == ub, r_raw == a[0] + len(h['s1_reject'])]
    h['logs'].append({'kode_aturan': 'REC-01', 'sumber': 'S1+S3', 'baris_diuji': len(cek), 'baris_lolos': sum(cek)})
    for lg in h['logs']:
        s, ok = q.skor(lg)
        cur.execute("""INSERT INTO meta.dq_log (run_id, kode_aturan, sumber, baris_diuji, baris_lolos, skor, lolos_ambang)
                       VALUES (%s,%s,%s,%s,%s,%s,%s)""",
                    (run_id, lg['kode_aturan'], lg['sumber'], lg['baris_diuji'], lg['baris_lolos'], s, ok))
    if not all(cek):
        raise RuntimeError(f'ERR-05: rekonsiliasi gagal {cek}')
    # metadata
    for i in d['info']:
        cur.execute("""INSERT INTO meta.load_log (run_id, nama_berkas, ukuran_byte, jumlah_baris, checksum_sha256,
                       status, mulai, selesai) VALUES (%s,%s,%s,%s,%s,'SELESAI',%s, now())""",
                    (run_id, i['nama_berkas'], i['ukuran_byte'], i['jumlah_baris'], i['checksum_sha256'], mulai))
    cur.execute(SQL_KAMUS)
    for (sk, tb, kl), (desk, klas, pem) in kamus.DESKRIPSI.items():
        cur.execute('UPDATE meta.data_dictionary SET deskripsi=%s, klasifikasi=%s, pemilik=%s '
                    'WHERE skema=%s AND tabel=%s AND kolom=%s', (desk, klas, pem, sk, tb, kl))


def catat_gagal(run_id, d, mulai, pesan):
    """Catat kegagalan pada transaksi terpisah (transaksi utama sudah di-rollback)."""
    try:
        conn = koneksi()
        with conn, conn.cursor() as cur:
            for i in (d['info'] if d else [{'nama_berkas': '-', 'ukuran_byte': 0, 'jumlah_baris': 0, 'checksum_sha256': ''}]):
                cur.execute("""INSERT INTO meta.load_log (run_id, nama_berkas, ukuran_byte, jumlah_baris,
                               checksum_sha256, status, mulai, selesai, catatan)
                               VALUES (%s,%s,%s,%s,%s,'GAGAL',%s, now(), %s)""",
                            (run_id, i['nama_berkas'], i['ukuran_byte'], i['jumlah_baris'], i['checksum_sha256'], mulai, pesan[:500]))
        conn.close()
    except Exception as e:  # pencatatan kegagalan bersifat best-effort
        print('Gagal mencatat kegagalan ke load_log:', e)


def ringkas(h, kontrol):
    print('\n=== SKOR KUALITAS DATA ===')
    for lg in h['logs']:
        s, ok = q.skor(lg)
        print(f"{lg['kode_aturan']:8s} {lg['sumber']:6s} diuji={lg['baris_diuji']:6d} lolos={lg['baris_lolos']:6d} skor={s:7.2f}% {'OK' if ok else 'DI BAWAH AMBANG'}")
    print('\n=== NILAI KONTROL ===')
    for k, v in kontrol.items():
        print(f'{k:42s} {v:>15,}'.replace(',', '.'))
    print(f"reject transaksi={len(h['s1_reject'])} reject ulasan={len(h['s3_reject'])}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dry-run', action='store_true', help='tanpa database')
    args = ap.parse_args()
    run_id = datetime.now().strftime('%Y%m%dT%H%M%S')
    mulai = datetime.now()
    tanggal_muat = os.environ.get('TANGGAL_MUAT') or date.today().isoformat()
    print(f'run_id={run_id} tanggal_muat={tanggal_muat} dry_run={args.dry_run}')
    d = None
    try:
        d = baca_berkas()
        h = olah(d, tanggal_muat)
        if args.dry_run:
            ringkas(h, nilai_kontrol(h))
            return 0
        conn = koneksi()
        try:
            muat_ke_db(conn, run_id, d, h, mulai)
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()
        ringkas(h, nilai_kontrol(h))
        print(f'\nSELESAI. run_id={run_id}')
        return 0
    except Exception as e:
        print(f'GAGAL: {e}', file=sys.stderr)
        if not args.dry_run:
            catat_gagal(run_id, d, mulai, str(e))
        return 1


if __name__ == '__main__':
    sys.exit(main())
