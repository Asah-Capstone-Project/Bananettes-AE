"""Kalender event harian untuk fitur `is_event` (libur nasional + hari raya/rerainan Bali).

Model memprediksi untuk tanggal yang belum terjadi, jadi tanda event harus berasal dari kalender,
bukan dari data penjualan. Dua sumber:

1. `data/event_ds.csv`: tanda event dari tim Data Science (data feature-engineered DS, Juni–Oktober
   2026, hanya kolom tanggal dan event; tanpa angka penjualan). Untuk tanggal yang ada di file ini,
   nilainya dipakai apa adanya, sehingga fitur saat pelatihan sama persis dengan data DS.
2. Aturan siklus untuk tanggal lain (termasuk semua tanggal ke depan). Polanya diambil dari data DS:
   - Pawukon 210 hari dengan acuan Galungan 17 Juni 2026 (Buda Kliwon wuku Dungulan):
     Kajeng Kliwon (15 hari), Anggara Kasih, Buda Wage, Buda Keliwon, Tumpek, Hari Bhatara Sri
     (35 hari), Galungan, Kuningan, Saraswati, Pagerwesi, dan rerainan tetap lain (210 hari).
   - Purnama/Tilem dengan pengalantaka sederhana: setengah bulan 15 hari, atau 14 hari bila ada
     hari ngunaratri (tiap 63 hari). Acuan Tilem 14 Juli 2026 dan ngunaratri 6 Agustus 2026
     dipilih agar cocok dengan semua Purnama/Tilem di data DS (model/buat_kalender_event_bali.py).
   - Libur nasional dari library `holidays` (sama dengan fitur `libur_nasional`).
   Dicek terhadap 130 hari buka di data DS: `is_event` cocok 126/130; 4 sisanya adalah rerainan
   yang tidak ditandai DS (Juni dan 15 September), bukan salah hitung.
"""
from __future__ import annotations

import csv
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

import holidays

FILE_DS = Path(__file__).resolve().parent / "data" / "event_ds.csv"

WUKU = ["Sinta", "Landep", "Ukir", "Kulantir", "Tolu", "Gumbreg", "Wariga", "Warigadean", "Julungwangi",
        "Sungsang", "Dungulan", "Kuningan", "Langkir", "Medangsia", "Pujut", "Pahang", "Krulut", "Merakih",
        "Tambir", "Medangkungan", "Matal", "Uye", "Menail", "Prangbakat", "Bala", "Ugu", "Wayang", "Kulawu",
        "Dukut", "Watugunung"]
PANCAWARA = ["Umanis", "Paing", "Pon", "Wage", "Kliwon"]
TRIWARA = ["Pasah", "Beteng", "Kajeng"]

GALUNGAN = date(2026, 6, 17)                   # Buda Kliwon Dungulan
AWAL_DUNGULAN = GALUNGAN - timedelta(days=3)   # minggu wuku dimulai hari Minggu
KAJENG_KLIWON_ACUAN = date(2026, 7, 12)
TILEM_ACUAN = date(2026, 7, 14)
NGUNARATRI = date(2026, 8, 6)

TUMPEK = {"Landep": "Tumpek Landep", "Wariga": "Tumpek Wariga", "Krulut": "Tumpek Krulut",
          "Uye": "Tumpek Kandang", "Wayang": "Tumpek Wayang"}
BUDA_KLIWON_KHUSUS = {"Pahang": "Buda Keliwon Pegatuwakan"}
# (selisih hari dari Galungan dalam siklus 210 hari, nama)
BESAR = [(-1, "Penampahan Galungan"), (0, "Galungan"), (1, "Umanis Galungan"),
         (9, "Penampahan Kuningan"), (10, "Kuningan"), (136, "Saraswati"), (140, "Pagerwesi")]
RERAINAN_210 = [(62, "Anggara Paing Medangkungan"), (132, "Paid-Paidan"), (134, "Hari Patetegan"),
                (135, "Hari Pangredanaan"), (137, "Banyu Pinaruh"), (138, "Soma Ribek"), (139, "Sabuh Mas")]
KOLOM = ["is_national_holiday", "is_bali_event", "is_event", "is_pre_galungan", "is_pre_kuningan",
         "is_bali_minor_event"]


