"""Contoh request siap-coba untuk Swagger (/docs).

Di Swagger, buka endpoint -> "Try it out" -> pilih contoh di menu "Examples" -> "Execute".
Contoh forecast dan penjelasan dibaca dari app/contoh/*.json (data uji 3 produk, 35 hari).
"""
from __future__ import annotations

import json
from pathlib import Path

_DIR = Path(__file__).resolve().parent / "contoh"


def _baca(nama: str) -> dict:
    try:
        return json.loads((_DIR / nama).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


FORECAST = {
    "tiga_produk": {
        "summary": "3 produk, riwayat 35 hari",
        "description": "Data uji Banana Strudel, Banana Nugget, dan Banana Cake. Target: sehari setelah riwayat terakhir.",
        "value": _baca("contoh_forecast.json"),
    },
}

PENJELASAN = {
    "tiga_produk": {
        "summary": "Penjelasan untuk 3 rekomendasi",
        "description": "Angka diambil dari hasil /v1/forecast. Gemini hanya menjelaskan, angka tidak diubah.",
        "value": _baca("contoh_penjelasan.json"),
    },
}

_KONTEKS = {
    "latest_prediction": {
        "target_date": "2026-12-09",
        "items": [
            {"product_name": "Banana Strudel", "recommended_quantity": 4, "unit_label": "pcs"},
            {"product_name": "Banana Nugget", "recommended_quantity": 0, "unit_label": "pcs"},
            {"product_name": "Banana Cake", "recommended_quantity": 1, "unit_label": "pcs"},
        ],
    },
    "sales_summary": {
        "period": "7 hari terakhir",
        "items": [
            {"product_name": "Banana Strudel", "total_sold": 46, "total_waste": 7},
            {"product_name": "Banana Cake", "total_sold": 8, "total_waste": 2},
        ],
    },
}


def _chat(pesan: str, konteks: bool = False) -> dict:
    body = {"contract_version": "1", "message": pesan}
    if konteks:
        body["context"] = _KONTEKS
    return body


CHAT = {
    "cara_pakai": {
        "summary": "Cara memakai aplikasi (system_guide)",
        "description": "Dijawab dari dokumen panduan; navigation mengarah ke halaman aplikasi.",
        "value": _chat("Bagaimana cara memakai aplikasi ini?"),
    },
    "prediksi": {
        "summary": "Rekomendasi besok (prediction, pakai context)",
        "description": "Angka dijawab dari context yang dikirim Back-end, bukan dikarang.",
        "value": _chat("Besok bikin strudel berapa?", konteks=True),
    },
    "penjualan": {
        "summary": "Ringkasan penjualan (sales, pakai context)",
        "value": _chat("Minggu ini produk apa yang paling laku?", konteks=True),
    },
    "sop": {
        "summary": "Pertanyaan SOP dari PDF owner",
        "value": _chat("Bagaimana SOP kalau ada pesanan pre-order?"),
    },
    "luar_konteks": {
        "summary": "Di luar konteks (ditolak sopan)",
        "description": "Respons 200, intent other, header X-Assistant-Guardrail: luar_konteks.",
        "value": _chat("Siapa presiden Indonesia sekarang?"),
    },
}
