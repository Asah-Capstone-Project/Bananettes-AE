"""Melatih dan membandingkan model prediksi permintaan Bananettes (tugas AE minggu 2).

Model: LightGBM dan MLP (scikit-learn), dibandingkan dengan baseline B1–B4.
Fitur: modul bersama `app/preprocessing.py`. Pembungkus model: `app/model_ml.py`.
Keduanya juga dipakai layanan API, sehingga prediksi online sama dengan hasil di sini.

Pembagian data (berbasis waktu, tanpa kebocoran):
- Pemilihan hyperparameter: validasi bergulir 2 lipatan
    lipatan 1: latih Juni–Juli,     validasi Agustus
    lipatan 2: latih Juni–Agustus,  validasi September
  Skor = rata-rata MAE kedua lipatan.
- Pemilihan model: skor validasi terendah di antara LightGBM, MLP, dan baseline B2.
- Evaluasi akhir: latih Juni–September, uji Oktober (Oktober tidak dipakai untuk memilih apa pun).
- Model untuk deploy: dilatih ulang Juni–Oktober dengan pengaturan terpilih.

Data penjualan tidak disimpan di repo ini (ada di Drive tim). Taruh bananettes_sales_daily_clean.csv di pelatihan/data/
atau beri path dengan --data. Jalankan dari folder utama repo:
    python pelatihan/latih_model.py
Keluaran: model/lightgbm.joblib, model/mlp.joblib, model/metadata.json (dipakai layanan), dan hasil/.
"""
from __future__ import annotations

import argparse
import itertools
import json
import sys
import warnings
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import preprocessing as pp  # noqa: E402
from app.model_ml import ModelBanaPlan  # noqa: E402

warnings.filterwarnings("ignore")

DATA = ROOT / "pelatihan" / "data" / "bananettes_sales_daily_clean.csv"
HASIL = ROOT / "hasil"
ARTEFAK = ROOT / "model"

LIPATAN = [(pd.Timestamp("2026-08-01"), pd.Timestamp("2026-09-01")),
           (pd.Timestamp("2026-09-01"), pd.Timestamp("2026-10-01"))]
AWAL_UJI = pd.Timestamp("2026-10-01")
SEEDS_MLP = (11, 22, 33, 44, 55)

GRID = {
    "LightGBM": [
        dict(mode_target=mt, batas_kuantil=bk, seeds=(42,),
             param=dict(objective=o, num_leaves=nl, min_child_samples=mc, n_estimators=ne, learning_rate=0.03))
        for mt, bk, o, nl, mc, ne in itertools.product(
            ["langsung", "koreksi"], [None, 0.98], ["regression_l1", "regression", "poisson"],
            [4, 8], [10, 20], [100, 300])
        if not (mt == "koreksi" and o == "poisson")  # poisson butuh target >= 0
    ],
    "MLP": [
        dict(mode_target=mt, batas_kuantil=bk, seeds=SEEDS_MLP, param=dict(hidden=h, alpha=a))
        for mt, bk, h, a in itertools.product(["langsung", "koreksi"], [None, 0.98], [(8,), (16,)], [0.1, 1.0, 10.0])
    ],
}


def mae(y, yhat):
    return float(np.mean(np.abs(np.asarray(y, float) - np.asarray(yhat, float))))


def mape(y, yhat):
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    ada = y > 0
    return float(np.mean(np.abs(y[ada] - yhat[ada]) / y[ada]) * 100) if ada.any() else float("nan")


def rmse(y, yhat):
    return float(np.sqrt(np.mean((np.asarray(y, float) - np.asarray(yhat, float)) ** 2)))


def wape(y, yhat):
    """Total selisih absolut dibagi total penjualan aktual (%). Tetap terdefinisi saat banyak hari bernilai 0."""
    y, yhat = np.asarray(y, float), np.asarray(yhat, float)
    return float(np.abs(y - yhat).sum() / y.sum() * 100) if y.sum() > 0 else float("nan")


def ringkas(df: pd.DataFrame, kolom: str) -> dict:
    out = {"MAE gabungan": mae(df["aktual"], df[kolom]), "RMSE gabungan": rmse(df["aktual"], df[kolom]),
           "WAPE gabungan (%)": wape(df["aktual"], df[kolom]), "MAPE gabungan (%)": mape(df["aktual"], df[kolom])}
    for p in pp.PRODUK:
        g = df[df["produk"] == p]
        out[f"MAE {p.replace('Banana ', '')}"] = mae(g["aktual"], g[kolom])
    return out


