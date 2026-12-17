"""Model tambahan: klasifikasi "besok laku atau tidak" per produk (2 kelas).

Pertanyaan yang dijawab: besok, apakah produk ini terjual minimal 1 pcs?
- kelas 1 "laku"     : jumlah terjual > 0
- kelas 0 "preorder" : jumlah terjual = 0 -> saran untuk owner: buka pre-order, jangan stok

Model ini melengkapi model prediksi jumlah (LightGBM regresi). Model regresi menjawab "berapa",
model ini menjawab "perlu stok atau cukup pre-order". Data yang dipakai sama (penjualan harian
Juni–Oktober 2026, hari buka saja), begitu pula fiturnya (`app/preprocessing.py`), sehingga
fitur saat pelatihan sama dengan fitur saat layanan API berjalan.

Pembagian data mengikuti `latih_model.py` (berbasis waktu, tanpa kebocoran):
- Pemilihan model, penanganan kelas tidak seimbang, dan ambang: validasi bergulir 2 lipatan
    lipatan 1: latih Juni–Juli,     validasi Agustus
    lipatan 2: latih Juni–Agustus,  validasi September
  Skor = rata-rata F1 makro kedua lipatan.
- Evaluasi akhir: latih Juni–September, uji Oktober (Oktober tidak dipakai untuk memilih apa pun).
- Model untuk deploy: dilatih ulang Juni–Oktober dengan pengaturan terpilih.

Jalankan dari folder utama repo (data di pelatihan/data/):
    .venv/Scripts/python pelatihan/latih_klasifikasi_laku.py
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
from lightgbm import LGBMClassifier
from sklearn.base import clone
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, classification_report, confusion_matrix, f1_score,
                             precision_score, recall_score)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app import preprocessing as pp  # noqa: E402

warnings.filterwarnings("ignore")

DATA = ROOT / "pelatihan" / "data" / "bananettes_sales_daily_clean.csv"
HASIL = ROOT / "hasil" / "klasifikasi_laku"
ARTEFAK = ROOT / "model"
VERSI = "klasifikasi-laku-v1"

LIPATAN = [(pd.Timestamp("2026-08-01"), pd.Timestamp("2026-09-01")),
           (pd.Timestamp("2026-09-01"), pd.Timestamp("2026-10-01"))]
AWAL_UJI = pd.Timestamp("2026-10-01")
AMBANG = [0.3, 0.4, 0.5, 0.6, 0.7]
KELAS = {0: "preorder", 1: "laku"}


def buat_model(jenis: str, bobot: str | None, param: dict):
    if jenis == "Logistic Regression":
        return make_pipeline(StandardScaler(), LogisticRegression(C=param["C"], class_weight=bobot, max_iter=2000))
    if jenis == "Random Forest":
        return RandomForestClassifier(n_estimators=300, max_depth=param["max_depth"], min_samples_leaf=param["min_leaf"],
                                      class_weight=bobot, random_state=42, n_jobs=-1)
    if jenis == "LightGBM":
        return LGBMClassifier(num_leaves=param["num_leaves"], min_child_samples=param["min_child"], n_estimators=200,
                              learning_rate=0.03, class_weight=bobot, random_state=42, verbose=-1)
    raise ValueError(jenis)


GRID = {
    "Logistic Regression": [dict(C=c) for c in (0.1, 1.0, 10.0)],
    "Random Forest": [dict(max_depth=d, min_leaf=m) for d, m in itertools.product((3, 6), (5, 10))],
    "LightGBM": [dict(num_leaves=n, min_child=m) for n, m in itertools.product((4, 8), (10, 20))],
}
BOBOT = [None, "balanced"]  # None = tanpa penanganan; "balanced" = class weight (penanganan ketidakseimbangan)


def f1m(y, yhat) -> float:
    return float(f1_score(y, yhat, average="macro", zero_division=0))


def metrik(y, yhat) -> dict:
    return {
        "F1 makro": f1m(y, yhat),
        "F1 laku": float(f1_score(y, yhat, pos_label=1, zero_division=0)),
        "F1 preorder": float(f1_score(y, yhat, pos_label=0, zero_division=0)),
        "Precision preorder": float(precision_score(y, yhat, pos_label=0, zero_division=0)),
        "Recall preorder": float(recall_score(y, yhat, pos_label=0, zero_division=0)),
        "Akurasi": float(accuracy_score(y, yhat)),
    }


def skor_validasi(semua: pd.DataFrame, model) -> dict[float, float]:
    """F1 makro rata-rata 2 lipatan untuk setiap ambang."""
    per_ambang = {a: [] for a in AMBANG}
    for awal, akhir in LIPATAN:
        latih = semua[semua["tanggal"] < awal]
        val = semua[(semua["tanggal"] >= awal) & (semua["tanggal"] < akhir)]
        m = clone(model).fit(latih[pp.FITUR_KLASIFIKASI], latih["laku"])
        p = m.predict_proba(val[pp.FITUR_KLASIFIKASI])[:, 1]
        for a in AMBANG:
            per_ambang[a].append(f1m(val["laku"], (p >= a).astype(int)))
    return {a: float(np.mean(v)) for a, v in per_ambang.items()}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    args = ap.parse_args()

    panel = pp.panel_dari_data_ds(pd.read_csv(args.data))
    semua = pp.buat_fitur(panel, pp.tanggal_layak(panel), kolom=pp.PRODUK)
    semua["laku"] = (semua["aktual"] > 0).astype(int)
    print(f"Baris: {len(semua)} ({semua['tanggal'].min().date()} s/d {semua['tanggal'].max().date()}, hari buka)")

    # 0. Keseimbangan kelas
    seimbang = (semua.groupby("produk")["laku"].agg(laku="sum", jumlah="count")
                .assign(preorder=lambda d: d["jumlah"] - d["laku"]))
    seimbang.loc["Semua produk"] = seimbang.sum()
    seimbang["persen_preorder"] = (seimbang["preorder"] / seimbang["jumlah"] * 100).round(1)
    print("\nKeseimbangan kelas:\n" + seimbang.to_string())

    # 1. Pilih jenis model, class weight, hyperparameter, dan ambang lewat validasi bergulir
    log = []
    for jenis, grid in GRID.items():
        for bobot, param in itertools.product(BOBOT, grid):
            skor = skor_validasi(semua, buat_model(jenis, bobot, param))
            for a, s in skor.items():
                log.append({"model": jenis, "class_weight": bobot or "tidak", **{k: str(v) for k, v in param.items()},
                            "ambang": a, "F1 makro validasi": round(s, 4), "_param": param, "_bobot": bobot})
    log_df = pd.DataFrame(log)

    terbaik = {}
    for jenis in GRID:
        g = log_df[log_df["model"] == jenis]
        r = g.loc[g["F1 makro validasi"].idxmax()]
        terbaik[jenis] = r
        print(f"{jenis:20s} F1 validasi {r['F1 makro validasi']:.3f}  class_weight={r['class_weight']}, "
              f"ambang={r['ambang']}, {r['_param']}")

    # Pengaruh penanganan ketidakseimbangan dan ambang (untuk README)
    efek = (log_df.groupby(["model", "class_weight"])["F1 makro validasi"].max().unstack().round(4))
    efek_ambang = (log_df[log_df["ambang"] == 0.5].groupby(["model"])["F1 makro validasi"].max().rename("ambang 0,5")
                   .to_frame().join(log_df.groupby("model")["F1 makro validasi"].max().rename("ambang terbaik")).round(4))
    print("\nF1 validasi terbaik, tanpa vs dengan class weight:\n" + efek.to_string())
    print("\nF1 validasi terbaik, ambang 0,5 vs ambang terpilih:\n" + efek_ambang.to_string())

    # Baseline (tanpa pelatihan)
    def prediksi_baseline(df: pd.DataFrame) -> dict[str, np.ndarray]:
        return {
            "Baseline: laku bila kemarin laku": (df["lag1"] > 0).astype(int).to_numpy(),
            "Baseline: laku bila minggu lalu laku": (df["lag7"] > 0).astype(int).to_numpy(),
            "Baseline: laku bila rata-rata 7 hari >= 0,5": (df["rata7"] >= 0.5).astype(int).to_numpy(),
        }

    val_base = {k: [] for k in prediksi_baseline(semua.head(1))}
    for awal, akhir in LIPATAN:
        val = semua[(semua["tanggal"] >= awal) & (semua["tanggal"] < akhir)]
        for k, yhat in prediksi_baseline(val).items():
            val_base[k].append(f1m(val["laku"], yhat))
    val_base = {k: float(np.mean(v)) for k, v in val_base.items()}

    kandidat = {**{j: float(terbaik[j]["F1 makro validasi"]) for j in GRID}, **val_base}
    pilihan = max(kandidat, key=kandidat.get)
    print(f"\nTerpilih berdasarkan validasi: {pilihan} (F1 makro {kandidat[pilihan]:.3f})")

    # 2. Uji Oktober (sekali, untuk laporan)
    latih = semua[semua["tanggal"] < AWAL_UJI]
    uji = semua[semua["tanggal"] >= AWAL_UJI].copy()
    baris = {}
    for jenis in GRID:
        r = terbaik[jenis]
        m = buat_model(jenis, (None if r["class_weight"] == "tidak" else "balanced"), r["_param"]).fit(latih[pp.FITUR_KLASIFIKASI], latih["laku"])
        uji[f"peluang {jenis}"] = m.predict_proba(uji[pp.FITUR_KLASIFIKASI])[:, 1]
        uji[jenis] = (uji[f"peluang {jenis}"] >= r["ambang"]).astype(int)
        baris[jenis] = {"Jenis": "Model ML", "F1 makro validasi": float(r["F1 makro validasi"]), **metrik(uji["laku"], uji[jenis])}
    for k, yhat in prediksi_baseline(uji).items():
        uji[k] = yhat
        baris[k] = {"Jenis": "Baseline", "F1 makro validasi": val_base[k], **metrik(uji["laku"], yhat)}
    tabel = pd.DataFrame(baris).T.sort_values("F1 makro validasi", ascending=False)
    print("\nUji Oktober 2026:\n" + tabel.drop(columns="Jenis").astype(float).round(3).to_string())

    kolom_pilihan = pilihan
    per_produk = {}
    for p in pp.PRODUK:
        g = uji[uji["produk"] == p]
        per_produk[p] = {**metrik(g["laku"], g[kolom_pilihan]), "jumlah hari": int(len(g)),
                         "hari laku": int(g["laku"].sum())}
    per_produk = pd.DataFrame(per_produk).T
    print(f"\nPer produk ({pilihan}, uji Oktober):\n" + per_produk.round(3).to_string())
    laporan = classification_report(uji["laku"], uji[kolom_pilihan], target_names=["preorder", "laku"], digits=3)
    cm = confusion_matrix(uji["laku"], uji[kolom_pilihan], labels=[0, 1])
    print("\n" + laporan)
    print("Confusion matrix (baris = aktual preorder/laku, kolom = prediksi preorder/laku):\n", cm)

    # 3. Model deploy: latih ulang Juni–Oktober dengan pengaturan terpilih
    HASIL.mkdir(parents=True, exist_ok=True)
    meta = {
        "versi": VERSI,
        "tugas": "klasifikasi biner per produk: besok laku (terjual > 0) atau preorder (terjual = 0)",
        "kelas": KELAS,
        "terpilih_berdasarkan_validasi": pilihan,
        "aturan_pemilihan": "F1 makro rata-rata validasi Agustus dan September tertinggi; data Oktober tidak dipakai",
        "fitur": pp.FITUR_KLASIFIKASI,
        "keseimbangan_kelas": json.loads(seimbang.to_json(orient="index")),
        "f1_validasi": {k: round(v, 4) for k, v in kandidat.items()},
        "uji_oktober": json.loads(tabel.drop(columns="Jenis").astype(float).round(4).to_json(orient="index")),
        "uji_oktober_per_produk": json.loads(per_produk.round(4).to_json(orient="index")),
        "confusion_matrix_oktober": {"label": ["preorder", "laku"], "matriks": cm.tolist()},
        "data_latih_deploy": f"{semua['tanggal'].min().date()} s/d {semua['tanggal'].max().date()}",
    }
    if pilihan in GRID:
        r = terbaik[pilihan]
        model = buat_model(pilihan, (None if r["class_weight"] == "tidak" else "balanced"), r["_param"]).fit(semua[pp.FITUR_KLASIFIKASI], semua["laku"])
        meta["pengaturan"] = {"model": pilihan, "class_weight": r["class_weight"], "ambang": float(r["ambang"]),
                              **r["_param"]}
        joblib.dump({"model": model, "ambang": float(r["ambang"]), "fitur": pp.FITUR_KLASIFIKASI, "versi": VERSI, "kelas": KELAS},
                    ARTEFAK / "klasifikasi_laku.joblib")
        print("Model deploy tersimpan:", ARTEFAK / "klasifikasi_laku.joblib")
    else:
        print("Baseline lebih baik dari semua model ML; file model tidak disimpan.")

    log_df.drop(columns=["_param", "_bobot"]).to_csv(HASIL / "log_tuning.csv", index=False)
    seimbang.to_csv(HASIL / "keseimbangan_kelas.csv")
    efek.join(efek_ambang).to_csv(HASIL / "efek_class_weight_dan_ambang.csv")
    tabel.to_csv(HASIL / "perbandingan_model.csv")
    per_produk.to_csv(HASIL / "per_produk_oktober.csv")
    uji.round(4).to_csv(HASIL / "prediksi_oktober.csv", index=False)
    (HASIL / "classification_report_oktober.txt").write_text(laporan + "\nConfusion matrix:\n" + str(cm), encoding="utf-8")
    (HASIL / "ringkasan.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    (ARTEFAK / "metadata_klasifikasi_laku.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print("Hasil tersimpan di", HASIL)


if __name__ == "__main__":
    main()
