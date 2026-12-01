"""Uji use case dengan adapter palsu — tanpa model, tanpa I/O."""

from __future__ import annotations

import pytest

from app.application.use_cases.answer_faq import AnswerFaqUseCase, InvalidQuestionError
from app.domain.entities import FaqEntry, IntentPrediction, TopicSummary
from app.domain.ports import FaqRepositoryPort, IntentClassifierPort
from app.domain.services.confidence_policy import ConfidencePolicy, ConfidenceThresholds
from app.domain.services.text_normalizer import TextNormalizer


class StubClassifier(IntentClassifierPort):
    def __init__(self, intent: str, confidence: float, scores: dict[str, float]) -> None:
        self._intent = intent
        self._confidence = confidence
        self._scores = scores

    def classify(self, text: str) -> IntentPrediction:
        return IntentPrediction(intent=self._intent, confidence=self._confidence, scores=self._scores)

    def warm_up(self) -> None:
        return None

    @property
    def labels(self):
        return tuple(self._scores)

    @property
    def is_ready(self) -> bool:
        return True


class StubRepository(FaqRepositoryPort):
    def __init__(self, entries: list[FaqEntry]) -> None:
        self._entries = entries

    def get(self, faq_id: str):
        return next((entry for entry in self._entries if entry.id == faq_id), None)

    def get_by_intent(self, intent: str):
        return next((entry for entry in self._entries if entry.intent == intent), None)

    def list_all(self):
        return tuple(self._entries)

    def list_topics(self, limit: int | None = None):
        summaries = [
            TopicSummary(
                intent=entry.intent,
                topic=entry.topic,
                question_count=entry.utterance_count,
                sample_question=entry.question,
            )
            for entry in self._entries
        ]
        return tuple(summaries[:limit] if limit else summaries)


ENTRIES = [
    FaqEntry(
        id="faq-a",
        topic="Biaya Perkara",
        intent="biaya_perkara",
        question="Berapa biaya perkara?",
        answer="Biaya perkara berupa panjar yang ditetapkan pengadilan.",
        # Kata kunci disamakan dengan data sungguhan: "biaya" dan "sidang"
        # adalah kata tunggal yang dipakai orang, sementara "biaya perkara"
        # adalah frasa turunannya. Fixture yang hanya memuat frasa membuat
        # pertanyaan wajar seperti "biaya sidang bagaimana" tertolak.
        keywords=("biaya", "sidang", "biaya perkara", "panjar", "biaya sidang"),
        references=("HIR/RBg",),
    ),
    FaqEntry(
        id="faq-b",
        topic="Mediasi Wajib",
        intent="mediasi",
        question="Apakah mediasi wajib?",
        answer="Mediasi wajib diupayakan sebelum pemeriksaan pokok perkara.",
        keywords=("mediasi",),
    ),
]


def _use_case(intent: str, confidence: float, scores: dict[str, float]) -> AnswerFaqUseCase:
    return AnswerFaqUseCase(
        classifier=StubClassifier(intent, confidence, scores),
        faq_repository=StubRepository(ENTRIES),
        normalizer=TextNormalizer(),
        policy=ConfidencePolicy(ConfidenceThresholds(high=0.65, medium=0.35)),
    )


def test_high_confidence_returns_curated_answer() -> None:
    result = _use_case("biaya_perkara", 0.91, {"biaya_perkara": 0.91, "mediasi": 0.09}).execute(
        "berapa biaya perkara di pengadilan"
    )
    assert result.band == "high"
    assert result.is_fallback is False
    assert result.source_faq_id == "faq-a"
    assert result.answer.startswith("Biaya perkara")


def test_medium_confidence_offers_alternatives() -> None:
    result = _use_case(
        "biaya_perkara", 0.50, {"biaya_perkara": 0.50, "mediasi": 0.30, "syarat_gugatan": 0.20}
    ).execute("biaya sidang bagaimana")
    assert result.band == "medium"
    assert result.is_fallback is False
    assert result.alternatives, "Keyakinan menengah harus menyertakan topik alternatif"


def test_low_confidence_falls_back_honestly() -> None:
    result = _use_case("mediasi", 0.20, {"mediasi": 0.20, "biaya_perkara": 0.18}).execute(
        "cuaca hari ini bagaimana"
    )
    assert result.band == "low"
    assert result.is_fallback is True
    assert result.source_faq_id is None
    assert result.alternatives


def test_empty_question_rejected() -> None:
    with pytest.raises(InvalidQuestionError):
        _use_case("mediasi", 0.9, {"mediasi": 0.9}).execute("  ?  ")


def test_unknown_intent_falls_back() -> None:
    result = _use_case("intent_tidak_ada", 0.99, {"intent_tidak_ada": 0.99}).execute(
        "sesuatu yang tidak dikenal"
    )
    assert result.is_fallback is True


def test_pertanyaan_di_luar_wilayah_ditolak() -> None:
    """Penjaga bukti domain: skor tinggi pada pertanyaan ngawur tetap ditolak.

    Model yang dipakai stub sengaja dibuat sangat yakin, karena bug aslinya
    bukan model kurang yakin — melainkan model yakin pada hal yang salah
    ("cara daftar gojek" -> alur_pendaftaran 0,404).
    """
    hasil = _use_case("mediasi", 0.50, {"mediasi": 0.50}).execute("cara daftar gojek")
    assert hasil.is_fallback is True
    assert hasil.intent is None


def test_keyakinan_tinggi_tetap_dijawab_tanpa_kata_kunci() -> None:
    """Katup pengaman: keyakinan tinggi tidak boleh diblokir daftar kata kunci.

    Tanpa katup ini, pertanyaan sah yang tidak memakai kata kunci terkurasi
    ikut ditolak — menukar satu cacat dengan cacat lain.
    """
    hasil = _use_case("biaya_perkara", 0.91, {"biaya_perkara": 0.91}).execute("mohon penjelasan")
    assert hasil.is_fallback is False
    assert hasil.band == "high"


def test_keyakinan_rendah_dengan_bukti_domain_dijawab_ragu() -> None:
    """Bug sesungguhnya: skor 0,34 dengan kata domain ada -> harus DIJAWAB.

    Sebelum perbaikan, pertanyaan seperti "saya ingin cerai, proses apa yang
    perlu saya lakukan?" (skor 0,342) menerima teks penolakan padahal topiknya
    tersedia dan model menempatkannya di peringkat atas.
    """
    hasil = _use_case("mediasi", 0.34, {"mediasi": 0.34}).execute("apakah mediasi wajib")
    assert hasil.is_fallback is False
    assert hasil.band == "tentative"
    assert hasil.intent == "mediasi"
    assert "Sepertinya Anda menanyakan topik" in hasil.answer
    # Jawaban kurasi tetap disertakan, bukan diganti pembuka keraguan.
    assert "Mediasi wajib diupayakan" in hasil.answer
    # Saran topik wajib ada saat ragu: itulah jalan keluar bila tebakannya salah.
    assert len(hasil.alternatives) >= 1
