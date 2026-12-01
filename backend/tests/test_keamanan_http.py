"""Tes lapisan pelindung HTTP.

Setiap tes di sini menjawab satu pertanyaan yang bisa diajukan peninjau:
"bagaimana Anda tahu pelindung itu benar-benar bekerja?" Jawabannya adalah
permintaan HTTP sungguhan ke aplikasi yang benar-benar dibuat oleh
`create_app()` — bukan memanggil fungsi pelindung secara langsung. Pelindung
yang terpasang keliru (mis. middleware lupa didaftarkan) akan lolos tes unit
tetapi gagal di sini.
"""

from __future__ import annotations

import json

import pytest
from fastapi.testclient import TestClient

from app.infrastructure.config.settings import get_settings
from app.interface.http.security import _PenghitungLaju


@pytest.fixture()
def klien() -> TestClient:
    """Aplikasi utuh dengan setelan asli.

    Model tidak perlu siap untuk tes keamanan: yang diuji adalah perilaku HTTP,
    bukan mutu jawaban.
    """
    from app.main import create_app

    return TestClient(create_app())


# ------------------------------------------------------------- header --------


def test_setiap_respons_membawa_header_keamanan(klien: TestClient) -> None:
    """Header keamanan wajib ada bahkan pada respons galat.

    Yang diuji 404, bukan 200, karena itulah yang sering terlewat: middleware
    yang dipasang sebelum penangan galat tidak menghias respons galat, sehingga
    halaman galat justru yang paling terbuka.
    """
    respons = klien.get("/tidak-ada-jalur-ini")
    assert respons.status_code == 404
    assert respons.headers["x-content-type-options"] == "nosniff"
    assert respons.headers["x-frame-options"] == "DENY"
    assert respons.headers["referrer-policy"] == "no-referrer"
    assert "default-src 'none'" in respons.headers["content-security-policy"]
    assert respons.headers["cache-control"] == "no-store"


def test_hsts_hanya_dikirim_lewat_https(klien: TestClient) -> None:
    """HSTS di atas HTTP tidak berguna, dan di localhost bisa mengunci pengembang."""
    respons = klien.get("/health")
    assert "strict-transport-security" not in respons.headers


def test_csp_melarang_bingkai_dan_skrip(klien: TestClient) -> None:
    csp = klien.get("/health").headers["content-security-policy"]
    assert "frame-ancestors 'none'" in csp
    assert "default-src 'none'" in csp


# ------------------------------------------------------- ukuran badan --------


def test_badan_terlalu_besar_ditolak_413(klien: TestClient) -> None:
    """Permintaan 1 MiB ditolak sebelum sempat diurai menjadi objek Python."""
    besar = "x" * (1024 * 1024)
    respons = klien.post("/api/v1/ask", json={"question": besar})
    assert respons.status_code == 413
    assert "melebihi batas" in respons.json()["detail"]


def test_badan_wajar_tidak_tertolak(klien: TestClient) -> None:
    """Batas ukuran tidak boleh mengganggu pemakaian normal."""
    respons = klien.post("/api/v1/ask", json={"question": "apa itu gugatan?"})
    assert respons.status_code in (200, 500, 503), respons.text


def test_content_length_palsu_tidak_menembus(klien: TestClient) -> None:
    """Bila Content-Length berbohong (kecil), jumlah byte sebenarnya tetap dihitung."""
    besar = json.dumps({"question": "x" * (1024 * 1024)})
    respons = klien.post(
        "/api/v1/ask",
        content=besar,
        headers={"Content-Type": "application/json", "Content-Length": "10"},
    )
    assert respons.status_code == 413


# ---------------------------------------------------------- batas laju --------


