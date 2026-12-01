"""Lapisan pelindung HTTP: batas laju, batas ukuran, dan header keamanan.

Kenapa berkas ini ada di lapisan interface
------------------------------------------
Ketiganya adalah urusan protokol HTTP, bukan urusan bisnis. Menaruhnya di
domain akan mengotori aturan bisnis dengan hal seperti `X-Forwarded-For`.
Karena itu semuanya tinggal di sini, dan `main.py` hanya memasangnya.

Ancaman yang ditangani, dan yang TIDAK ditangani
-----------------------------------------------
Ditangani:
  * Penyalahgunaan berulang (pengurasan CPU model) — batas laju per alamat IP.
  * Permintaan raksasa (memori habis) — batas ukuran badan permintaan.
  * Penyisipan skrip lewat respons yang dibuka di peramban — header CSP.
  * Clickjacking (situs lain membingkai API kita) — X-Frame-Options.
  * Kebocoran informasi lewat Referer — Referrer-Policy.
  * Penebakan tipe berkas (sniffing) — X-Content-Type-Options.

TIDAK ditangani di sini (dan harus diselesaikan di tempat lain):
  * Autentikasi/otorisasi — API ini memang publik dan tanpa akun.
  * Enkripsi transport — itu tugas reverse proxy (TLS), bukan aplikasi.
  * Serangan DDoS bervolume besar — batas laju berbasis memori proses ini
    akan kalah; itu wilayah CDN/WAF.
  * Injeksi SQL — tidak ada basis data relasional di layanan ini.

Batas laju berbasis memori: apa konsekuensinya
----------------------------------------------
Penghitung disimpan di memori proses. Artinya:
  * Bila layanan dijalankan sebagai beberapa proses/instance, setiap proses
    punya hitungan sendiri, sehingga batas efektif menjadi N kali lipat.
  * Menyalakan ulang layanan menghapus semua hitungan.
Untuk satu instance di belakang satu pintu masuk, ini memadai dan tidak
menambah ketergantungan (Redis). Bila nanti dijalankan banyak instance,
ganti `_PenghitungLaju` dengan adapter berbasis penyimpanan bersama —
antarmukanya sudah dipisahkan agar penggantian itu tidak menyentuh router.
"""

from __future__ import annotations

import threading
import time
from collections import deque
from dataclasses import dataclass, field

from fastapi import Request, status
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.responses import Response


# --------------------------------------------------------------------- laju ----


@dataclass
class _Jendela:
    """Stempel waktu permintaan terakhir untuk satu kunci (mis. satu IP)."""

    jejak: deque[float] = field(default_factory=deque)

    def bersihkan(self, sekarang: float, jendela_detik: float) -> None:
        batas = sekarang - jendela_detik
        while self.jejak and self.jejak[0] <= batas:
            self.jejak.popleft()

    def hitung(self, sekarang: float, jendela_detik: float) -> int:
        self.bersihkan(sekarang, jendela_detik)
        return len(self.jejak)


class _PenghitungLaju:
    """Jendela bergeser (sliding window) per kunci, disimpan di memori.

    Kenapa jendela bergeser, bukan ember token? Karena jendela bergeser tidak
    punya "sisa jatah" yang bisa dipakai sekaligus di detik pergantian. Dengan
    ember token, penyerang bisa mengirim 2x batas tepat di sekitar pergantian
    jendela. Jendela bergeser lebih mahal sedikit (menyimpan stempel waktu),
    tetapi hasilnya lebih jujur.

    Kenapa ada pembersihan periodik? Tanpa itu, satu penyerang yang memakai
    sejuta alamat IP berbeda akan menumbuhkan kamus ini tanpa batas — batas
    laju berubah menjadi kebocoran memori.
    """

    def __init__(self, batas: int, jendela_detik: float, maks_kunci: int = 10_000) -> None:
        self._batas = batas
        self._jendela = jendela_detik
        self._maks_kunci = maks_kunci
        self._kunci: dict[str, _Jendela] = {}
        self._kunci_terakhir_dibersihkan = 0.0
        self._pengunci = threading.Lock()

    def izinkan(self, kunci: str) -> tuple[bool, int]:
        """Catat satu permintaan.

        Kembalian: (boleh_lanjut, sisa_detik_untuk_menunggu).
        """
        sekarang = time.monotonic()
        with self._pengunci:
            self._bersihkan_berkala(sekarang)
            if kunci not in self._kunci:
                if len(self._kunci) >= self._maks_kunci:
                    # Tabel penuh: buang kunci yang paling lama tidak aktif.
                    # Ini bukan pembatasan sempurna, tetapi mencegah memori
                    # tumbuh tanpa batas saat diserang dari banyak IP.
                    self._buang_tertua()
                self._kunci[kunci] = _Jendela()

            jendela = self._kunci[kunci]
            terpakai = jendela.hitung(sekarang, self._jendela)
            if terpakai >= self._batas:
                tunggu = max(1, int(self._jendela - (sekarang - jendela.jejak[0])) + 1)
                return False, tunggu
            jendela.jejak.append(sekarang)
            return True, 0

    def _bersihkan_berkala(self, sekarang: float) -> None:
        """Sapu kunci yang sudah tidak punya jejak aktif, paling sering 60 detik."""
        if sekarang - self._kunci_terakhir_dibersihkan < 60:
            return
        self._kunci_terakhir_dibersihkan = sekarang
        mati = [
            kunci
            for kunci, jendela in self._kunci.items()
            if jendela.hitung(sekarang, self._jendela) == 0
        ]
        for kunci in mati:
            del self._kunci[kunci]

    def _buang_tertua(self) -> None:
        if not self._kunci:
            return
        tertua = min(self._kunci, key=lambda k: self._kunci[k].jejak[-1] if self._kunci[k].jejak else 0.0)
        del self._kunci[tertua]

    @property
    def jumlah_kunci(self) -> int:
        """Dipakai pengujian untuk membuktikan pembersihan benar-benar berjalan."""
        return len(self._kunci)


