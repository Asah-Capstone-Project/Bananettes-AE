"""Layanan AI Bananettes (AE) - FastAPI, mengikuti Kontrak API v1.4.

Jalankan lokal (dari folder ae/service):
    ..\\.venv\\Scripts\\python -m uvicorn app.main:app --reload --port 7860
Swagger: http://localhost:7860/docs
"""
from __future__ import annotations

import logging
import os
import secrets
import time
from pathlib import Path

from dotenv import load_dotenv
from fastapi import Body, Depends, FastAPI, Request, Response, Security
from fastapi.responses import RedirectResponse
from fastapi.security import APIKeyHeader

# Lokal: baca service/.env. Di Hugging Face file ini tidak ada; secret Space dipakai langsung.
# override=False: variabel yang sudah diset di sistem tidak ditimpa.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)

from . import asisten
from . import contoh_swagger as contoh
from . import forecast as fc
from .errors import AEError, pasang_handler
from .explain import buat_penjelasan
from .schemas import (ChatRequest, ChatResponse, ErrorBody, ExplanationRequest, ExplanationResponse,
                      ForecastRequest, ForecastResponse)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("ae")

ERR = {"model": ErrorBody, "description": 'Format: {"error": {"code": "...", "message": "..."}}'}

app = FastAPI(
    title="Bananettes AI Service",
    version="0.2.0",
    description=(
        "Layanan forecast, penjelasan, dan AI Assistant untuk Back-end Bananettes. "
        "Kontrak API v1.4, contract_version \"1\".\n\n"
        "**Cara mencoba di halaman ini**\n"
        "1. Klik **Authorize** (kanan atas), isi `X-API-Key` dengan nilai `AE_API_KEY`, lalu **Authorize** → **Close**.\n"
        "2. Buka endpoint, klik **Try it out**.\n"
        "3. Pilih contoh di menu **Examples** (body terisi otomatis), lalu **Execute**.\n\n"
        "Semua error memakai format `{\"error\": {\"code\": \"...\", \"message\": \"...\"}}`. "
        "Kode yang sering muncul: `UNAUTHORIZED` (401, API key salah/kosong), `INVALID_INPUT` (422, isi body tidak sesuai), "
        "`AE_NOT_CONFIGURED` (503, secret belum diset di server). "
        "Render Free tidur saat tidak dipakai; panggil `/health` dulu dan tunggu sekitar 1 menit."),
    openapi_tags=[
        {"name": "sistem", "description": "Cek layanan hidup dan versi model. Tanpa API key."},
        {"name": "forecast", "description": "Prediksi permintaan besok dan rekomendasi jumlah produksi per produk (LightGBM + rule-round-v1)."},
        {"name": "penjelasan", "description": "Kalimat penjelasan rekomendasi untuk pemilik, dibuat Gemini. Angka tidak diubah."},
        {"name": "asisten", "description": "AI Assistant: tanya jawab dari dokumen Bananettes (RAG), intent, dan guardrails."},
    ],
)
pasang_handler(app)

_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False, description="Sama dengan secret AE_API_KEY di Space dan Render")


def wajib_api_key(kunci: str | None = Security(_api_key_header)) -> None:
    benar = os.getenv("AE_API_KEY", "")
    if not benar:
        # Fail closed: tanpa secret, semua endpoint terlindungi ditolak.
        raise AEError(503, "AE_NOT_CONFIGURED", "AE_API_KEY belum diset di layanan AI")
    if not kunci or not secrets.compare_digest(kunci.encode(), benar.encode()):
        raise AEError(401, "UNAUTHORIZED", "X-API-Key tidak valid")


@app.middleware("http")
async def catat_request(request: Request, call_next):
    rid = request.headers.get("x-request-id", "-")
    mulai = time.perf_counter()
    resp = await call_next(request)
    if rid != "-":
        resp.headers["X-Request-Id"] = rid
    log.info("%s %s -> %s %.0fms request_id=%s", request.method, request.url.path,
             resp.status_code, (time.perf_counter() - mulai) * 1000, rid)
    return resp


@app.get("/", include_in_schema=False)
def beranda():
    """Alamat utama diarahkan ke dokumentasi Swagger supaya tidak kosong saat dibuka di browser."""
    return RedirectResponse(url="/docs")


@app.get("/health", tags=["sistem"], summary="Pemanasan dan cek hidup (tanpa API key)")
def health():
    return {
        "status": "ok",
        "contract_version": "1",
        "model_version": fc.versi_aktif(),
        "recommendation_rule_version": fc.RULE_VERSION,
        "assistant_version": asisten.versi(),
    }


@app.post(
    "/v1/forecast",
    response_model=ForecastResponse,
    tags=["forecast"],
    summary="Prediksi permintaan dan rekomendasi produksi (Wajib)",
    dependencies=[Depends(wajib_api_key)],
    responses={400: ERR, 401: ERR, 422: ERR, 500: ERR},
)
def post_forecast(req: ForecastRequest = Body(openapi_examples=contoh.FORECAST)) -> ForecastResponse:
    return fc.jalankan_forecast(req)


@app.post(
    "/v1/explanations",
    response_model=ExplanationResponse,
    tags=["penjelasan"],
    summary="Penjelasan rekomendasi dari Gemini, angka tidak diubah (Wajib)",
    dependencies=[Depends(wajib_api_key)],
    responses={401: ERR, 422: ERR, 429: ERR, 502: ERR, 503: ERR, 504: ERR},
)
async def post_explanations(req: ExplanationRequest = Body(openapi_examples=contoh.PENJELASAN)) -> ExplanationResponse:
    teks = await buat_penjelasan(req)
    return ExplanationResponse(explanation=teks, generator="gemini")


@app.post(
    "/v1/assistant/chat",
    response_model=ChatResponse,
    tags=["asisten"],
    summary="AI Assistant: RAG dokumen Bananettes + intent + guardrails (Tambahan)",
    description=(
        "Menjawab pertanyaan pemilik dari dokumen internal Bananettes (RAG) dan `context` dari Back-end. "
        "Pertanyaan di luar konteks ditolak sopan dengan respons 200 dan intent `other`. "
        "`navigation.route` selalu salah satu rute di daftar rute aplikasi, atau null. "
        "Header respons `X-Assistant-Guardrail` berisi jenis penolakan (untuk pemantauan)."),
    dependencies=[Depends(wajib_api_key)],
    responses={401: ERR, 422: ERR, 429: ERR, 502: ERR, 503: ERR, 504: ERR},
)
async def post_chat(response: Response, req: ChatRequest = Body(openapi_examples=contoh.CHAT)) -> ChatResponse:
    hasil = await asisten.jawab(req)
    if hasil._guardrail:
        response.headers["X-Assistant-Guardrail"] = hasil._guardrail
    return hasil
