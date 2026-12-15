"""Mengukur pengaruh tuning hyperparameter: pengaturan bawaan library vs pengaturan hasil tuning.

Skema sama dengan latih_model.py: MAE validasi bergulir (Agustus, September) dan MAE uji Oktober.
Pengaturan hasil tuning dibaca dari hasil/ringkasan.json. Hasil ditulis ke hasil/efek_tuning.csv.

Jalankan dari folder utama repo:
    python pelatihan/efek_tuning.py
"""
from __future__ import annotations

import json
import sys
import warnings
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import latih_model as lm  # noqa: E402
from app import preprocessing as pp  # noqa: E402
from app.model_ml import ModelBanaPlan  # noqa: E402

warnings.filterwarnings("ignore")


def cfg_dari(d: dict, seeds: tuple) -> dict:
    p = dict(d["param"])
    if "hidden" in p:
        p["hidden"] = tuple(p["hidden"])
    return dict(mode_target=d["mode_target"], batas_kuantil=d["batas_kuantil"], seeds=seeds, param=p)


def main() -> None:
    panel = pp.panel_dari_data_ds(pd.read_csv(lm.DATA))
    semua = pp.buat_fitur(panel, pp.tanggal_layak(panel), kolom=pp.PRODUK)
    ringkasan = json.loads((lm.HASIL / "ringkasan.json").read_text(encoding="utf-8"))

    konfig = {
        # Bawaan LGBMRegressor: objective regression (L2), 31 daun, min 20 sampel, 100 pohon, lr 0,1
        "LightGBM bawaan": ("LightGBM", dict(mode_target="langsung", batas_kuantil=None, seeds=(42,), param=dict(
            objective="regression", num_leaves=31, min_child_samples=20, n_estimators=100, learning_rate=0.1))),
        "LightGBM tuning": ("LightGBM", cfg_dari(ringkasan["pengaturan"]["LightGBM"], (42,))),
        # Bawaan MLPRegressor: 1 lapis 100 neuron, alpha 0,0001
        "MLP bawaan": ("MLP", dict(mode_target="langsung", batas_kuantil=None, seeds=lm.SEEDS_MLP,
                                   param=dict(hidden=(100,), alpha=0.0001))),
        "MLP tuning": ("MLP", cfg_dari(ringkasan["pengaturan"]["MLP"], lm.SEEDS_MLP)),
    }

    latih = semua[semua["tanggal"] < lm.AWAL_UJI]
    uji = semua[semua["tanggal"] >= lm.AWAL_UJI]
    baris = []
    for nama, (jenis, cfg) in konfig.items():
        val = lm.skor_validasi(semua, jenis, cfg)
        m = ModelBanaPlan(jenis, **cfg).fit(latih, latih["aktual"])
        baris.append({"pengaturan": nama, "MAE validasi Agu–Sep": round(val, 3),
                      "MAE uji Okt": round(lm.mae(uji["aktual"], m.predict(uji)), 3)})
        print(f"{nama:16s} validasi {val:.3f}  uji {baris[-1]['MAE uji Okt']:.3f}")
    pd.DataFrame(baris).to_csv(lm.HASIL / "efek_tuning.csv", index=False)


if __name__ == "__main__":
    main()