def skor_validasi(semua: pd.DataFrame, jenis: str, cfg: dict) -> float:
    hasil = []
    for awal, akhir in LIPATAN:
        latih = semua[semua["tanggal"] < awal]
        val = semua[(semua["tanggal"] >= awal) & (semua["tanggal"] < akhir)]
        m = ModelBanaPlan(jenis, **cfg).fit(latih, latih["aktual"])
        hasil.append(mae(val["aktual"], m.predict(val)))
    return float(np.mean(hasil))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()
    if not args.data.exists():
        sys.exit(f"Data tidak ditemukan: {args.data}\nUnduh bananettes_sales_daily_clean.csv dari Drive tim ke pelatihan/data/.")

    panel = pp.panel_dari_data_ds(pd.read_csv(args.data))
    semua = pp.buat_fitur(panel, pp.tanggal_layak(panel), kolom=pp.PRODUK)
    print(f"Baris fitur: {len(semua)} ({semua['tanggal'].min().date()} s/d {semua['tanggal'].max().date()})")

    # 1. Pilih pengaturan terbaik per jenis model dengan validasi bergulir
    log, terbaik = [], {}
    for jenis, grid in GRID.items():
        skor = []
        for cfg in grid:
            s = skor_validasi(semua, jenis, cfg)
            skor.append((s, cfg))
            log.append({"model": jenis, "mode_target": cfg["mode_target"], "batas_kuantil": cfg["batas_kuantil"],
                        **{k: str(v) for k, v in cfg["param"].items()}, "MAE validasi": round(s, 4)})
        s, cfg = min(skor, key=lambda x: x[0])
        terbaik[jenis] = {"cfg": cfg, "skor": s}
        print(f"{jenis:9s} MAE validasi {s:.3f}  {cfg['mode_target']}, kuantil {cfg['batas_kuantil']}, {cfg['param']}")

    val_b2 = []
    for awal, akhir in LIPATAN:
        val = semua[(semua["tanggal"] >= awal) & (semua["tanggal"] < akhir)]
        val_b2.append(mae(val["aktual"], val["rata7"]))
    skor_b2 = float(np.mean(val_b2))
    print(f"{'Baseline B2':9s} MAE validasi {skor_b2:.3f}")

    kandidat = {**{j: terbaik[j]["skor"] for j in terbaik}, "Baseline B2": skor_b2}
    pilihan = min(kandidat, key=kandidat.get)
    print(f"Terpilih berdasarkan validasi: {pilihan}")

    # 2. Uji Oktober (sekali, untuk laporan)
    latih = semua[semua["tanggal"] < AWAL_UJI]
    uji = semua[semua["tanggal"] >= AWAL_UJI].copy()
    for jenis in GRID:
        m = ModelBanaPlan(jenis, **terbaik[jenis]["cfg"]).fit(latih, latih["aktual"])
        uji[jenis] = m.predict(uji)
    baseline = {"B1 Hari sama minggu lalu": "lag7", "B2 Rata-rata 7 hari buka": "rata7",
                "B3 Rata-rata hari sama 4 minggu": "rata_hari_sama4", "B4 Rata-rata 28 hari": "rata28"}
    for nama, kolom in baseline.items():
        uji[nama] = uji[kolom]

    tabel = pd.DataFrame({k: ringkas(uji, k) for k in [*GRID, *baseline]}).T.sort_values("MAE gabungan")
    tabel.insert(0, "Jenis", ["Model ML" if i in GRID else "Baseline" for i in tabel.index])
    tabel.insert(1, "MAE validasi Agu–Sep", [terbaik[i]["skor"] if i in GRID else (skor_b2 if i.startswith("B2") else np.nan)
                                              for i in tabel.index])
    print("\nUji Oktober 2026:\n" + tabel.round(3).to_string())

    # 3. Model deploy: latih ulang Juni–Oktober
    ARTEFAK.mkdir(parents=True, exist_ok=True)
    for jenis in GRID:  # hanya model prediksi; asisten.joblib tidak disentuh
        (ARTEFAK / f"{jenis.lower()}.joblib").unlink(missing_ok=True)
    for jenis in GRID:
        m = ModelBanaPlan(jenis, **terbaik[jenis]["cfg"]).fit(semua, semua["aktual"])
        joblib.dump(m, ARTEFAK / f"{jenis.lower()}.joblib")

    HASIL.mkdir(exist_ok=True)
    tabel.round(4).to_csv(HASIL / "perbandingan_model.csv")
    uji.round(3).to_csv(HASIL / "prediksi_oktober.csv", index=False)
    pd.DataFrame(log).to_csv(HASIL / "log_tuning.csv", index=False)
    import lightgbm, sklearn
    meta = {
        "terpilih_berdasarkan_validasi": pilihan,
        "aturan_pemilihan": "MAE rata-rata validasi Agustus dan September terendah; data Oktober tidak dipakai",
        "fitur": pp.FITUR,
        "pengaturan": {j: ModelBanaPlan(j, **terbaik[j]["cfg"]).deskripsi() for j in GRID},
        "mae_validasi": {**{j: round(terbaik[j]["skor"], 4) for j in GRID}, "Baseline B2": round(skor_b2, 4)},
        "uji_oktober": json.loads(tabel.round(4).to_json(orient="index")),
        "data_latih_deploy": f"{semua['tanggal'].min().date()} s/d {semua['tanggal'].max().date()}",
        "versi": {"lightgbm": lightgbm.__version__, "scikit-learn": sklearn.__version__, "pandas": pd.__version__},
    }
    teks = json.dumps(meta, indent=2, ensure_ascii=False)
    (ARTEFAK / "metadata.json").write_text(teks, encoding="utf-8")
    (HASIL / "ringkasan.json").write_text(teks, encoding="utf-8")
    print("Tersimpan di", ARTEFAK.name, "dan", HASIL.name)


if __name__ == "__main__":
    main()