# ------------------------------------------------------------------ header ----


def _asal_klien(request: Request) -> str:
    """Alamat IP klien, tanpa mempercayai header yang bisa dipalsukan.

    `X-Forwarded-For` TIDAK dipakai secara default. Alasannya: header itu
    dikirim oleh klien dan bisa diisi apa saja, sehingga penyerang dapat
    memalsukan IP baru setiap permintaan dan batas laju menjadi tidak berarti.
    Bila layanan ini nanti berada di belakang reverse proxy tepercaya, proxy
    itulah yang harus mengisi `request.client.host` (mis. uvicorn
    `--proxy-headers --forwarded-allow-ips`), bukan aplikasi yang membaca
    header mentah.
    """
    if request.client and request.client.host:
        return request.client.host
    return "tidak-diketahui"


def _header_keamanan(sudah_https: bool) -> dict[str, str]:
    """Header yang dipasang pada setiap respons.

    `Content-Security-Policy: default-src 'none'` sengaja seketat itu karena
    layanan ini hanya mengembalikan JSON: tidak ada gambar, skrip, atau bingkai
    yang perlu dimuat. Bila suatu hari API ini juga menyajikan halaman HTML,
    kebijakan untuk jalur itu harus dilonggarkan secara terpisah — jangan
    melemahkan kebijakan global hanya karena satu jalur butuh pengecualian.
    """
    header = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "Referrer-Policy": "no-referrer",
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
        "Permissions-Policy": "geolocation=(), microphone=(), camera=(), payment=()",
        # Pertanyaan warga bisa memuat detail pribadi; jangan sampai tersimpan
        # di cache peramban atau cache perantara.
        "Cache-Control": "no-store",
        "Cross-Origin-Resource-Policy": "same-site",
    }
    if sudah_https:
        # Hanya dikirim lewat HTTPS: mengirim HSTS di atas HTTP tidak berguna dan
        # pada localhost justru bisa mengunci pengembang ke https.
        header["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return header


def _sudah_https(request: Request) -> bool:
    """Deteksi HTTPS dari skema URL setelah proxy menormalkannya."""
    return request.url.scheme == "https"


# -------------------------------------------------------------- middleware ----


class MiddlewareBatasLaju(BaseHTTPMiddleware):
    """Tolak permintaan yang melebihi kuota per alamat IP.

    Kuota dipisah per jalur logika: bertanya (`/api/v1/ask`) jauh lebih mahal
    (menjalankan model) daripada membaca daftar topik, jadi keduanya tidak layak
    memakai angka yang sama. Pemisahan dilakukan lewat `_kunci_kuota`.

    `/health` sengaja tidak dibatasi: pemantau layanan harus selalu bisa
    memeriksa kesehatan, termasuk saat sedang diserang.
    """

    def __init__(
        self,
        app,
        batas_menit: int,
        batas_umpan_balik_menit: int,
        jendela_detik: float = 60.0,
    ) -> None:
        super().__init__(app)
        self._tanya = _PenghitungLaju(batas_menit, jendela_detik)
        self._umpan_balik = _PenghitungLaju(batas_umpan_balik_menit, jendela_detik)

    def _kunci_kuota(self, request: Request) -> tuple[_PenghitungLaju, str] | None:
        jalur = request.url.path
        if jalur.startswith("/api/v1/ask"):
            return self._tanya, f"tanya:{_asal_klien(request)}"
        if jalur.startswith("/api/v1/feedback"):
            return self._umpan_balik, f"umpan:{_asal_klien(request)}"
        return None

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        sasaran = self._kunci_kuota(request)
        if sasaran is not None:
            penghitung, kunci = sasaran
            boleh, tunggu = penghitung.izinkan(kunci)
            if not boleh:
                return JSONResponse(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    content={
                        "detail": (
                            "Terlalu banyak permintaan. Mohon tunggu sebentar "
                            "lalu coba lagi."
                        )
                    },
                    headers={"Retry-After": str(tunggu)},
                )
        return await call_next(request)


class MiddlewareBatasUkuran(BaseHTTPMiddleware):
    """Tolak badan permintaan yang lebih besar dari batas.

    Diperiksa dari `Content-Length` lebih dulu (murah), lalu dari jumlah byte
    yang benar-benar dibaca (jujur). Pemeriksaan kedua perlu karena
    `Content-Length` bisa berbohong atau tidak dikirim sama sekali pada
    permintaan chunked.
    """

    def __init__(self, app, maks_byte: int) -> None:
        super().__init__(app)
        self._maks = maks_byte

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        kepala = request.headers.get("content-length")
        if kepala is not None:
            try:
                if int(kepala) > self._maks:
                    return self._tolak()
            except ValueError:
                return self._tolak()

        if request.method in {"POST", "PUT", "PATCH"}:
            badan = await request.body()
            if len(badan) > self._maks:
                return self._tolak()
        return await call_next(request)

    def _tolak(self) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            content={"detail": "Ukuran permintaan melebihi batas yang diizinkan."},
        )


class MiddlewareHeaderKeamanan(BaseHTTPMiddleware):
    """Pasang header keamanan pada setiap respons, termasuk respons galat."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        response = await call_next(request)
        for nama, nilai in _header_keamanan(_sudah_https(request)).items():
            response.headers[nama] = nilai
        return response
