"""Uji antrean tinjauan: pencatatan otomatis, privasi, dan ketahanan berkas.

Yang diuji di sini bukan "apakah fungsi dipanggil", melainkan perilaku yang
pernah (atau hampir) salah:

  * pertanyaan yang ditolak hilang tanpa jejak, sehingga tidak ada daftar kerja
    untuk menambah kata kunci dan topik;
  * teks pertanyaan warga tersimpan diam-diam ke disk, padahal ia memuat data
    pribadi;
  * satu baris terpotong membuat seluruh rekap gagal dibaca;
  * kegagalan menulis antrean menggagalkan jawaban yang sebenarnya sudah siap.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.application.use_cases.answer_faq import AnswerFaqUseCase
from app.application.use_cases.kirim_umpan_balik import KirimUmpanBalikUseCase
from app.domain.entities import FaqEntry, IntentPrediction, TopicSummary
from app.domain.ports import FaqRepositoryPort, IntentClassifierPort
from app.domain.review import AlasanTinjauan, CatatanTinjauan, sidik_pertanyaan
from app.domain.services.confidence_policy import ConfidencePolicy, ConfidenceThresholds
from app.domain.services.text_normalizer import TextNormalizer
from app.infrastructure.persistence.jsonl_review_queue import JsonlReviewQueue


class StubClassifier(IntentClassifierPort):
    def __init__(self, intent: str, confidence: float) -> None:
        self._intent = intent
        self._confidence = confidence

    def classify(self, text: str) -> IntentPrediction:
        return IntentPrediction(
            intent=self._intent,
            confidence=self._confidence,
            scores={self._intent: self._confidence, "lain": 1 - self._confidence},
        )

    def warm_up(self) -> None:
        return None

    @property
    def labels(self):
        return (self._intent,)

    @property
    def is_ready(self) -> bool:
        return True


class StubRepository(FaqRepositoryPort):
    def __init__(self, entries: list[FaqEntry]) -> None:
        self._entries = entries

    def get(self, faq_id: str):
        return next((e for e in self._entries if e.id == faq_id), None)

    def get_by_intent(self, intent: str):
        return next((e for e in self._entries if e.intent == intent), None)

    def list_all(self):
        return tuple(self._entries)

    def list_topics(self, limit: int | None = None):
        ringkas = [
            TopicSummary(
                intent=e.intent,
                topic=e.topic,
                question_count=e.utterance_count,
                sample_question=e.question,
            )
            for e in self._entries
        ]
        return tuple(ringkas[:limit] if limit else ringkas)


ENTRIES = [
    FaqEntry(
        id="faq-a",
        topic="Biaya Perkara",
        intent="biaya_perkara",
        question="Berapa biaya perkara?",
        answer="Biaya perkara berupa panjar yang ditetapkan pengadilan.",
        keywords=("biaya", "panjar", "biaya perkara"),
    )
]


def _use_case(antrean, *, intent="biaya_perkara", confidence=0.9, simpan_teks=False):
    """Use case dengan model palsu.

    Default `confidence=0.9` sengaja TINGGI karena stub ini tidak punya bukti
    domain: model palsu hanya mengembalikan skor, sedangkan bukti domain
    diperiksa dari teks sungguhan. Dengan skor rendah, SETIAP pertanyaan akan
    ditolak oleh penjaga dan tesnya kehilangan daya beda — ia lulus karena
    semua hal ditolak, bukan karena perilaku yang diuji benar.
    """
    return AnswerFaqUseCase(
        classifier=StubClassifier(intent, confidence),
        faq_repository=StubRepository(ENTRIES),
        normalizer=TextNormalizer(),
        policy=ConfidencePolicy(ConfidenceThresholds(high=0.65, medium=0.35)),
        review_queue=antrean,
        simpan_teks_tinjauan=simpan_teks,
    )


def _use_case_ragu(antrean, *, confidence=0.30):
    """Use case yang menghasilkan jawaban ragu (band `tentative`).

    Pertanyaannya WAJIB memuat kata kunci domain — itulah syarat agar jalur
    "ada bukti tetapi skor rendah" tercapai. Bila kata kunci tidak ada,
    pertanyaan ditolak sebelum sampai ke jalur ragu.
    """
    return _use_case(antrean, confidence=confidence)


def _baca(path: Path) -> list[dict]:
    return [json.loads(baris) for baris in path.read_text().splitlines() if baris.strip()]


class TestPencatatanOtomatis:
    def test_penolakan_tercatat(self, tmp_path: Path) -> None:
        """Pertanyaan di luar wilayah layanan harus meninggalkan jejak.

        Catatan penting soal stub: kasus "ditolak" TIDAK boleh memakai
        pertanyaan yang memuat kata kunci ("berapa biaya perkara"). Model hanya
        memalsukan skor, bukan bukti domain — bukti domain diperiksa dari teks
        sungguhan. Dengan kata kunci hadir, pertanyaan itu dijawab sebagai
        "ragu", bukan ditolak, dan tesnya akan menguji jalur yang salah.
        """
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        # Skor rendah WAJIB di sini: dengan skor 0,9 katup "keyakinan tinggi"
        # membuka jalan dan pertanyaan tanpa kata kunci tetap dijawab. Itu
        # perilaku yang benar untuk model sungguhan (pertanyaan ngawur terukur
        # tertinggi hanya 0,472), tetapi bukan yang diuji oleh tes ini.
        _use_case_ragu(antrean).execute("harga iphone terbaru")

        baris = _baca(tmp_path / "q.jsonl")
        assert len(baris) == 1
        assert baris[0]["alasan"] == AlasanTinjauan.DITOLAK_TANPA_BUKTI.value

    def test_jawaban_ragu_tercatat_dengan_pita_tentative(self, tmp_path: Path) -> None:
        """Pita yang tersimpan harus pita yang DITAMPILKAN, bukan 'low'.

        Versi pertama menghitung ulang pita dari kebijakan setelah pita
        diubah menjadi tentative, sehingga catatan berkata "low" untuk jawaban
        yang di layar tertulis "Perkiraan topik". Angka yang membingungkan saat
        ditinjau.
        """
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        # Keyakinan rendah + kata kunci hadir = jalur ragu. Keyakinan tinggi
        # akan melewati katup dan menjawab "high" tanpa menyentuh antrean.
        _use_case_ragu(antrean).execute("berapa biaya perkara")

        baris = _baca(tmp_path / "q.jsonl")
        assert len(baris) == 1
        assert baris[0]["alasan"] == AlasanTinjauan.KEYAKINAN_RENDAH.value
        assert baris[0]["pita"] == "tentative"

    def test_jawaban_yakin_tidak_mengotori_antrean(self, tmp_path: Path) -> None:
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        hasil = _use_case(antrean, confidence=0.95).execute("berapa biaya perkara")
        assert hasil.band == "high"
        assert not (tmp_path / "q.jsonl").exists()

    def test_sapaan_tidak_dicatat(self, tmp_path: Path) -> None:
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        _use_case(antrean).execute("halo min")
        assert not (tmp_path / "q.jsonl").exists()

    def test_pembuka_tanpa_topik_tidak_dicatat_sebagai_penolakan(self, tmp_path: Path) -> None:
        """\"saya mau tanya\" disambut, bukan ditolak — jadi bukan bahan tinjauan.

        Catatan: `is_fallback` bernilai True untuk SEMUA balasan yang tidak
        bersumber dari entri FAQ — termasuk sambutan ini dan sapaan. Itu memang
        arti properti tersebut (tidak ada jawaban kurasi), bukan penanda
        "ditolak". Yang membedakan penolakan dari sambutan adalah teksnya.
        """
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        hasil = _use_case(antrean, confidence=0.10).execute("saya mau tanya")

        assert "Tentu, silakan" in hasil.answer
        assert "Maaf, pertanyaan Anda belum dapat saya petakan" not in hasil.answer
        assert hasil.alternatives, "Sambutan wajib menawarkan topik agar tidak buntu."
        assert not (tmp_path / "q.jsonl").exists(), "Sambutan bukan penolakan; jangan dicatat."


class TestPrivasi:
    def test_teks_tidak_tersimpan_secara_bawaan(self, tmp_path: Path) -> None:
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        # Teks tanpa kata kunci + skor rendah = DITOLAK, sehingga tercatat.
        _use_case_ragu(antrean).execute("harga iphone terbaru")

        baris = _baca(tmp_path / "q.jsonl")
        assert baris[0]["teks"] is None, "Teks warga tidak boleh tersimpan tanpa izin sadar."
        # Sidik tetap ada supaya frekuensi pertanyaan berulang terhitung.
        assert baris[0]["sidik"] == sidik_pertanyaan("harga iphone terbaru")

    def test_teks_tersimpan_bila_diaktifkan_sadar(self, tmp_path: Path) -> None:
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        _use_case(antrean, confidence=0.30, simpan_teks=True).execute("harga iphone terbaru")

        baris = _baca(tmp_path / "q.jsonl")
        assert baris[0]["teks"] == "harga iphone terbaru"

    def test_sidik_mengabaikan_kapital_dan_spasi(self) -> None:
        assert sidik_pertanyaan("Berapa Biaya?") == sidik_pertanyaan("  berapa   biaya  ")


class TestKetahanan:
    def test_baris_rusak_dilewati_bukan_menggagalkan_rekap(self, tmp_path: Path) -> None:
        jalur = tmp_path / "q.jsonl"
        antrean = JsonlReviewQueue(jalur)
        antrean.catat(CatatanTinjauan.sekarang(AlasanTinjauan.DITOLAK_TANPA_BUKTI, "a"))
        jalur.write_text(jalur.read_text() + '{"rusak": \n')  # baris terpotong
        antrean.catat(CatatanTinjauan.sekarang(AlasanTinjauan.DITOLAK_TANPA_BUKTI, "b"))

        rekap = antrean.ringkas()
        assert rekap.total == 2, "Dua baris sah harus tetap terbaca."

    def test_kegagalan_menulis_tidak_menggagalkan_jawaban(self, tmp_path: Path) -> None:
        """Disk penuh / folder tak bisa ditulis: pengguna tetap dapat jawaban."""
        jalur = tmp_path / "tidak" / "bisa" / "ditulis.jsonl"
        jalur.parent.mkdir(parents=True)
        jalur.parent.chmod(0o500)  # tanpa izin tulis
        try:
            antrean = JsonlReviewQueue(jalur)
            hasil = _use_case(antrean).execute("berapa biaya perkara")
            assert hasil.answer, "Jawaban harus tetap kembali meski pencatatan gagal."
        finally:
            jalur.parent.chmod(0o700)

    def test_rekap_berkas_belum_ada(self, tmp_path: Path) -> None:
        rekap = JsonlReviewQueue(tmp_path / "belum-ada.jsonl").ringkas()
        assert rekap.total == 0
        assert rekap.pertanyaan_berulang == ()

    def test_pertanyaan_berulang_terurut_dari_terbanyak(self, tmp_path: Path) -> None:
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        for _ in range(3):
            antrean.catat(CatatanTinjauan.sekarang(AlasanTinjauan.DITOLAK_TANPA_BUKTI, "sering"))
        antrean.catat(CatatanTinjauan.sekarang(AlasanTinjauan.DITOLAK_TANPA_BUKTI, "jarang"))

        rekap = antrean.ringkas()
        assert rekap.pertanyaan_berulang[0] == (sidik_pertanyaan("sering"), 3)
        assert rekap.total == 4


class TestUmpanBalik:
    def test_penilaian_tidak_membantu_masuk_antrean(self, tmp_path: Path) -> None:
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        use_case = KirimUmpanBalikUseCase(antrean)

        hasil = use_case.execute("berapa biaya perkara", membantu=False, intent="biaya_perkara")
        assert hasil.diterima is True

        baris = _baca(tmp_path / "q.jsonl")
        assert baris[0]["alasan"] == AlasanTinjauan.DINILAI_TIDAK_MEMBANTU.value

    def test_penilaian_membantu_juga_dicatat(self, tmp_path: Path) -> None:
        """Angka "membantu" adalah satu-satunya ukuran manfaat dari sisi pengguna."""
        antrean = JsonlReviewQueue(tmp_path / "q.jsonl")
        KirimUmpanBalikUseCase(antrean).execute("berapa biaya perkara", membantu=True)

        baris = _baca(tmp_path / "q.jsonl")
        assert baris[0]["alasan"] == AlasanTinjauan.DINILAI_MEMBANTU.value

    def test_pertanyaan_kosong_ditolak_dengan_jujur(self, tmp_path: Path) -> None:
        hasil = KirimUmpanBalikUseCase(JsonlReviewQueue(tmp_path / "q.jsonl")).execute(
            "   ", membantu=True
        )
        assert hasil.diterima is False

    def test_tanpa_antrean_hasil_jujur_bukan_galat(self) -> None:
        hasil = KirimUmpanBalikUseCase(None).execute("berapa biaya", membantu=True)
        assert hasil.diterima is False
        assert "tidak aktif" in hasil.pesan


class TestCatatanTinjauan:
    def test_sidik_wajib_ada(self) -> None:
        with pytest.raises(ValueError):
            CatatanTinjauan(
                waktu=__import__("datetime").datetime.now(),  # noqa: DTZ005
                alasan=AlasanTinjauan.DITOLAK_TANPA_BUKTI,
                sidik="",
            )

    def test_keyakinan_di_luar_rentang_ditolak(self) -> None:
        with pytest.raises(ValueError):
            CatatanTinjauan(
                waktu=__import__("datetime").datetime.now(),  # noqa: DTZ005
                alasan=AlasanTinjauan.DITOLAK_TANPA_BUKTI,
                sidik="abc",
                keyakinan=1.5,
            )
