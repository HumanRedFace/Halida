"""Tes topik dokumen persyaratan.

MENGAPA TOPIK INI ADA
    Masyarakat hampir selalu menanyakan hal yang sama sebelum datang ke pengadilan:
    berkas apa yang harus dibawa, dan di mana berkas itu diperoleh. Sebelum topik
    ini ditambahkan, pertanyaan "dokumen apa yang perlu saya sediakan?" mendapat
    skor 0,158 dan DITOLAK — padahal itu justru pertanyaan yang paling sering
    muncul di loket layanan.

MENGAPA DIUJI DI SINI, BUKAN DI TES MODEL
    Yang mudah rusak bukan modelnya, melainkan isi jawaban dan jangkauan kata
    kunci. Uji ini mengunci empat hal yang bila salah satunya jebol membuat
    jawaban menyesatkan:
      1. topik dokumen ada dan terjangkau pertanyaan sehari-hari;
      2. jawabannya benar-benar menyebut tempat memperoleh dokumen;
      3. kata administratif umum tidak menyerobot topik lain;
      4. pertanyaan di luar wilayah tetap ditolak.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.domain.entities import ConfidenceBand  # noqa: E402
from app.infrastructure.config.settings import Settings  # noqa: E402
from app.interface.http.dependencies import Container  # noqa: E402

FAQ = BACKEND / "data" / "faq_entries.json"
INTENT = "dokumen_persyaratan"


def _teks_lengkap(entri: dict) -> str:
    """Gabungan paragraf pengantar dan seluruh butir rincian."""
    bagian = " ".join(
        f"{b['title']} " + " ".join(b["points"]) for b in entri.get("sections", [])
    )
    return f"{entri['answer']} {bagian}"


@pytest.fixture(scope="module")
def use_case():
    return Container(Settings()).answer_use_case


@pytest.fixture(scope="module")
def entri() -> dict:
    data = json.loads(FAQ.read_text(encoding="utf-8"))
    return next(e for e in data["entries"] if e["intent"] == INTENT)


class TestIsiEntri:
    def test_topik_ada(self, entri: dict) -> None:
        assert entri["topic"]
        assert entri["question"].strip().endswith("?")

    def test_jawaban_menyebut_tempat_memperoleh(self, entri: dict) -> None:
        """Pertanyaan 'di mana mendapatkannya' harus terjawab di dalam teks.

        Tanpa ini, jawaban hanya mendaftar dokumen tanpa memberi tahu ke mana
        masyarakat harus pergi — persis keluhan yang memicu topik ini dibuat.

        Diperiksa pada teks gabungan (paragraf + semua butir), bukan hanya
        `answer`: sejak jawaban disusun sebagai poin, rincian instansi tinggal
        di `sections`, dan `answer` hanya kalimat pengantar.
        """
        jawaban = _teks_lengkap(entri).lower()
        for instansi in ("dinas kependudukan", "kantor urusan agama", "pertanahan", "kelurahan"):
            assert instansi in jawaban, f"jawaban tidak menyebut {instansi}"

    def test_jawaban_menyebut_berkas_pokok(self, entri: dict) -> None:
        jawaban = _teks_lengkap(entri).lower()
        for berkas in ("ktp", "kartu keluarga", "surat gugatan", "surat kuasa", "panjar"):
            assert berkas in jawaban, f"jawaban tidak menyebut {berkas}"

    def test_ada_rujukan_peraturan(self, entri: dict) -> None:
        assert entri["references"], "entri tanpa rujukan tidak boleh masuk basis"

    def test_ada_varian_panjang_dan_bahasa_sehari_hari(self, entri: dict) -> None:
        assert len(entri["variants"]) >= 10
        assert entri["slang_variants"], "tanpa varian slang, pengguna awam tidak terjangkau"
        assert any(len(v.split()) >= 12 for v in entri["variants"])


class TestStrukturPoin:
    """Jawaban berbentuk daftar harus punya struktur, bukan paragraf bertitik-koma.

    Keluhan yang memicu ini: satu paragraf 867 karakter berisi lima berkas dan
    empat instansi, dipisahkan titik koma. Sulit dibaca, dan pengguna tidak bisa
    menyebutkan "butir nomor 3" saat bertanya ke petugas.
    """

    def test_punya_bagian_berjudul(self, entri: dict) -> None:
        assert len(entri["sections"]) >= 2, "jawaban daftar wajib punya bagian"
        for bagian in entri["sections"]:
            assert bagian["title"].strip()
            assert len(bagian["points"]) >= 2

    def test_paragraf_pengantar_tidak_mengulang_daftar(self, entri: dict) -> None:
        """Pengantar harus pendek; kalau panjang, ia mengulang daftar di atasnya."""
        assert len(entri["answer"]) <= 260, (
            "paragraf pengantar terlalu panjang dan akan menduplikasi daftar"
        )

    def test_tidak_ada_butir_kosong(self, entri: dict) -> None:
        for bagian in entri["sections"]:
            assert all(butir.strip() for butir in bagian["points"])

    def test_butir_tidak_memakai_titik_koma_berderet(self, entri: dict) -> None:
        """Satu butir = satu hal. Titik koma berderet berarti butir belum dipecah."""
        for bagian in entri["sections"]:
            for butir in bagian["points"]:
                assert butir.count(";") <= 1, f"butir belum dipecah: {butir[:60]}"

    def test_tersedia_lewat_dto(self, use_case) -> None:
        """Struktur harus sampai ke klien, bukan berhenti di berkas JSON."""
        hasil = use_case.execute("dokumen apa yang perlu saya sediakan?", introduced=True)
        assert len(hasil.sections) == 3
        judul = [b.title for b in hasil.sections]
        assert "Berkas yang perlu disiapkan" in judul
        assert "Di mana berkas diperoleh" in judul
        total = sum(len(b.points) for b in hasil.sections)
        assert total == 12


class TestPerilakuPenjawaban:
    @pytest.mark.parametrize(
        "pertanyaan",
        [
            # Pertanyaan yang dulu ditolak (skor 0,158) — kasus yang memicu topik ini.
            "dokumen apa yang perlu saya sediakan?",
            "dokumen apa saja yang harus saya siapkan untuk mendaftar gugatan?",
            "berkas apa aja yg hrs disiapin",
            "dokumenny dmn ambilny",
            "saya kehilangan buku nikah, apakah bisa tetap mendaftar cerai?",
        ],
    )
    def test_dijawab_dengan_topik_dokumen(self, use_case, pertanyaan: str) -> None:
        hasil = use_case.execute(pertanyaan, introduced=True)
        assert not hasil.is_fallback, f"masih ditolak: {pertanyaan}"
        assert hasil.topic and "Dokumen" in hasil.topic, f"topik salah: {hasil.topic}"

    def test_label_jujur_saat_ragu(self, use_case) -> None:
        """Kalau pita rendah, jawaban wajib mengaku ragu — bukan berpura-pura yakin."""
        hasil = use_case.execute("apakah fotokopi KTP harus dilegalisasi?", introduced=True)
        assert not hasil.is_fallback
        if hasil.band is ConfidenceBand.TENTATIVE:
            assert "Sepertinya" in hasil.answer
        assert hasil.references, "rujukan tetap wajib walau ragu"

    @pytest.mark.parametrize(
        "pertanyaan", ["cara daftar gojek", "harga iphone terbaru", "cara main catur"]
    )
    def test_luar_wilayah_tetap_ditolak(self, use_case, pertanyaan: str) -> None:
        """Topik dokumen tidak boleh menjadi pintu masuk pertanyaan apa pun."""
        assert use_case.execute(pertanyaan, introduced=True).is_fallback

    def test_kata_dokumen_tidak_menyerobot_topik_lain(self, use_case) -> None:
        """'dokumen' adalah kata administratif umum, bukan penanda satu topik.

        Pernah salah: 'dokumen apa yang perlu saya sediakan?' dijawab Mediasi
        Wajib hanya karena kata 'dokumen' dianggap bukti domain.
        """
        hasil = use_case.execute("dokumen apa yang perlu saya sediakan?", introduced=True)
        assert hasil.topic != "Mediasi Wajib"
