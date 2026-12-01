"""Uji domain — kantor dan arahan datang langsung.

Yang dijaga berkas ini
---------------------
Tiga hal, dan ketiganya pernah salah pada versi pertama implementasi:

  1. Tautan rute harus menunjuk TITIK BANGUNAN, bukan titik kamera dari EXIF.
     Titik kamera bisa berada di seberang jalan; mengarahkan pengemudi ke sana
     membuat warga berhenti di tempat yang salah.
  2. Kalimat arahan tidak boleh mengarang jam layanan. Jam yang salah membuat
     warga datang ke kantor yang sudah tutup.
  3. Pertanyaan yang menyebut kata lokasi tetapi sebenarnya pertanyaan HUKUM
     ("gugatan cerai, ke pengadilan mana?") tidak boleh dijawab dengan peta.
     Ini bukan kasus karangan: tes API menemukannya setelah implementasi jalan.

Modul ini murni, sehingga dapat diuji tanpa server, tanpa model, tanpa berkas.
"""

from __future__ import annotations

import pytest

from app.domain.office import Kantor
from app.domain.services.office_guidance import (
    JenisPertanyaanKantor,
    kenali,
    pesan_jam,
    pesan_lokasi,
    pesan_penolakan,
)

# Nilai yang sama dengan data/kantor.json. Ditulis ulang di sini dengan sengaja:
# bila koordinat di data berubah, tes ini harus ikut ditinjau — bukan diam-diam
# mengikuti nilai baru yang mungkin salah.
LINTANG_BANGUNAN = -1.2757793
BUJUR_BANGUNAN = 116.8653521

# Titik kamera menurut EXIF foto. Dipakai sebagai pembanding: rute TIDAK boleh
# memakai titik ini.
LINTANG_KAMERA = -(1 + 16 / 60 + 32.3 / 3600)   # 1°16'32.3"S
BUJUR_KAMERA = 116 + 51 / 60 + 55.31 / 3600    # 116°51'55.31"E


def _kantor(**ganti: object) -> Kantor:
    dasar: dict[str, object] = {
        "id": "pn-balikpapan",
        "nama": "Pengadilan Negeri Klas 1A Balikpapan",
        "jenis": "Pengadilan Negeri",
        "alamat": "Jalan Jenderal Sudirman, Damai Bahagia, Balikpapan Selatan 76113",
        "alamat_singkat": "Jl. Jenderal Sudirman, Balikpapan Selatan",
        "kota": "Balikpapan",
        "provinsi": "Kalimantan Timur",
        "lintang": LINTANG_BANGUNAN,
        "bujur": BUJUR_BANGUNAN,
        "foto": "/gambar/gedung-pengadilan-balikpapan.jpg",
        "foto_alt": "Gedung Pengadilan Negeri Klas 1A Balikpapan",
    }
    dasar.update(ganti)
    return Kantor(**dasar)  # type: ignore[arg-type]


# ---------------------------------------------------------------- tautan peta


def test_rute_menunjuk_titik_bangunan_bukan_titik_kamera() -> None:
    """Titik kamera dan titik bangunan hanya berjarak puluhan meter.

    Pada peta keduanya tampak sama, tetapi bagi pengemudi bedanya adalah
    "berhenti di pintu" versus "berhenti di seberang jalan". Karena itu kedua
    nilai diuji terus: yang benar HARUS ada, yang salah TIDAK BOLEH ada.
    """
    rute = _kantor().tautan_rute
    assert f"{LINTANG_BANGUNAN:.7f}" in rute
    assert f"{BUJUR_BANGUNAN:.7f}" in rute
    assert f"{LINTANG_KAMERA:.7f}" not in rute
    assert f"{BUJUR_KAMERA:.7f}" not in rute


def test_rute_memakai_api_google_maps_yang_sah() -> None:
    rute = _kantor().tautan_rute
    assert rute.startswith("https://www.google.com/maps/dir/?")
    assert "api=1" in rute
    assert "destination=" in rute
    # dir_action=navigate membuat ponsel langsung membuka navigasi, bukan
    # sekadar menampilkan pin yang harus diketuk sekali lagi.
    assert "dir_action=navigate" in rute


