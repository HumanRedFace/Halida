"""Uji determinisme normalisasi dan pelatihan.

MENGAPA BERKAS INI ADA
    Pernah terjadi: akurasi Random Forest pada held-out paraphrase dilaporkan
    0,9444 pada satu run dan 0,9722 pada run lain, padahal data, hyperparameter,
    dan random_state seluruhnya identik. Penyebabnya bukan model, melainkan
    `_fuzzy_correct` di TextNormalizer: kandidat koreksi typo dipilih dari
    `frozenset`, dan bila ada beberapa kandidat berjarak sama, yang terpilih
    adalah yang pertama ditemui dalam iterasi. Urutan iterasi frozenset
    bergantung pada hash string, dan Python mengacak hash string per proses.

    Akibatnya angka yang dilaporkan di dokumen akademik bisa berubah sendiri
    hanya karena prosesnya dijalankan ulang. Uji di berkas ini mengunci sifat
    deterministik itu.

CATATAN
    Uji `test_hashseed_berbeda_memberi_hasil_sama` menjalankan proses terpisah
    dengan PYTHONHASHSEED berbeda. Ini satu-satunya cara menguji klaim tersebut
    dengan jujur, karena dalam satu proses hash tidak berubah.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.domain.services.text_normalizer import (  # noqa: E402
    NormalizationConfig,
    TextNormalizer,
)

KOSAKATA = frozenset(
    {"cerai", "perceraian", "gugatan", "syarat", "biaya", "warisan", "banding"}
)


def _normalizer() -> TextNormalizer:
    return TextNormalizer(NormalizationConfig(fuzzy_vocabulary=KOSAKATA))


class TestKoreksiTypoDeterministik:
    def test_kandidat_berjarak_sama_dipilih_konsisten(self) -> None:
        """Token "cerai" yang diketik "cerax" punya beberapa kandidat berjarak 1.

        Tanpa pengurutan, kandidat yang terpilih bergantung pada urutan
        frozenset — berbeda antar-proses.
        """
        normalizer = _normalizer()
        hasil = {normalizer.normalize("cerax") for _ in range(50)}
        assert len(hasil) == 1, f"normalisasi tidak stabil: {hasil}"

    def test_koreksi_mengarah_ke_kata_dalam_kosakata(self) -> None:
        normalizer = _normalizer()
        hasil = normalizer.normalize("percerain")
        assert "perceraian" in hasil

    def test_kata_yang_sudah_benar_tidak_diubah(self) -> None:
        normalizer = _normalizer()
        assert normalizer.normalize("biaya") == normalizer.normalize("biaya")
        assert "biaya" in normalizer.normalize("berapa biaya perkara")

    def test_hasil_sama_untuk_seratus_pengulangan(self) -> None:
        normalizer = _normalizer()
        kalimat = "sya mau cri, prosedurnya gmn dan biyaya perceraian"
        pertama = normalizer.normalize(kalimat)
        for _ in range(100):
            assert normalizer.normalize(kalimat) == pertama


class TestHashseedLintasProses:
    """Klaim determinisme lintas-proses: harus diuji di proses terpisah."""

    @pytest.mark.parametrize("seed", ["0", "1", "424242"])
    def test_hashseed_berbeda_memberi_norm_sama(self, seed: str) -> None:
        kode = (
            "import sys; sys.path.insert(0, '.');"
            "from app.domain.services.text_normalizer import "
            "NormalizationConfig, TextNormalizer;"
            "k=frozenset({'cerai','perceraian','gugatan','syarat','biaya','warisan'});"
            "n=TextNormalizer(NormalizationConfig(fuzzy_vocabulary=k));"
            "print(n.normalize('sya mau cri, prosedurnya gmn'))"
        )
        env = {**os.environ, "PYTHONHASHSEED": seed}
        keluaran = subprocess.run(
            [sys.executable, "-c", kode],
            cwd=BACKEND_ROOT,
            capture_output=True,
            text=True,
            env=env,
            timeout=120,
        )
        assert keluaran.returncode == 0, keluaran.stderr
        # Nilai acuan: run dengan PYTHONHASHSEED bebas di proses uji ini.
        acuan = TextNormalizer(
            NormalizationConfig(fuzzy_vocabulary=KOSAKATA)
        ).normalize("sya mau cri, prosedurnya gmn")
        assert keluaran.stdout.strip() == acuan
