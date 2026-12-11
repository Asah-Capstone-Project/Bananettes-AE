"""Membangun model AI Assistant -> service/model/asisten.joblib.

Isi file:
- chunks     : potongan dokumen internal: dokumen markdown (asisten/docs) (satu bagian "##" = satu potongan)
               + PDF SOP owner (SOP*.pdf) (dipotong per bagian, cara Puterayasa: sop_pdf.py)
- embedding  : vektor Gemini (gemini-embedding-001, 768 dimensi, dinormalisasi) tiap potongan -> pencarian makna
- bm25       : indeks BM25 (stemmer Sastrawi) -> pencarian kata
- retriever  : TF-IDF n-gram karakter (tahan salah ketik) -> pencarian ketiga, dan cadangan bila Gemini gagal
- matriks    : vektor TF-IDF semua potongan (dinormalisasi, jadi perkalian = cosine similarity)
- intent     : TF-IDF (kata + karakter) + Logistic Regression, 5 label internal
- rute       : daftar rute aplikasi (rute_aplikasi.json) untuk navigation

Butuh GEMINI_API_KEY di .env (embedding) dan pymupdf (requirements-dev.txt).
Dokumen dibaca dari asisten/docs bila ada (repo Bananettes-AE), selain itu dari ae/assistant/docs (lokal).
Jalankan dari root service (repo Bananettes-AE, atau ae/service di lokal):
    python scripts/bangun_asisten.py
Evaluasi lengkap: python scripts/evaluasi_asisten.py
"""
from __future__ import annotations

import json
import re
import sys
from datetime import datetime
from pathlib import Path

import os

import joblib
import pandas as pd
from dotenv import load_dotenv
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

SERVICE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE))
sys.path.insert(0, str(SERVICE / "scripts"))
from app.asisten import normalisasi  # noqa: E402
from app.pencarian import EMBED_DIM, bangun_bm25, embed_dokumen, model_embedding, tokenisasi  # noqa: E402
import sop_pdf  # noqa: E402

AE = SERVICE.parent
if (SERVICE / "asisten" / "docs").is_dir():
    # Susunan repo Bananettes-AE: dokumen di asisten/, PDF SOP owner di eksperimen/rag-bge-m3/doc.
    DOCS = SERVICE / "asisten" / "docs"
    EVAL = SERVICE / "asisten" / "evaluasi"
    SOP_PDF = SERVICE / "eksperimen" / "rag-bge-m3" / "doc"
else:
    DOCS = AE / "assistant" / "docs"
    EVAL = AE / "assistant" / "evaluasi"
    SOP_PDF = AE / "assistant" / "sumber_owner"
OUT = SERVICE / "model" / "asisten.joblib"
VERSI = "asisten-v2"

# Dokumen jawaban. 05 (rute), 06 (batasan), 07 (contoh pertanyaan) dipakai lewat kode/prompt, bukan retrieval.
DOKUMEN = ["01_profil_bananettes.md", "02_produk.md", "03_panduan_aplikasi.md", "04_istilah.md", "08_sop_operasional.md"]
# Halaman aplikasi yang paling cocok untuk tiap dokumen panduan (dipakai bila intent system_guide).
RUTE_DOKUMEN = {"03_panduan_aplikasi.md": "/panduan", "04_istilah.md": "/panduan"}


def potong_dokumen() -> list[dict]:
    chunks = []
    for nama in DOKUMEN:
        teks = (DOCS / nama).read_text(encoding="utf-8")
        judul = re.search(r"^judul:\s*(.+)$", teks, re.M).group(1).strip()
        badan = teks.split("---", 2)[2] if teks.startswith("---") else teks
        for blok in re.split(r"^## ", badan, flags=re.M)[1:]:
            baris = blok.strip().splitlines()
            bagian = baris[0].strip()
            isi = [b for b in baris[1:]
                   if b.strip() and not b.startswith("Sumber:") and not b.startswith("(Untuk tim")]
            isi_teks = re.sub(r"\*\*|`", "", "\n".join(isi)).strip()
            if "PERLU KONFIRMASI" in isi_teks or not isi_teks:
                continue
            chunks.append({
                "id": f"{nama[:-3]}#{bagian}",
                "file": nama,
                "judul": judul,
                "bagian": bagian,
                "isi": isi_teks,
                "rute": RUTE_DOKUMEN.get(nama),
            })
    return chunks