def test_tautan_telepon_none_saat_nomor_belum_terverifikasi() -> None:
    """Nomor kosong tidak boleh berubah menjadi 'tel:' yang membuka aplikasi."""
    assert _kantor().tautan_telepon is None
    assert _kantor(telepon="0542-123456").tautan_telepon == "tel:0542123456"


def test_koordinat_di_luar_rentang_ditolak() -> None:
    with pytest.raises(ValueError):
        _kantor(lintang=91.0)
    with pytest.raises(ValueError):
        _kantor(bujur=-181.0)


# ------------------------------------------------------- pesan tanpa karangan


def test_pesan_jam_tidak_mengarang_saat_data_kosong() -> None:
    """Kalimat WAJIB menyatakan jam belum tercatat, bukan menebak."""
    pesan = pesan_jam(_kantor())
    assert "belum tercatat" in pesan
    # Tidak boleh ada angka jam yang tampak resmi.
    assert "08.00" not in pesan and "16.00" not in pesan


def test_pesan_jam_memakai_data_bila_kelak_tersedia() -> None:
    pesan = pesan_jam(_kantor(jam_layanan="Senin–Jumat 08.00–16.00"))
    assert "Senin–Jumat 08.00–16.00" in pesan
    assert "belum tercatat" not in pesan


def test_pesan_penolakan_membedakan_dua_sebab() -> None:
    kantor = _kantor()
    luar = pesan_penolakan(kantor, "di luar wilayah")
    belum = pesan_penolakan(kantor, "topik belum ada")
    assert luar != belum
    # Pada urusan di luar peradilan, kantor TIDAK dijanjikan dapat menjawab.
    assert "di luar urusan peradilan" in luar
    # Pada topik yang belum ada, justru kantor yang dituju.
    assert "petugas" in belum


# ---------------------------------------------------- pengenalan niat bertanya


@pytest.mark.parametrize(
    "pertanyaan",
    [
        "alamat kantor pengadilan",
        "pengadlaan balikpapan alamatnya dimana",  # salah ketik + kata lokasi
        "saya mau datang langsung ke pengadilan",
        "pengadilan terdekat dari sini",
        "bertemu siapa kalau mau daftar gugatan",
        "cara ke kantor pengadilan",
    ],
)
def test_pertanyaan_lokasi_dikenali(pertanyaan: str) -> None:
    assert kenali(pertanyaan) is JenisPertanyaanKantor.LOKASI


@pytest.mark.parametrize(
    "pertanyaan",
    [
        "jam layanan pengadilan buka sampai jam berapa",
        "pengadilan buka jam berapa",
        "jam kerja kantor pengadilan",
    ],
)
def test_pertanyaan_jam_dikenali(pertanyaan: str) -> None:
    assert kenali(pertanyaan) is JenisPertanyaanKantor.JAM


@pytest.mark.parametrize(
    "pertanyaan",
    [
        # Bukan urusan kantor — tidak boleh dijawab dengan alamat.
        "berapa panjar biaya perkara",
        "cara daftar gojek",
        "resep kue bolu",
        # "alamat" di sini milik pihak berperkara, bukan kantor.
        "alamat tergugat harus lengkap?",
        "alamat email saya mana",
        # Pertanyaan HUKUM yang memuat kata lokasi. Inilah yang paling penting:
        # jawabannya ada di topik perceraian, bukan di peta.
        "Saya mau mengajukan gugatan cerai, ke pengadilan mana?",
    ],
)
def test_bukan_pertanyaan_kantor(pertanyaan: str) -> None:
    assert kenali(pertanyaan) is JenisPertanyaanKantor.BUKAN


def test_pesan_lokasi_menyebut_alamat_lengkap() -> None:
    pesan = pesan_lokasi(_kantor())
    assert "Jalan Jenderal Sudirman" in pesan
    assert "Balikpapan" in pesan
