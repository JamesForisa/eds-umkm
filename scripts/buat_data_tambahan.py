"""Membangun 2 sumber data tambahan untuk proyek EDS (seed tetap -> hasil selalu sama).

S2: referensi_wilayah.json  (semi-terstruktur, hasil kompilasi mahasiswa)
S3: ulasan_pelanggan.jsonl  (tidak terstruktur: teks ulasan; DATA SINTETIS untuk simulasi)

Jalankan dari akar repositori: python scripts/buat_data_tambahan.py [csv] [folder_keluaran]
"""
import json, random, sys, re
from collections import Counter, defaultdict
import pandas as pd

CSV = sys.argv[1] if len(sys.argv) > 1 else "data/raw/transaksi.csv"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/raw"
random.seed(42)

# ---------- S2: referensi wilayah (JSON bersarang) ----------
PULAU = {
 "Sumatera": ["Aceh","Sumatera Utara","Sumatera Barat","Riau","Jambi","Sumatera Selatan","Bengkulu","Lampung","Kep. Bangka Belitung","Kepulauan Riau"],
 "Jawa": ["DKI Jakarta","Jawa Barat","Jawa Tengah","DI Yogyakarta","Jawa Timur","Banten"],
 "Bali-Nusa Tenggara": ["Bali","Nusa Tenggara Barat","Nusa Tenggara Timur"],
 "Kalimantan": ["Kalimantan Barat","Kalimantan Tengah","Kalimantan Selatan","Kalimantan Timur","Kalimantan Utara"],
 "Sulawesi": ["Sulawesi Utara","Sulawesi Tengah","Sulawesi Selatan","Sulawesi Tenggara","Gorontalo","Sulawesi Barat"],
 "Maluku": ["Maluku","Maluku Utara"],
 "Papua": ["Papua","Papua Barat","Papua Barat Daya","Papua Selatan","Papua Tengah","Papua Pegunungan"],
}
ref = {"versi": "1.0", "sumber": "kompilasi mahasiswa (verifikasi ke BPS/Kemendagri)",
       "provinsi": [{"nama": p, "pulau": pl, "kelompok": "Jawa" if pl == "Jawa" else "Luar Jawa"}
                    for pl, ps in PULAU.items() for p in ps],
       "aturan_klasifikasi": {
           "Intra-Kota": "provinsi penjual = provinsi pembeli",
           "Antar-Kota Satu Pulau": "pulau penjual = pulau pembeli, provinsi berbeda",
           "Antar-Pulau Jawa-Luar Jawa": "pulau penjual <> pulau pembeli",
           "Wilayah Tertinggal / 3T": "tujuan wilayah 3T (level kabupaten, tidak dapat diverifikasi di level provinsi)"}}
json.dump(ref, open(f"{OUT}/referensi_wilayah.json", "w", encoding="utf-8"), ensure_ascii=False, indent=2)
pulau_of = {p["nama"]: p["pulau"] for p in ref["provinsi"]}

# ---------- S3: ulasan sintetis ----------
df = pd.read_csv(CSV)
df["rasio"] = df.ongkos_kirim_riil_idr / df.nilai_transaksi_bruto_idr
POS = {"kualitas": ["Barangnya bagus banget, sesuai deskripsi", "Kualitas mantap, puas belanja di sini"],
       "harga": ["Harganya murah untuk kualitas segini", "Harga terjangkau, recommended"],
       "pengiriman": ["Pengiriman cepat, barang sampai aman", "Paket cepat sampai, penjual ramah"],
       "kemasan": ["Packing rapi dan aman", "Kemasan rapi, produk utuh"]}
NEG = {"ongkir": ["Ongkirnya mahal sekali, hampir sama dengan harga barang", "Kecewa, ongkos kirim terlalu mahal"],
       "pengiriman": ["Pengiriman lama banget, telat berhari-hari", "Paket lambat sampai, kecewa"],
       "kualitas": ["Barang tidak sesuai foto, kualitas buruk", "Produk rusak waktu sampai, mengecewakan"],
       "kemasan": ["Kemasan penyok dan tidak rapi, buruk", "Packing asal-asalan, kecewa"]}
