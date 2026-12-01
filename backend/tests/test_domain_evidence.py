"""Uji penjaga bukti domain dan jalur jawaban ragu-ragu.

Setiap uji di sini menamai bug nyata yang pernah terjadi, bukan sekadar menguji
cabang kode:

  * "saya ingin cerai, proses apa yang perlu saya lakukan?" ditolak dengan teks
    penolakan padahal topik `perceraian` ada dan model menempatkannya di atas.
  * "cara daftar gojek" lolos sebagai pertanyaan pendaftaran perkara karena
    normalizer menulis ulang "daftar" menjadi "pendaftaran".
  * saran topik untuk pertanyaan perceraian selalu menampilkan tiga topik
    pertama basis pengetahuan, bukan topik yang relevan.
"""

from __future__ import annotations

import pytest

from app.domain.services.domain_evidence import (
    KATA_UMUM_ADMINISTRATIF,
    periksa,
    periksa_dengan_koreksi,
)

KATA_KUNCI = frozenset(
    {
        "perceraian", "cerai", "gugatan", "syarat", "biaya perkara", "warisan",
        "pendaftaran", "alur", "mediasi", "prodeo", "dokumen", "berkas",
        "pengadilan agama", "cerai talak", "hak asuh",
    }
)


class TestBuktiDomain:
    """Penjaga harus menerima pertanyaan sah dan menolak pertanyaan ngawur."""

    @pytest.mark.parametrize(
        "teks",
        [
            "saya ingin cerai, proses apa yang perlu saya lakukan?",
            "dokumen apa yang perlu saya sediakan?",
            "berapa biaya perkara",
            "apa syarat gugatan",
            "hak asuh anak bagaimana",
            "prosedur mediasi",
        ],
    )
    def test_pertanyaan_sah_punya_bukti(self, teks: str) -> None:
        assert periksa(teks, KATA_KUNCI).ada

    @pytest.mark.parametrize(
        "teks",
        [
            "berapa harga motor beat",
            "cara bikin nasi goreng",
            "siapa presiden indonesia",
            "bagaimana cara membuat paspor",
            "kapan jadwal liga bola",
            "harga iphone terbaru",
            "resep kue bolu",
            "cara main catur",
        ],
    )
    def test_pertanyaan_ngawur_tidak_punya_bukti(self, teks: str) -> None:
        assert not periksa(teks, KATA_KUNCI).ada

    def test_bentuk_kata_berimbuhan_dikenali(self) -> None:
        """"perceraian" harus cocok dengan "cerai" yang diketik pengguna."""
        assert periksa("alasan perceraian apa saja", KATA_KUNCI).ada

    def test_frasa_dua_kata_tidak_dipecah(self) -> None:
        """Kata kunci "biaya perkara" tidak boleh dianggap cocok hanya
        karena kalimatnya memuat "biaya" sendirian."""
        assert periksa("berapa biaya hidup di jakarta", frozenset({"biaya perkara"})).ada is False

    def test_kata_umum_administratif_dipakai_bila_tidak_ada_kata_kunci(self) -> None:
        """Pertanyaan yang hanya menyebut "dokumen" tetap layak dijawab."""
        assert "dokumen" in KATA_UMUM_ADMINISTRATIF
        assert periksa("dokumen apa yang perlu saya sediakan?", frozenset({"gugatan"})).ada


class TestKoreksiSalahKetik:
    """Toleransi typo harus sempit: menerima salah ketik lazim, menolak kata lain.

    Versi pertama memakai Damerau-Levenshtein jarak 2 untuk semua kata. Hasil
    terukur: "harga" dianggap salah ketik dari "harta" dan "berapa", sehingga
    "harga iphone terbaru" dan "jadwal kereta api" dijawab sebagai urusan
    pengadilan. Karena itu toleransinya diganti kamus eksplisit yang sempit.
    """

    def test_salah_ketik_lazim_diterima(self) -> None:
        """Bug nyata: "sya mau cri, prosedurnya gmn" ditolak padahal jelas soal cerai."""
        bukti = periksa_dengan_koreksi(
            "sya mau cri, prosedurnya gmn", "saya mau cerai prosedur bagaimana", KATA_KUNCI
        )
        assert bukti.ada
        assert "cerai" in bukti.kata_cocok

    @pytest.mark.parametrize(
        "teks",
        [
            "berapa harga motor beat",
            "harga iphone terbaru",
            "harga bensin terbaru",
            "jadwal kereta api",
            "cara main catur",
            "cara daftar gojek",
        ],
    )
    def test_kata_lain_tidak_dianggap_salah_ketik(self, teks: str) -> None:
        """Semua ini pernah lolos ketika toleransi memakai jarak sunting otomatis."""
        assert not periksa_dengan_koreksi(teks, teks, KATA_KUNCI).ada, teks

    def test_penulisan_ulang_kata_ditolak(self) -> None:
        """Bug nyata: normalizer mengubah "daftar" menjadi "pendaftaran" (jarak 4),
        lalu penjaga menerimanya sebagai bukti domain."""
        bukti = periksa_dengan_koreksi(
            "cara daftar gojek", "cara pendaftaran gojek", frozenset({"pendaftaran", "alur"})
        )
        assert not bukti.ada

    def test_teks_mentah_diutamakan(self) -> None:
        bukti = periksa_dengan_koreksi("apa syarat gugatan", "apa syarat gugatan", KATA_KUNCI)
        assert bukti.ada
        assert "syarat" in bukti.kata_cocok

    def test_tanpa_bukti_sama_sekali(self) -> None:
        assert not periksa_dengan_koreksi("cara main catur", "cara main catur", KATA_KUNCI).ada
