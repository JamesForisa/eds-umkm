"""Transformasi dan pengayaan: referensi wilayah (S2), konsistensi label wilayah, pencilan."""
import json
import numpy as np
import pandas as pd


def muat_referensi(path):
    """Baca S2 (JSON bersarang). Mengembalikan df provinsi, df aturan, dict provinsi->pulau."""
    with open(path, encoding='utf-8') as f:
        ref = json.load(f)
    prov = pd.DataFrame(ref['provinsi'])[['nama', 'pulau', 'kelompok']]
    aturan = pd.DataFrame(list(ref['aturan_klasifikasi'].items()), columns=['kelas', 'definisi'])
    return prov, aturan, dict(zip(prov['nama'], prov['pulau']))


def tambah_pulau(df, pulau):
    df = df.copy()
    df['pulau_penjual'] = df['provinsi_penjual'].map(pulau)
    df['pulau_pembeli'] = df['provinsi_pembeli'].map(pulau)
    return df


def uji_konsistensi(df):
    """Tambah kolom boolean per aturan konsistensi (BR-05 sampai BR-07).

    Kelas 3T tidak dapat diverifikasi di level provinsi, sehingga dianggap konsisten.
    """
    df = df.copy()
    sama_prov = df['provinsi_penjual'] == df['provinsi_pembeli']
    sama_pulau = (df['pulau_penjual'] == df['pulau_pembeli']) & df['pulau_penjual'].notna()
    w = df['wilayah']
    df['ok_intra'] = sama_prov
    df['ok_satu_pulau'] = sama_pulau & ~sama_prov
    df['ok_antar_pulau'] = ~sama_pulau
    df['flag_konsisten_wilayah'] = np.select(
        [w == 'Intra-Kota', w == 'Antar-Kota Satu Pulau', w == 'Antar-Pulau Jawa-Luar Jawa'],
        [df['ok_intra'], df['ok_satu_pulau'], df['ok_antar_pulau']], default=True).astype(bool)
    return df


def tandai_pencilan(df):
    """Pencilan statistik: nilai bruto di atas Q3 + 1,5 x IQR (ditandai, tidak dibuang)."""
    df = df.copy()
    q1, q3 = df['nilai_bruto'].quantile(0.25), df['nilai_bruto'].quantile(0.75)
    df['flag_pencilan'] = df['nilai_bruto'] > q3 + 1.5 * (q3 - q1)
    return df
