"""Percobaan lokal: apakah fitur event Bali dari DS menurunkan galat LightGBM?

Data: CSV feature-engineered DS (transaksi sama persis dengan bananettes_sales_daily_clean.csv,
ditambah penanda event per tanggal). Penanda event diambil per tanggal lalu ditempel ke baris
fitur sebagai fitur tambahan untuk tanggal target. Event adalah info kalender yang sudah
diketahui sebelumnya, jadi tidak ada kebocoran data.

Hasil percobaan ini yang menjadi dasar lightgbm-v2 (fitur is_event dari data DS).
Protokol sama dengan latih_model.py (validasi bergulir Agustus dan September, grid LightGBM yang
sama, uji Oktober sekali). Model dan metadata di model/ TIDAK disentuh.

Data DS tidak disimpan di repo (ada di Drive tim). Taruh bananettes_sales_feature_engineered.csv di pelatihan/data/.
Jalankan dari folder utama repo:
    python pelatihan/percobaan_event_bali.py
    python pelatihan/percobaan_event_bali.py --kalender hasil/event_bali/kalender_event_bali.csv
"""
from __future__ import annotations

import argparse
import json
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from app import preprocessing as pp  # noqa: E402
from app.model_ml import ModelBanaPlan  # noqa: E402
import latih_model as lm  # noqa: E402

warnings.filterwarnings("ignore")

HASIL_DASAR = ROOT / "hasil" / "event_bali"
DASAR = list(pp.FITUR[:12])  # 12 fitur awal, tanpa is_event
EVENT = ["is_national_holiday", "is_bali_event", "is_event", "is_pre_galungan", "is_pre_kuningan",
         "is_bali_minor_event"]

SKENARIO = {
    "A. Tanpa event (lightgbm-v1)": [],
    "B. + event Bali besar": ["is_bali_event"],
    "C. + menjelang Galungan/Kuningan": ["is_pre_galungan", "is_pre_kuningan"],
    "D. + rerainan kecil": ["is_bali_minor_event"],
    "E. + is_event (lightgbm-v2)": ["is_event"],
    "F. + semua fitur event Bali": ["is_bali_event", "is_pre_galungan", "is_pre_kuningan", "is_bali_minor_event"],
}


def pakai_fitur(tambahan: list[str]) -> None:
    # model_ml memakai objek list yang sama, jadi ubah isinya (bukan ganti objek)
    pp.FITUR[:] = DASAR + tambahan


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=ROOT / "pelatihan" / "data" / "bananettes_sales_feature_engineered.csv")
    ap.add_argument("--kalender", type=Path, default=None,
                    help="kalender_event_bali.csv; bila diisi, tanda event diambil dari kalender, bukan dari data DS")
    args = ap.parse_args()

    mentah = pd.read_csv(args.data)
    if args.kalender:
        event = (pd.read_csv(args.kalender).assign(tanggal=lambda d: pd.to_datetime(d["tanggal"]))
                 .set_index("tanggal")[EVENT + ["event_name"]])
    else:
        event = (mentah.drop_duplicates("tanggal_transaksi")
                 .assign(tanggal=lambda d: pd.to_datetime(d["tanggal_transaksi"]))
                 .set_index("tanggal")[EVENT + ["event_name"]])
    panel = pp.panel_dari_data_ds(mentah)
    semua = pp.buat_fitur(panel, pp.tanggal_layak(panel), kolom=pp.PRODUK)
    semua = semua.drop(columns=["is_event"]).join(event, on="tanggal")
    assert semua[EVENT].notna().all().all()

    hari = semua.drop_duplicates("tanggal")
    hari = hari.assign(bulan=hari["tanggal"].dt.strftime("%Y-%m"))
    sebaran = hari.groupby("bulan")[EVENT + ["libur_nasional"]].sum().astype(int)
    print("Hari buka bertanda event per bulan (baris fitur mulai 9 Juni):\n" + sebaran.to_string())

    latih = semua[semua["tanggal"] < lm.AWAL_UJI]
    uji = semua[semua["tanggal"] >= lm.AWAL_UJI].copy()
    hasil, prediksi = [], uji[["tanggal", "produk", "aktual", "event_name", "is_bali_minor_event"]].copy()
    for nama, tambahan in SKENARIO.items():
        pakai_fitur(tambahan)
        skor = [(lm.skor_validasi(semua, "LightGBM", cfg), cfg) for cfg in lm.GRID["LightGBM"]]
        s, cfg = min(skor, key=lambda x: x[0])
        m = ModelBanaPlan("LightGBM", **cfg).fit(latih, latih["aktual"])
        p = m.predict(uji)
        prediksi[nama] = p
        ev = uji["is_event"].to_numpy() == 1
        imp = dict(zip(pp.FITUR, m.estimator_[0].booster_.feature_importance("split")))
        baris = {"skenario": nama, "MAE validasi Agu-Sep": s, "MAE uji Oktober": lm.mae(uji["aktual"], p),
                 "MAE Okt hari event": lm.mae(uji["aktual"][ev], p[ev]),
                 "MAE Okt hari biasa": lm.mae(uji["aktual"][~ev], p[~ev]),
                 **{f"MAE {k.replace('Banana ', '')}": lm.mae(uji["aktual"][uji["produk"] == k],
                                                               p[(uji["produk"] == k).to_numpy()])
                    for k in pp.PRODUK},
                 "dipakai pohon (split)": {f: int(imp[f]) for f in tambahan},
                 "pengaturan": ModelBanaPlan("LightGBM", **cfg).deskripsi()}
        hasil.append(baris)
        print(f"{nama:36s} val {s:.4f}  Okt {baris['MAE uji Oktober']:.4f}  "
              f"(event {baris['MAE Okt hari event']:.3f} / biasa {baris['MAE Okt hari biasa']:.3f})  "
              f"split {baris['dipakai pohon (split)']}")
    pp.FITUR[:] = DASAR + ["is_event"]  # kembalikan daftar fitur layanan

    HASIL = HASIL_DASAR / ("dari_kalender" if args.kalender else "dari_data_ds")
    HASIL.mkdir(parents=True, exist_ok=True)
    tabel = pd.DataFrame(hasil).drop(columns=["pengaturan", "dipakai pohon (split)"]).set_index("skenario")
    tabel.round(4).to_csv(HASIL / "perbandingan.csv")
    sebaran.to_csv(HASIL / "sebaran_event_per_bulan.csv")
    prediksi.round(3).to_csv(HASIL / "prediksi_oktober.csv", index=False)
    (HASIL / "ringkasan.json").write_text(json.dumps(
        {"data": args.data.name, "hasil": hasil},
        indent=2, ensure_ascii=False, default=float), encoding="utf-8")
    print("\n" + tabel.round(3).to_string())
    print("Tersimpan di", HASIL.relative_to(ROOT))


if __name__ == "__main__":
    main()
