"""Uji API — arahan kantor benar-benar sampai ke klien lewat HTTP.

Kenapa berkas ini terpisah dari test_kantor_dan_arahan.py
--------------------------------------------------------
Uji domain membuktikan aturannya benar. Tetapi aturan yang benar tidak berarti
apa pun bila tidak sampai ke pengguna: pada versi pertama, `arahan_kantor` sudah
ada di entity dan DTO, tetapi router menyusun respons per-field dan melewatkannya.
Akibatnya `is_fallback` naik ke nilai 1.000 sementara kartu alamat tidak pernah
muncul — persis kegagalan yang tidak terlihat dari uji domain.

Karena itu berkas ini memakai TestClient sungguhan dan memeriksa JSON yang
dikirim, bukan objek Python di dalam proses.
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture(scope="module")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


def _tanya(client: TestClient, pertanyaan: str) -> dict:
    respons = client.post("/api/v1/ask", json={"question": pertanyaan})
    assert respons.status_code == 200, respons.text
    return respons.json()


# ------------------------------------------------------- permintaan langsung


@pytest.mark.parametrize(
    ("pertanyaan", "alasan"),
    [
        ("alamat kantor pengadilan", "lokasi"),
        ("pengadlaan balikpapan alamatnya dimana", "lokasi"),
        ("saya mau datang langsung ke pengadilan", "lokasi"),
        ("jam layanan pengadilan buka sampai jam berapa", "jam"),
    ],
)
def test_pertanyaan_kantor_membawa_arahan_lengkap(
    client: TestClient, pertanyaan: str, alasan: str
) -> None:
    """Pertanyaan lokasi/jam harus mendapat kartu kantor yang dapat dipakai."""
    data = _tanya(client, pertanyaan)
    arahan = data["arahan_kantor"]
    assert arahan is not None, f"arahan_kantor tidak terkirim untuk: {pertanyaan}"
    assert arahan["alasan"] == alasan

    kantor = arahan["kantor"]
    assert kantor["nama"]
    assert "Sudirman" in kantor["alamat"]
    # Tautan harus siap pakai: klien tidak menyusun URL sendiri.
    assert kantor["tautan_rute"].startswith("https://www.google.com/maps/dir/?")
    assert "destination=" in kantor["tautan_rute"]
    assert kantor["koordinat"]
    # Foto harus ada di jawaban; tanpa itu kartu kehilangan penanda visual.
    assert kantor["foto"], "kolom foto kosong pada arahan kantor"


def test_jam_tidak_dikarang_saat_data_kosong(client: TestClient) -> None:
    data = _tanya(client, "jam layanan pengadilan buka sampai jam berapa")
    teks = data["answer"]
    assert "belum tercatat" in teks
    # Tidak boleh ada jam yang tampak resmi.
    assert "08.00" not in teks and "16.00" not in teks


def test_pertanyaan_hukum_tidak_dijawab_peta(client: TestClient) -> None:
    """"ke pengadilan mana?" adalah pertanyaan hukum, bukan permintaan alamat.

    Jawabannya ada di topik perceraian (agama vs negeri). Mengirim peta di sini
    berarti salah topik — kesalahan yang ditemukan lewat tes, bukan lewat dugaan.
    """
    data = _tanya(client, "Saya mau mengajukan gugatan cerai, ke pengadilan mana?")
    assert data["arahan_kantor"] is None
    assert data["intent"] in {"perceraian", "talak_cerai"}


# ------------------------------------------------------------- penolakan


def test_penolakan_di_luar_wilayah_membawa_arahan(client: TestClient) -> None:
    """Pertanyaan ngawur tetap ditolak, tetapi tidak lagi menjadi jalan buntu."""
    data = _tanya(client, "cara daftar gojek")
    assert data["is_fallback"] is True
    arahan = data["arahan_kantor"]
    assert arahan is not None
    # Sebabnya harus tepat: kantor pun tidak dapat menjawab urusan ini, jadi
    # jangan menjanjikan bantuan petugas.
    assert arahan["alasan"] == "di luar wilayah"
    assert "di luar urusan peradilan" in arahan["pesan"]


@pytest.mark.parametrize(
    "pertanyaan", ["resep kue bolu", "berapa harga motor beat", "jadwal kereta api"]
)
def test_semua_penolakan_luar_wilayah_konsisten(client: TestClient, pertanyaan: str) -> None:
    data = _tanya(client, pertanyaan)
    assert data["is_fallback"] is True
    assert data["arahan_kantor"] is not None
    assert data["arahan_kantor"]["alasan"] == "di luar wilayah"


def test_jawaban_faq_biasa_tanpa_arahan(client: TestClient) -> None:
    """Jangan menempelkan kartu kantor pada jawaban yang sudah benar.

    Kartu yang selalu muncul akan diabaikan pengguna, sama seperti tombol yang
    selalu ada. Ia hanya berguna bila muncul saat memang dibutuhkan.
    """
    data = _tanya(client, "berapa panjar biaya perkara")
    assert data["is_fallback"] is False
    assert data["arahan_kantor"] is None
