"""Memeriksa dan mengekspor kalender event harian (libur nasional + hari raya/rerainan Bali).

Aturan kalendernya ada di app/kalender_event.py (dipakai layanan dan pelatihan).
Script ini (1) memilih posisi ngunaratri yang cocok dengan Purnama/Tilem data DS dan paling dekat
fase bulan astronomis, (2) mencocokkan aturan dengan tanda event DS, dan (3) menulis kalender
sampai akhir 2027 untuk dicek tim DS.

Kenapa: model memprediksi untuk tanggal yang belum terjadi, jadi tanda event harus berasal dari
kalender, bukan dari data penjualan. Data DS hanya memberi tanda event di hari buka Juni–Oktober
2026. Script ini memakai pola dari data itu untuk menghitung tanggal ke depan.

Aturan (semuanya dihitung, tidak ada tanggal yang diketik tangan):
- Pawukon (siklus 210 hari): wuku (30 minggu), saptawara (hari), pancawara (5), triwara (3).
  Titik acuan: Galungan 17 Juni 2026 = Buda Kliwon wuku Dungulan (dari data DS).
  * Kajeng Kliwon   : triwara Kajeng + Kliwon (tiap 15 hari)
  * Anggara Kasih   : Selasa Kliwon (tiap 35 hari)
  * Buda Wage       : Rabu Wage (tiap 35 hari)
  * Buda Keliwon    : Rabu Kliwon (tiap 35 hari; Dungulan = Galungan, Sinta = Pagerwesi)
  * Tumpek          : Sabtu Kliwon (tiap 35 hari; Dungulan+7 = Kuningan)
  * Hari Bhatara Sri: Jumat Umanis (tiap 35 hari; data DS menandai 3 Juli dan 7 Agustus)
  * Hari raya 210 hari: Galungan & Kuningan beserta penampahan/umanis, Saraswati, serta
    rerainan sekitar Saraswati yang dipakai DS (Paid-Paidan, Patetegan, Pangredanaan).
  * Menjelang Galungan = G-14 s/d G-2, menjelang Kuningan = K-7 s/d K-2 (sama dengan data DS).
- Purnama/Tilem: pengalantaka Bali disederhanakan. Setengah bulan = 15 hari, kecuali ada hari
  ngunaratri (tiap 63 hari) sehingga 14 hari. Acuan Tilem 14 Juli 2026 dari data DS; posisi
  ngunaratri dipilih yang cocok dengan semua Purnama/Tilem DS dan paling dekat dengan fase bulan
  astronomis (rumus Meeus). Bisa meleset 1 hari: perlu dicek DS.
- Libur nasional: library `holidays` (sama dengan fitur libur_nasional di layanan AE).

Belum tercakup (perlu sasih/aturan lain): Siwaratri, Tumpek/hari raya berbasis sasih lain.
Nyepi sudah tercakup sebagai libur nasional.

Taruh bananettes_sales_feature_engineered.csv (Drive tim) di pelatihan/data/, lalu dari folder utama repo:
    python pelatihan/buat_kalender_event_bali.py
Keluaran: hasil/event_bali/kalender_event_bali.csv dan kalender_vs_ds.csv
"""
from __future__ import annotations

import argparse
import math
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "pelatihan" / "data"
FOLDER = ROOT / "hasil" / "event_bali"

sys.path.insert(0, str(ROOT))
from app import kalender_event as ke  # noqa: E402

TIDAK_ADA_DI_DS = {"Pagerwesi", "Banyu Pinaruh", "Soma Ribek", "Sabuh Mas"}


# ------------------------------------------------------------------ fase bulan (Meeus, bab 49)

def _fase_bulan_utc(k: float) -> datetime:
    T = k / 1236.85
    jde = (2451550.09766 + 29.530588861 * k + 0.00015437 * T**2 - 0.000000150 * T**3 + 0.00000000073 * T**4)
    E = 1 - 0.002516 * T - 0.0000074 * T**2
    r = math.radians
    M = r(2.5534 + 29.10535670 * k - 0.0000014 * T**2)
    Mp = r(201.5643 + 385.81693528 * k + 0.0107582 * T**2 + 0.00001238 * T**3)
    F = r(160.7108 + 390.67050284 * k - 0.0016118 * T**2 - 0.00000227 * T**3)
    Om = r(124.7746 - 1.56375588 * k + 0.0020672 * T**2)
    if k % 1 == 0:  # bulan baru
        a = (-0.40720, 0.17241, 0.01608, 0.01039, 0.00739, -0.00514, 0.00208)
    else:           # bulan purnama
        a = (-0.40614, 0.17302, 0.01614, 0.01043, 0.00734, -0.00515, 0.00209)
    jde += (a[0] * math.sin(Mp) + a[1] * E * math.sin(M) + a[2] * math.sin(2 * Mp) + a[3] * math.sin(2 * F)
            + a[4] * E * math.sin(Mp - M) + a[5] * E * math.sin(Mp + M) + a[6] * E * E * math.sin(2 * M)
            - 0.00111 * math.sin(Mp - 2 * F) - 0.00057 * math.sin(Mp + 2 * F) + 0.00056 * E * math.sin(2 * Mp + M)
            - 0.00042 * math.sin(3 * Mp) + 0.00042 * E * math.sin(M + 2 * F) + 0.00038 * E * math.sin(M - 2 * F)
            - 0.00024 * E * math.sin(2 * Mp - M) - 0.00017 * math.sin(Om))
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(days=jde - 2440587.5)


