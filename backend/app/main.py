"""Composition root — aplikasi FastAPI.

Berkas ini hanya merangkai: konfigurasi, middleware, router, dan siklus
hidup. Tidak ada logika bisnis di sini.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.infrastructure.config.settings import get_settings
from app.interface.http.dependencies import get_container
from app.interface.http.routers import faq, health, umpan_balik
from app.interface.http.security import (
    MiddlewareBatasLaju,
    MiddlewareBatasUkuran,
    MiddlewareHeaderKeamanan,
)

LOGGER = logging.getLogger(__name__)


def _configure_logging(level: str) -> None:
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Muat model saat start, lepas sumber daya saat stop."""
    settings = get_settings()
    _configure_logging(settings.log_level)
    container = get_container()
    try:
        container.warm_up()
        LOGGER.info("Model siap melayani %d intent.", len(container.classifier.labels))
    except Exception as exc:  # model hilang bukan alasan mematikan API
        LOGGER.error("Model gagal dimuat: %s — /health akan melaporkan degraded.", exc)
    yield
    LOGGER.info("Layanan dihentikan.")


def _pasang_penangan_galat(app: FastAPI) -> None:
    """Seragamkan bentuk galat dan jangan pernah bocorkan jejak tumpukan.

    Bawaannya, FastAPI mengembalikan 422 dengan struktur nested yang panjang
    untuk galat validasi, dan 500 tanpa badan sama sekali saat ada pengecualian
    tak tertangani. Keduanya menyulitkan klien dan yang kedua bisa memancing
    spekulasi. Di sini:
      * galat validasi → 422 ringkas berisi nama bidang + pesan;
      * galat tak tertangani → 500 dengan pesan umum, sedangkan detail aslinya
        hanya masuk log server.
    """

    @app.exception_handler(RequestValidationError)
    async def _validasi(request: Request, exc: RequestValidationError) -> JSONResponse:
        rincian = [
            {
                "field": ".".join(str(bagian) for bagian in galat.get("loc", ()) if bagian != "body"),
                "pesan": galat.get("msg", "tidak valid"),
            }
            for galat in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={"detail": "Data yang dikirim tidak sesuai.", "kesalahan": rincian},
        )

    @app.exception_handler(Exception)
    async def _tak_tertangani(request: Request, exc: Exception) -> JSONResponse:
        # `exc_info=True` menulis jejak tumpukan ke LOG SERVER, bukan ke klien.
        LOGGER.exception("Galat tak tertangani pada %s %s", request.method, request.url.path)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "detail": (
                    "Terjadi kesalahan di server. Silakan coba lagi; bila terus "
                    "berulang, laporkan ke petugas."
                )
            },
        )


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "API FAQ interaktif pendampingan awal proses peradilan. "
            "Klasifikasi intent memakai TF-IDF + Random Forest."
        ),
        lifespan=lifespan,
        docs_url="/docs",
        redoc_url="/redoc",
    )

    # Urutan middleware penting: yang ditambahkan TERAKHIR berjalan TERLEBIH
    # DULU. Header keamanan ditambahkan terakhir supaya ia juga menghias
    # respons 429/413/500 yang dibuat middleware lain — bukan hanya respons
    # yang lolos sampai router.
    app.add_middleware(
        MiddlewareBatasLaju,
        batas_menit=settings.rate_limit_per_minute,
        batas_umpan_balik_menit=settings.rate_limit_feedback_per_minute,
    )
    app.add_middleware(
        MiddlewareBatasUkuran, maks_byte=settings.max_request_bytes
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        # Kredensial dimatikan: API ini tidak memakai cookie atau sesi, dan
        # mengizinkan kredensial sambil membuka CORS memperbesar dampak bila
        # suatu hari ada domain yang salah tulis di daftar asal.
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
    app.add_middleware(MiddlewareHeaderKeamanan)

    _pasang_penangan_galat(app)

    app.include_router(health.router)
    app.include_router(faq.router)
    app.include_router(umpan_balik.router)
    return app


app = create_app()
