"""Menghitung MAE, RMSE, WAPE, dan MAPE uji Oktober dari prediksi yang sudah tersimpan.

Membaca hasil/prediksi_oktober.csv (keluaran latih_model.py), jadi model tidak dilatih ulang dan artefak
deploy di model/ tidak berubah. Hasil: hasil/metrik_uji_oktober.csv.

- RMSE: seperti MAE, tetapi selisih besar diberi bobot lebih (peka terhadap meleset jauh pada hari ramai).
- WAPE: total selisih absolut dibagi total penjualan aktual. Berbeda dengan MAPE, WAPE tetap terdefinisi pada hari
  tanpa penjualan, yang banyak terjadi pada Nugget dan Cake.

Jalankan dari folder utama repo:
    python pelatihan/metrik_uji.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
import latih_model as lm  # noqa: E402

MODEL = ["LightGBM", "MLP", "B1 Hari sama minggu lalu", "B2 Rata-rata 7 hari buka",
         "B3 Rata-rata hari sama 4 minggu", "B4 Rata-rata 28 hari"]


def main() -> None:
    uji = pd.read_csv(lm.HASIL / "prediksi_oktober.csv")
    baris = []
    for nama in MODEL:
        r = {"model": nama, "MAE": lm.mae(uji["aktual"], uji[nama]), "RMSE": lm.rmse(uji["aktual"], uji[nama]),
             "WAPE (%)": lm.wape(uji["aktual"], uji[nama]), "MAPE aktual>0 (%)": lm.mape(uji["aktual"], uji[nama])}
        for p, g in uji.groupby("produk"):
            singkat = p.replace("Banana ", "")
            r[f"RMSE {singkat}"] = lm.rmse(g["aktual"], g[nama])
            r[f"WAPE {singkat} (%)"] = lm.wape(g["aktual"], g[nama])
        baris.append(r)
    tabel = pd.DataFrame(baris).sort_values("MAE").round(3)
    tabel.to_csv(lm.HASIL / "metrik_uji_oktober.csv", index=False)
    print(f"Uji Oktober: {len(uji)} pasangan, total terjual {int(uji['aktual'].sum())}")
    print(tabel.to_string(index=False))


if __name__ == "__main__":
    main()