def fase_astronomis(awal: date, akhir: date) -> dict[date, str]:
    """{tanggal WITA: 'Purnama'/'Tilem'} dari rumus astronomis (untuk pembanding)."""
    wita = timezone(timedelta(hours=8))
    hasil = {}
    k0 = math.floor((awal.year + (awal.timetuple().tm_yday / 365.25) - 2000) * 12.3685) - 2
    for i in range(0, 60):
        for setengah, nama in ((0.0, "Tilem"), (0.5, "Purnama")):
            t = _fase_bulan_utc(k0 + i + setengah).astimezone(wita).date()
            if awal <= t <= akhir:
                hasil[t] = nama
    return hasil


# ------------------------------------------------------------------ pengalantaka (Purnama/Tilem Bali)

def pilih_ngunaratri(ds: dict[date, str], awal: date, akhir: date) -> tuple[date, list]:
    astro = fase_astronomis(awal, akhir)
    calon = []
    for geser in range(63):
        n = ke.TILEM_ACUAN + timedelta(days=geser)
        pt = ke.purnama_tilem(awal, akhir, n)
        if any(pt.get(t) != v for t, v in ds.items()):
            continue
        selisih = []
        for t, v in pt.items():
            dekat = min((abs((a - t).days), a) for a, nm in astro.items() if nm == v)
            selisih.append((dekat[1] - t).days)
        calon.append((sum(abs(s) for s in selisih), n, selisih))
    if not calon:
        raise SystemExit("Tidak ada posisi ngunaratri yang cocok dengan Purnama/Tilem data DS")
    calon.sort(key=lambda x: x[0])
    return calon[0][1], calon


# ------------------------------------------------------------------ kalender

def buat_kalender(awal: date, akhir: date) -> pd.DataFrame:
    """Kalender menurut aturan siklus saja (app/kalender_event.py), untuk dicek tim DS."""
    baris = []
    d = awal
    while d <= akhir:
        ev = ke.hitung_event(d)
        nama = ev["event_name"].split(" | ")
        baris.append({"tanggal": d, "day_of_week": d.weekday(), "day_of_month": d.day, "month": d.month,
                      "is_weekend": int(d.weekday() >= 5), **{k: ev[k] for k in ke.KOLOM},
                      "event_name": ev["event_name"], **ke.pawukon(d),
                      "perlu_konfirmasi_ds": " | ".join(n for n in nama if n in TIDAK_ADA_DI_DS
                                                        or n in ("Purnama", "Tilem", "Hari Bhatara Sri"))
                      if d > date(2026, 10, 31) else ""})
        d += timedelta(days=1)
    return pd.DataFrame(baris).drop(columns=["posisi210"])


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-ds", type=Path, default=DATA / "bananettes_sales_feature_engineered.csv")
    ap.add_argument("--sampai", default="2027-12-31")
    args = ap.parse_args()
    awal, akhir = date(2026, 6, 1), date.fromisoformat(args.sampai)

    ds = pd.read_csv(args.data_ds, parse_dates=["tanggal_transaksi"]).drop_duplicates("tanggal_transaksi")
    ds["tanggal"] = ds["tanggal_transaksi"].dt.date
    fase_ds = {}
    for t, nama in zip(ds["tanggal"], ds["event_name"]):
        for n in str(nama).split(" | "):
            if n in ("Purnama", "Tilem"):
                fase_ds[t] = n
    ngunaratri, calon = pilih_ngunaratri(fase_ds, awal, akhir)
    if ngunaratri != ke.NGUNARATRI:
        print(f"PERINGATAN: ngunaratri terbaik {ngunaratri} berbeda dengan app/kalender_event.py ({ke.NGUNARATRI})")
    print(f"Posisi ngunaratri cocok dengan DS: {len(calon)} pilihan; dipakai {ngunaratri} "
          f"(total selisih vs astronomis {calon[0][0]} hari dari {len(calon[0][2])} Purnama/Tilem)")

    kal = buat_kalender(awal, akhir)
    FOLDER.mkdir(parents=True, exist_ok=True)
    kal.to_csv(FOLDER / "kalender_event_bali.csv", index=False)

    # ---- cocokkan dengan data DS di hari buka
    gab = ds.merge(kal, on="tanggal", suffixes=("", "_kal")).set_index("tanggal")
    kol = ke.KOLOM
    print(f"\nCocok dengan data DS di {len(gab)} hari buka (Jun-Okt 2026):")
    beda = []
    for c in kol:
        s = gab[c] != gab[c + "_kal"]
        print(f"  {c:22s} cocok {int((~s).sum())}/{len(gab)}")
        for t in gab.index[s]:
            beda.append({"tanggal": t, "kolom": c, "DS": int(gab.at[t, c]), "kalender": int(gab.at[t, c + "_kal"]),
                         "event DS": gab.at[t, "event_name"], "event kalender": gab.at[t, "event_name_kal"]})
    beda = pd.DataFrame(beda)
    beda.to_csv(FOLDER / "kalender_vs_ds.csv", index=False)
    if len(beda):
        print("\nTanggal yang berbeda (lihat kalender_vs_ds.csv):")
        print(beda.drop_duplicates("tanggal")[["tanggal", "event DS", "event kalender"]].to_string(index=False))
    ke_depan = kal[kal["tanggal"] > date(2026, 10, 31)]
    print(f"\nKalender {awal} s/d {akhir}: {len(kal)} hari, ke depan (mulai Nov 2026) "
          f"{int(ke_depan['is_event'].sum())} hari event, {int(ke_depan['is_bali_event'].sum())} hari raya besar")
    print("Tersimpan:", (FOLDER / "kalender_event_bali.csv").relative_to(ROOT))


if __name__ == "__main__":
    main()
