"""Memilih aturan rekomendasi jumlah produksi dari prediksi LightGBM.

Rekomendasi harus bilangan bulat >= 0 (Kontrak API v1.2). Beberapa calon aturan dibandingkan:
- sisa   = jumlah dibuat tetapi tidak terjual  (rekomendasi - aktual, bila positif)
- kurang = permintaan yang tidak terlayani     (aktual - rekomendasi, bila positif)
Aturan dipilih pada data validasi (Agustus dan September, validasi bergulir); Oktober hanya untuk laporan.

Jalankan dari folder utama repo (data di pelatihan/data/):
    python pelatihan/analisis_aturan.py
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import preprocessing as pp  # noqa: E402
from app.model_ml import ModelBanaPlan  # noqa: E402

HASIL = ROOT / "hasil"
META = json.loads((ROOT / "model" / "metadata.json").read_text(encoding="utf-8"))
DATA = ROOT / "pelatihan" / "data" / "bananettes_sales_daily_clean.csv"
CFG = META["pengaturan"]["LightGBM"]
LIPATAN = [("2026-08-01", "2026-09-01"), ("2026-09-01", "2026-10-01")]

ATURAN = {
    "A1 bulat ke atas (ceil)": lambda p: math.ceil(round(p, 6)),
    "A2 bulat terdekat (round)": lambda p: int(math.floor(p + 0.5)),
    "A3 bulat ke bawah (floor)": lambda p: math.floor(round(p, 6)),
    "A4 +10% lalu ke atas": lambda p: math.ceil(round(p * 1.1, 6)),
    "A5 +1 cadangan, bulat terdekat": lambda p: int(math.floor(p + 0.5)) + 1,
}


def model_baru() -> ModelBanaPlan:
    return ModelBanaPlan("LightGBM", CFG["param"], mode_target=CFG["mode_target"],
                         batas_kuantil=CFG["batas_kuantil"], seeds=(42,))


def evaluasi(df: pd.DataFrame) -> pd.DataFrame:
    baris = {}
    for nama, f in ATURAN.items():
        rek = np.array([f(p) for p in df["prediksi"]])
        aktual = df["aktual"].to_numpy()
        sisa = np.clip(rek - aktual, 0, None)
        kurang = np.clip(aktual - rek, 0, None)
        baris[nama] = {
            "total sisa": int(sisa.sum()), "total kurang": int(kurang.sum()),
            "sisa + kurang": int(sisa.sum() + kurang.sum()),
            "hari terpenuhi (%)": float((rek >= aktual).mean() * 100),
            "total dibuat": int(rek.sum()), "total terjual": int(aktual.sum()),
        }
    return pd.DataFrame(baris).T


def main() -> None:
    panel = pp.panel_dari_data_ds(pd.read_csv(DATA))
    semua = pp.buat_fitur(panel, pp.tanggal_layak(panel), kolom=pp.PRODUK)

    val = []
    for awal, akhir in LIPATAN:
        latih = semua[semua["tanggal"] < awal]
        v = semua[(semua["tanggal"] >= awal) & (semua["tanggal"] < akhir)].copy()
        v["prediksi"] = model_baru().fit(latih, latih["aktual"]).predict(v)
        val.append(v)
    val = pd.concat(val)

    latih = semua[semua["tanggal"] < "2026-10-01"]
    uji = semua[semua["tanggal"] >= "2026-10-01"].copy()
    uji["prediksi"] = model_baru().fit(latih, latih["aktual"]).predict(uji)

    t_val = evaluasi(val).sort_values(["sisa + kurang", "total sisa"])
    t_uji = evaluasi(uji).loc[t_val.index]
    pilihan = t_val.index[0]
    print(f"Validasi Agu–Sep ({len(val)} baris):\n{t_val.round(1).to_string()}\n")
    print(f"Uji Oktober ({len(uji)} baris):\n{t_uji.round(1).to_string()}\n")
    print("Aturan terpilih (validasi):", pilihan)

    per_produk = {}
    for p in pp.PRODUK:
        per_produk[p] = evaluasi(uji[uji["produk"] == p]).loc[pilihan].to_dict()
    print("Uji Oktober per produk, aturan terpilih:\n", pd.DataFrame(per_produk).T.round(1).to_string())

    HASIL.mkdir(exist_ok=True)
    t_val.round(2).to_csv(HASIL / "aturan_validasi.csv")
    t_uji.round(2).to_csv(HASIL / "aturan_uji_oktober.csv")
    (HASIL / "aturan_terpilih.json").write_text(json.dumps(
        {"aturan_terpilih": pilihan, "dasar": "sisa + kurang terendah pada validasi Agustus–September",
         "validasi": json.loads(t_val.round(2).to_json(orient="index")),
         "uji_oktober": json.loads(t_uji.round(2).to_json(orient="index"))}, indent=2, ensure_ascii=False),
        encoding="utf-8")


if __name__ == "__main__":
    main()
