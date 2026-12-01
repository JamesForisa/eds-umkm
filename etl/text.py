"""Pemrosesan teks ulasan: masking data pribadi, sentimen leksikon, topik (BR-08, BR-09)."""
import re

TELEPON = re.compile(r'(?<!\d)(?:\+62|62|0)[\s-]?8\d{1,2}[\s-]?\d{3,4}[\s-]?\d{3,5}(?!\d)')
EMAIL = re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+')

LEKSIKON_POSITIF = ['bagus', 'mantap', 'puas', 'murah', 'terjangkau', 'recommended', 'cepat',
                    'rapi', 'ramah', 'aman', 'sesuai deskripsi', 'utuh']
LEKSIKON_NEGATIF = ['mahal', 'lama', 'lambat', 'telat', 'rusak', 'kecewa', 'buruk', 'penyok',
                    'tidak sesuai', 'tidak rapi', 'asal-asalan']


def mask_pii(teks: str) -> str:
    """Ganti nomor telepon dan email dengan penanda."""
    teks = EMAIL.sub('[EMAIL]', teks)
    return TELEPON.sub('[TELEPON]', teks)


def sentimen(teks: str) -> str:
    """negatif bila kata negatif lebih banyak daripada kata positif, dan sebaliknya."""
    t = teks.lower()
    pos = sum(k in t for k in LEKSIKON_POSITIF)
    neg = sum(k in t for k in LEKSIKON_NEGATIF)
    return 'negatif' if neg > pos else 'positif' if pos > neg else 'netral'


def topik(teks: str) -> str:
    t = teks.lower()
    if 'ongkir' in t or 'ongkos' in t:
        return 'ongkir'
    if re.search(r'kirim|paket|lama|lambat|telat|cepat', t):
        return 'pengiriman'
    if re.search(r'packing|kemasan', t):
        return 'kemasan'
    return 'kualitas/harga'
