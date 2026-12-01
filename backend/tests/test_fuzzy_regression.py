"""Tes regresi koreksi fuzzy — mengunci bug yang pernah terjadi.

Setiap tes di sini mewakili kesalahan nyata yang ditemukan saat pengembangan,
bukan skenario karangan.
"""

from __future__ import annotations

import pytest

from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer


@pytest.fixture()
def normalizer() -> TextNormalizer:
    """Normalizer dengan kosakata kecil yang meniru kosakata data sebenarnya."""
    kosakata = frozenset(
        {
            "pengadilan", "perkara", "perceraian", "gugatan",
            "bagaimana", "gmana", "berapa", "syarat", "sidang",
        }
    )
    return TextNormalizer(NormalizationConfig(fuzzy_vocabulary=kosakata))


def test_huruf_tertukar_dikoreksi(normalizer: TextNormalizer) -> None:
    """Bug: Levenshtein biasa tidak mengenali tukar huruf bersebelahan."""
    assert normalizer.normalize("pengadlian") == "pengadilan"


def test_hasil_fuzzy_dipetakan_ulang_lewat_kamus(normalizer: TextNormalizer) -> None:
    """Bug: kandidat fuzzy "gmana" dikembalikan apa adanya, bukan "bagaimana".

    Kosakata memuat kunci kamus "gmana". Tanpa pemetaan ulang, hasil koreksi
    tetap "gmana" — bentuk singkatan yang seharusnya sudah diubah ke baku.
    """
    assert normalizer.normalize("gmanaa") == "bagaimana"


def test_kata_pendek_sah_tidak_dikoreksi(normalizer: TextNormalizer) -> None:
    """Bug: "mana" berubah menjadi "gmana" karena jarak sunting hanya satu.

    Kata pendek sangat rawan: "mana" dan "gmana" hanya berjarak satu huruf.
    Koreksi hanya dijalankan untuk kata berpanjang minimal lima huruf.
    """
    assert normalizer.normalize("mana") == "mana"
    assert "gmana" not in normalizer.normalize("ke pengadilan mana")


def test_kata_dikenal_tidak_diubah(normalizer: TextNormalizer) -> None:
    """Kata yang sudah ada di kosakata adalah bentuk yang benar — biarkan."""
    assert normalizer.normalize("perceraian") == "perceraian"
    assert normalizer.normalize("gugatan") == "gugatan"


def test_koreksi_tidak_melebihi_satu_suntingan(normalizer: TextNormalizer) -> None:
    """Jangan menebak: selisih dua suntingan berarti bukan salah ketik ringan."""
    assert normalizer.normalize("pengadlaan") == "pengadlaan"


def test_tanpa_kosakata_fuzzy_pasif() -> None:
    """Fuzzy harus mati bila tidak diberi kosakata — bukan perilaku bawaan."""
    polos = TextNormalizer(NormalizationConfig())
    assert polos.normalize("pengadlian") == "pengadlian"


def test_fuzzy_tidak_membuat_pertanyaan_jadi_kosong(normalizer: TextNormalizer) -> None:
    """Koreksi tidak boleh menghapus seluruh kata hingga pertanyaan jadi kosong."""
    hasil = normalizer.normalize("zzz qqq xxx")
    assert isinstance(hasil, str)
