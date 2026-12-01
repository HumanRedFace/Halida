"""Tes normalisasi ragam masyarakat: singkatan, ragam lisan, dan salah ketik.

Yang diuji adalah perilaku yang diminta pengguna secara langsung:
  * "Hi" harus dikenali
  * "sya" harus menjadi "saya", "kmu" menjadi "kamu"
  * typo "aaya" harus menjadi "saya"
  * singkatan "gmn" harus menjadi "bagaimana"

Tes ini murni domain: tanpa model, tanpa berkas, tanpa jaringan.
"""

from __future__ import annotations

import pytest

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer


@pytest.fixture()
def normalizer() -> TextNormalizer:
    return TextNormalizer()


# --------------------------------------------------------------- kata ganti
@pytest.mark.parametrize(
    ("masukan", "diharapkan"),
    [
        ("sya", "saya"),
        ("sy", "saya"),
        ("gw", "saya"),
        ("ak", "aku"),
        ("kmu", "kamu"),
        ("km", "kamu"),
        ("lu", "kamu"),
        ("aq", "aku"),
    ],
)
def test_kata_ganti_disingkat(normalizer: TextNormalizer, masukan: str, diharapkan: str) -> None:
    assert normalizer.normalize(masukan) == diharapkan


# ------------------------------------------------------------ kata tanya
@pytest.mark.parametrize(
    ("masukan", "diharapkan"),
    [
        ("gmn", "bagaimana"),
        ("gimana", "bagaimana"),
        ("bgmn", "bagaimana"),
        ("gmna", "bagaimana"),
        ("brp", "berapa"),
        ("knp", "kenapa"),
        ("klo", "kalau"),
        ("karna", "karena"),
    ],
)
def test_kata_tanya_disingkat(normalizer: TextNormalizer, masukan: str, diharapkan: str) -> None:
    assert normalizer.normalize(masukan) == diharapkan


# --------------------------------------------------------------- negasi
@pytest.mark.parametrize(
    ("masukan", "diharapkan"),
    [
        ("ga", "tidak"),
        ("gak", "tidak"),
        ("nggak", "tidak"),
        ("tdk", "tidak"),
        ("gabisa", "tidak bisa"),
    ],
)
def test_negasi_tidak_baku(normalizer: TextNormalizer, masukan: str, diharapkan: str) -> None:
    assert normalizer.normalize(masukan) == diharapkan


# ------------------------------------------------------------------ typo
@pytest.mark.parametrize(
    ("masukan", "diharapkan"),
    [
        ("aaya", "saya"),          # huruf berlebih — diminta langsung oleh pengguna
        ("syrat", "syarat"),       # huruf hilang
        ("gugatn", "gugatan"),
        ("pengadila", "pengadilan"),
        ("bagaimna", "bagaimana"),
        ("brapa", "berapa"),
        ("aap", "apa"),
    ],
)
def test_typo_diperbaiki(normalizer: TextNormalizer, masukan: str, diharapkan: str) -> None:
    assert normalizer.normalize(masukan) == diharapkan


def test_aaya_lewat_fuzzy_tanpa_kamus_khusus() -> None:
    """Tanpa entri kamus khusus, "aaya" tetap harus menjadi "saya" lewat pola."""
    kustom = TextNormalizer(NormalizationConfig())
    assert kustom.normalize("aaya") == "saya"


# ----------------------------------------------------- kalimat utuh pengguna
def test_kalimat_perceraian_sehari_hari(normalizer: TextNormalizer) -> None:
    """Kalimat contoh langsung dari permintaan pengguna."""
    hasil = normalizer.normalize("Hi, saya mau cerai bagaimana prosesnya")
    assert "perceraian" in hasil
    assert "bagaimana" in hasil


def test_kalimat_singkatan_berat(normalizer: TextNormalizer) -> None:
    hasil = normalizer.normalize("kmu tau biaya sidang brp ga")
    assert "kamu" in hasil
    assert "berapa" in hasil
    assert "tidak" in hasil


def test_sapaan_dan_partikel_dibuang(normalizer: TextNormalizer) -> None:
    assert normalizer.normalize("mau tanya dong soal nafkah sih") == "mau tanya soal nafkah"


def test_kata_baku_tidak_dirusak(normalizer: TextNormalizer) -> None:
    """Pemampatan huruf kembar tidak boleh merusak kata yang memang benar."""
    assert "keadaan" in normalizer.normalize("keadaan gugatan saya")
    assert "maaf" in normalizer.normalize("maaf pak saya mau tanya")
    # Regresi: akhiran "-lah" pernah dipotong sehingga "setelah" menjadi "sete".
    assert "setelah" in normalizer.normalize("setelah gugatan didaftarkan")


def test_kosakata_fuzzy_aktif_bila_diberi() -> None:
    """Koreksi fuzzy hanya bekerja bila kosakata diberikan — bukan efek samping."""
    tanpa = TextNormalizer(NormalizationConfig())
    dengan = TextNormalizer(
        NormalizationConfig(fuzzy_vocabulary=frozenset({"pengadilan", "perkara"}))
    )
    # "pengadlian" = huruf tertukar (1 suntingan) -> boleh dikoreksi
    assert tanpa.normalize("pengadlian") != "pengadilan"
    assert dengan.normalize("pengadlian") == "pengadilan"


def test_fuzzy_tidak_mengoreksi_bila_terlalu_jauh() -> None:
    """Koreksi hanya untuk selisih satu suntingan; jangan menebak berlebihan.

    "pengadlaan" berbeda DUA suntingan dari "pengadilan" (huruf i menjadi a,
    dan satu huruf a berlebih). Mengoreksinya berarti menebak, dan tebakan
    seperti itu bisa mengubah makna pertanyaan.
    """
    dengan = TextNormalizer(
        NormalizationConfig(fuzzy_vocabulary=frozenset({"pengadilan"}))
    )
    assert dengan.normalize("pengadlaan") == "pengadlaan"


def test_teks_kosong_aman(normalizer: TextNormalizer) -> None:
    assert normalizer.normalize("") == ""
    assert normalizer.normalize("   ") == ""


def test_gibberish_tidak_menjadi_kosong_total(normalizer: TextNormalizer) -> None:
    """Kata tak dikenal tetap dipertahankan agar use case bisa memberi saran topik.

    Kalau semua token dibuang, pertanyaan panjang akan tampak "terlalu pendek"
    dan pengguna mendapat galat validasi padahal ia mengetik dengan benar.
    """
    hasil = normalizer.normalize("asdkjhasd qwerty")
    assert hasil != ""