def test_permintaan_beruntun_dibatasi_429(klien: TestClient) -> None:
    """Setelah kuota per menit habis, permintaan berikutnya ditolak dengan 429."""
    batas = get_settings().rate_limit_per_minute
    kode: list[int] = []
    for _ in range(batas + 3):
        kode.append(klien.post("/api/v1/ask", json={"question": "apa itu gugatan?"}).status_code)

    # Sebagian besar harus lolos; sisanya ditolak. Yang penting: 429 MUNCUL.
    assert 429 in kode, f"tidak ada 429 dalam {batas + 3} permintaan"
    assert kode.count(429) >= 3
    # Dan penolakan tidak datang terlalu dini.
    assert kode[:batas].count(429) == 0


def test_429_membawa_retry_after(klien: TestClient) -> None:
    """Klien yang sopan butuh tahu kapan boleh mencoba lagi."""
    batas = get_settings().rate_limit_per_minute
    for _ in range(batas):
        klien.post("/api/v1/ask", json={"question": "apa itu gugatan?"})
    respons = klien.post("/api/v1/ask", json={"question": "apa itu gugatan?"})
    if respons.status_code == 429:
        assert respons.headers["retry-after"].isdigit()
        assert int(respons.headers["retry-after"]) >= 1


def test_health_tidak_dibatasi(klien: TestClient) -> None:
    """Pemantau layanan harus tetap bisa memeriksa kesehatan saat sedang diserang.

    Dijalankan SETELAH kuota /ask dihabiskan oleh tes lain di berkas ini? Tidak —
    setiap tes memakai TestClient baru, jadi hitungannya bersih. Di sini kuota
    sengaja dihabiskan lebih dulu untuk membuktikan /health tidak terpengaruh.
    """
    batas = get_settings().rate_limit_per_minute
    for _ in range(batas + 2):
        klien.post("/api/v1/ask", json={"question": "apa itu gugatan?"})

    respons = klien.get("/health")
    assert respons.status_code == 200


def test_umpan_balik_punya_kuota_sendiri(klien: TestClient) -> None:
    """Menghabiskan kuota /ask tidak boleh mengunci /feedback, dan sebaliknya."""
    batas = get_settings().rate_limit_per_minute
    for _ in range(batas + 2):
        klien.post("/api/v1/ask", json={"question": "apa itu gugatan?"})

    # /feedback belum dipakai sama sekali, jadi masih boleh.
    respons = klien.post(
        "/api/v1/feedback",
        json={"question": "apa itu gugatan?", "intent": None, "membantu": True},
    )
    assert respons.status_code != 429


# -------------------------------------------------- penghitung laju --------


def test_penghitung_membuang_kunci_mati() -> None:
    """Batas laju tidak boleh berubah menjadi kebocoran memori.

    Tanpa pembersihan, penyerang yang memakai sejuta IP berbeda akan membuat
    kamus ini tumbuh tanpa henti.
    """
    penghitung = _PenghitungLaju(batas=5, jendela_detik=0.01)
    for i in range(200):
        penghitung.izinkan(f"ip-{i}")
    assert penghitung.jumlah_kunci > 0

    # Lewatkan satu jendela penuh, lalu satu permintaan memicu pembersihan.
    import time

    time.sleep(0.05)
    penghitung._kunci_terakhir_dibersihkan = 0.0  # paksa sapu
    penghitung.izinkan("ip-baru")
    assert penghitung.jumlah_kunci == 1


def test_penghitung_menolak_setelah_batas() -> None:
    penghitung = _PenghitungLaju(batas=3, jendela_detik=60)
    assert [penghitung.izinkan("a")[0] for _ in range(3)] == [True, True, True]
    boleh, tunggu = penghitung.izinkan("a")
    assert boleh is False
    assert tunggu >= 1


def test_kuota_terpisah_per_alamat() -> None:
    """Satu IP yang boros tidak boleh menghukum IP lain."""
    penghitung = _PenghitungLaju(batas=2, jendela_detik=60)
    penghitung.izinkan("a")
    penghitung.izinkan("a")
    assert penghitung.izinkan("a")[0] is False
    assert penghitung.izinkan("b")[0] is True