rows = []
for i, r in enumerate(df.sample(2000, random_state=42).itertuples(), 1):
    p_neg = 0.15 + (0.25 if r.rasio >= 0.3 else 0) + (0.15 if "3T" in r.wilayah_pengiriman else 0)
    neg = random.random() < p_neg
    if neg:
        w = [0.55 if r.rasio >= 0.3 else 0.15, 0.30 if r.wilayah_pengiriman != "Intra-Kota" else 0.05, 0.2, 0.1]
        topik = random.choices(list(NEG), w)[0]; teks = random.choice(NEG[topik]); rating = random.choice([1, 2])
    else:
        topik = random.choice(list(POS)); teks = random.choice(POS[topik]); rating = random.choice([4, 5, 5])
    tgl = pd.Timestamp("2026-01-01") + pd.Timedelta(days=random.randint(0, 300))
    rows.append({"ulasan_id": f"REV_{i:05d}", "transaksi_id": r.transaksi_id, "rating": rating,
                 "tanggal_ulasan": str(tgl.date()), "teks": teks})
# derau terkontrol agar kualitas data tak terstruktur dapat diukur
for x in random.sample(rows, 60): x["teks"] = ""                         # 3% kosong
for x in random.sample(rows, 80): x["teks"] = x["teks"][:6]              # 4% terlalu pendek
for x in random.sample(rows, 20): x["tanggal_ulasan"] = "2027-03-01"     # 1% tanggal masa depan
rows += [dict(x, ulasan_id=f"REV_D{j:03d}") for j, x in enumerate(random.sample(rows, 40))]  # ~2% duplikat
with open(f"{OUT}/ulasan_pelanggan.jsonl", "w", encoding="utf-8") as f:
    for x in rows: f.write(json.dumps(x, ensure_ascii=False) + "\n")

# ---------- Pengukuran DQ + sentimen berbasis leksikon ----------
u = pd.DataFrame(rows)
n0 = len(u)
kosong = (u.teks.str.strip() == "").sum(); pendek = ((u.teks.str.len() < 10) & (u.teks.str.strip() != "")).sum()
dup = u.duplicated(["transaksi_id", "teks", "rating"]).sum(); masa_depan = (pd.to_datetime(u.tanggal_ulasan) > "2026-11-23").sum()
print(f"RAW={n0} kosong={kosong} pendek={pendek} duplikat={dup} tgl_masa_depan={masa_depan}")
c = u[(u.teks.str.len() >= 10)].drop_duplicates(["transaksi_id", "teks", "rating"])
c = c[pd.to_datetime(c.tanggal_ulasan) <= "2026-11-23"].copy()
print("CLEAN =", len(c), f"({len(c)/n0:.1%} dari raw)")
LP = ["bagus","mantap","puas","murah","terjangkau","recommended","cepat","rapi","ramah","aman","sesuai deskripsi","utuh"]
LN = ["mahal","lama","lambat","telat","rusak","kecewa","buruk","penyok","tidak sesuai","tidak rapi","asal-asalan"]
def sent(t):
    t = t.lower(); p = sum(k in t for k in LP); n = sum(k in t for k in LN)
    return "negatif" if n > p else "positif" if p > n else "netral"
def topik(t):
    t = t.lower()
    if re.search(r"ongkir|ongkos|harga|mahal", t) and "ongkir" in t or "ongkos" in t: return "ongkir"
    if re.search(r"kirim|paket|lama|lambat|telat|cepat", t): return "pengiriman"
    if re.search(r"packing|kemasan", t): return "kemasan"
    return "kualitas/harga"
c["sentimen"] = c.teks.map(sent); c["topik"] = c.teks.map(topik)
print(c.sentimen.value_counts(normalize=True).round(3).to_dict())
m = c.merge(df[["transaksi_id", "wilayah_pengiriman", "rasio"]], on="transaksi_id")
print((m.groupby("wilayah_pengiriman").sentimen.apply(lambda s: (s == "negatif").mean())).round(3).to_dict())
print("neg by rasio>=0.3:", round((m[m.rasio >= .3].sentimen == "negatif").mean(), 3), " <0.3:", round((m[m.rasio < .3].sentimen == "negatif").mean(), 3))
print("topik negatif:", m[m.sentimen == "negatif"].topik.value_counts(normalize=True).round(3).to_dict())
print("rating rata2 per sentimen:", m.groupby("sentimen").rating.mean().round(2).to_dict())
print("konflik rating>=4 & negatif:", int(((m.rating >= 4) & (m.sentimen == "negatif")).sum()), " rating<=2 & positif:", int(((m.rating <= 2) & (m.sentimen == "positif")).sum()))
print("n per wilayah:", m.wilayah_pengiriman.value_counts().to_dict())