def potong_sop_pdf() -> list[dict]:
    """PDF SOP owner -> potongan per bagian (parsing dan chunking dari RAG Puterayasa)."""
    sections = []
    for pdf in sorted(SOP_PDF.glob("SOP*.pdf")):
        sec = sop_pdf.parse_pdf(str(pdf))
        print(f"  {pdf.name}: {len(sec)} bagian")
        sections += sec
    chunks = []
    for c in sop_pdf.buat_chunks(sections + sop_pdf.PENGETAHUAN_TAMBAHAN):
        chunks.append({
            "id": f"sop:{c['dokumen']}#{c['path']}",
            "file": f"{c['dokumen']} - Bananettes.pdf",
            "judul": c["dokumen"],
            "bagian": c["path"],
            "isi": c["body"],
            "rute": None,
            "halaman": c["hal"],
        })
    return chunks


def teks_indeks(c: dict) -> str:
    """Teks yang di-embed dan dicari BM25: nama dokumen + bagian + isi."""
    return f"{c['judul']}\n{c['bagian']}\n{c['isi']}"


def teks_retrieval(c: dict) -> str:
    # Judul bagian diulang supaya kata kuncinya lebih berbobot.
    return normalisasi(f"{c['bagian']} {c['bagian']} {c['judul']} {c['isi']}")


def buat_retriever(chunks: list[dict]):
    vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)
    matriks = vec.fit_transform([teks_retrieval(c) for c in chunks])
    return vec, matriks


def buat_classifier() -> Pipeline:
    fitur = FeatureUnion([
        ("kata", TfidfVectorizer(analyzer="word", ngram_range=(1, 2), sublinear_tf=True)),
        ("karakter", TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), sublinear_tf=True)),
    ])
    return Pipeline([
        ("fitur", fitur),
        ("lr", LogisticRegression(C=10, max_iter=2000, class_weight="balanced")),
    ])


def muat_dataset_intent() -> pd.DataFrame:
    df = pd.read_csv(EVAL / "intent_dataset.csv")
    df["teks_norm"] = df["teks"].map(normalisasi)
    return df


def main() -> None:
    load_dotenv(SERVICE / ".env", override=False)
    kunci = os.getenv("GEMINI_API_KEY", "")
    if not kunci:
        sys.exit("GEMINI_API_KEY belum diisi di service/.env (dibutuhkan untuk embedding dokumen)")
    md = potong_dokumen()
    sop = potong_sop_pdf()
    chunks = md + sop
    vec, matriks = buat_retriever(chunks)
    bm25 = bangun_bm25([tokenisasi(teks_indeks(c)) for c in chunks])
    embedding = embed_dokumen([teks_indeks(c) for c in chunks], kunci)
    df = muat_dataset_intent()
    clf = buat_classifier().fit(df["teks_norm"], df["intent"])
    rute = json.loads((DOCS / "rute_aplikasi.json").read_text(encoding="utf-8"))["routes"]

    joblib.dump({
        "versi": VERSI,
        "dibuat": datetime.now().isoformat(timespec="seconds"),
        "chunks": chunks,
        "retriever": vec,
        "matriks": matriks,
        "bm25": bm25,
        "embedding": embedding,
        "embed_model": model_embedding(),
        "embed_dim": EMBED_DIM,
        "intent": clf,
        "rute": rute,
        "jumlah_data_intent": df["intent"].value_counts().to_dict(),
    }, OUT)
    print(f"Tersimpan: {OUT}")
    print(f"Potongan dokumen: {len(chunks)} ({len(md)} dari {len(DOKUMEN)} markdown, {len(sop)} dari PDF SOP)")
    print(f"Embedding: {embedding.shape} ({model_embedding()})")
    print(f"Data intent: {len(df)} kalimat -> {df['intent'].value_counts().to_dict()}")
    print(f"Rute: {[r['route'] for r in rute]}")


if __name__ == "__main__":
    main()