def pawukon(d: date) -> dict:
    return {"wuku": WUKU[(10 + (d - AWAL_DUNGULAN).days // 7) % 30],
            "pancawara": PANCAWARA[(4 + (d - GALUNGAN).days) % 5],
            "triwara": TRIWARA[(2 + (d - KAJENG_KLIWON_ACUAN).days) % 3],
            "posisi210": (d - GALUNGAN).days % 210}


def _ada_ngunaratri(a: date, b: date, ngunaratri: date) -> bool:
    """Ada hari ngunaratri n dengan a < n <= b."""
    pertama = ngunaratri + timedelta(days=63 * ((a - ngunaratri).days // 63 + 1))
    return pertama <= b


def purnama_tilem(awal: date, akhir: date, ngunaratri: date = NGUNARATRI) -> dict[date, str]:
    """{tanggal: 'Purnama'/'Tilem'} antara awal dan akhir."""
    hasil, t, nama = {}, TILEM_ACUAN, "Tilem"
    while t <= akhir:  # maju
        if t >= awal:
            hasil[t] = nama
        b = t + timedelta(days=15)
        t = b - timedelta(days=1) if _ada_ngunaratri(t, b, ngunaratri) else b
        nama = "Purnama" if nama == "Tilem" else "Tilem"
    t, nama = TILEM_ACUAN, "Tilem"
    while t >= awal:  # mundur
        a = t - timedelta(days=15)
        t = a + timedelta(days=1) if _ada_ngunaratri(a, t, ngunaratri) else a
        nama = "Purnama" if nama == "Tilem" else "Tilem"
        if awal <= t <= akhir:
            hasil[t] = nama
    return hasil


@lru_cache(maxsize=64)
def _fase_tahun(tahun: int) -> dict[date, str]:
    return purnama_tilem(date(tahun - 1, 11, 1), date(tahun, 12, 31))


@lru_cache(maxsize=16)
def _libur(tahun: int):
    return holidays.country_holidays("ID", years=tahun, language="id")


def hitung_event(d: date) -> dict:
    """Tanda event satu tanggal menurut aturan siklus (tanpa data DS)."""
    pw = pawukon(d)
    hari, wuku, panca = d.weekday(), pw["wuku"], pw["pancawara"]
    fase = _fase_tahun(d.year)
    besar = [n for s, n in BESAR if pw["posisi210"] == s % 210]
    kecil = [n for s, n in RERAINAN_210 if pw["posisi210"] == s % 210]
    if pw["triwara"] == "Kajeng" and panca == "Kliwon":
        if wuku == "Watugunung":
            kecil.append("Kajeng Kliwon Pamelastali")
        else:
            sebelum = max((t for t in fase if t < d), default=None)
            kecil.append("Kajeng Kliwon " + ("Enyitan" if sebelum and fase[sebelum] == "Tilem" else "Uwudan"))
    if hari == 1 and panca == "Kliwon":
        kecil.append(f"Anggara Kasih {wuku}")
    if hari == 2 and panca == "Wage":
        kecil.append(f"Buda Wage {wuku}")
    if hari == 2 and panca == "Kliwon" and wuku not in ("Dungulan", "Sinta"):
        kecil.append(BUDA_KLIWON_KHUSUS.get(wuku, f"Buda Keliwon {wuku}"))
    if hari == 4 and panca == "Umanis":
        kecil.append("Hari Bhatara Sri")
    if hari == 5 and panca == "Kliwon" and wuku in TUMPEK:
        kecil.insert(0, TUMPEK[wuku])
    if d in fase:
        kecil.append(fase[d])
    nasional = _libur(d.year).get(d)
    nama = ([nasional] if nasional else []) + besar + kecil
    selisih_g = (GALUNGAN - d).days % 210      # hari menuju Galungan berikutnya (0 = hari ini)
    selisih_k = (GALUNGAN + timedelta(days=10) - d).days % 210
    return {
        "is_national_holiday": int(nasional is not None),
        "is_bali_event": int(bool(besar)),
        "is_event": int(bool(nama)),
        "is_pre_galungan": int(2 <= selisih_g <= 14),
        "is_pre_kuningan": int(2 <= selisih_k <= 7),
        "is_bali_minor_event": int(bool(kecil)),
        "event_name": " | ".join(nama) if nama else "Tidak ada event",
        "sumber": "aturan",
    }


@lru_cache(maxsize=1)
def _data_ds() -> dict[date, dict]:
    if not FILE_DS.exists():
        return {}
    with FILE_DS.open(encoding="utf-8") as f:
        return {date.fromisoformat(r["tanggal"]): {**{k: int(r[k]) for k in KOLOM},
                                                   "event_name": r["event_name"], "sumber": "data DS"}
                for r in csv.DictReader(f)}


def event_pada(d: date) -> dict:
    """Tanda event tanggal d: data DS bila ada, selain itu aturan siklus."""
    return _data_ds().get(d) or hitung_event(d)


def is_event(d: date) -> int:
    return event_pada(d)["is_event"]
