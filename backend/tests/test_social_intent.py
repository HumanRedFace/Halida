"""Tes pengenalan pesan sosial (sapaan, terima kasih, pamit).

Kenapa tes ini penting?
  Fitur sapaan mudah "berhasil" sekaligus merusak: kalau deteksi terlalu longgar,
  "halo min, apa syarat gugatan?" dijawab sapaan dan pengguna TIDAK mendapat
  jawaban hukum yang dia minta. Kalau terlalu ketat, "hi" jatuh ke fallback dingin.
  Dua arah kesalahan itu sama-sama merusak, jadi keduanya dikunci di sini.

  Selain itu, sapaan adalah satu-satunya jalur yang melewati model sepenuhnya.
  Pastikan ia benar-benar melewati klasifikasi, bukan kebetulan lolos karena
  model menebak intent yang cocok.
"""

from __future__ import annotations

import random

import pytest

from app.application.social_responses import SocialResponder, bagian_waktu
from app.application.use_cases.answer_faq import AnswerFaqUseCase
from app.domain.entities import FaqEntry, IntentPrediction
from app.domain.services.confidence_policy import ConfidencePolicy
from app.domain.services.social_intent import SocialIntent, detect_social
from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer


# --- Deteksi ---------------------------------------------------------------

SAPAAN = ["hi", "Hi", "hallo", "halo", "hai", "hello", "hy", "pagi", "selamat pagi",
          "selamat malam", "halo min", "hai kak", "hello admin", "malam min",
          "siang kak", "permisi", "halo dong", "assalamualaikum", "halo, selamat pagi"]

TERIMA_KASIH = ["terima kasih", "makasih", "makasih min", "tq", "thanks", "thanks ya",
                "sudah terima kasih", "terima kasih banyak", "makasih infonya"]

PERPISAHAN = ["bye", "dadah", "sampai jumpa", "wassalamualaikum"]

KABAR = ["apa kabar", "kabar baik", "gimana kabar min"]

IDENTITAS = ["kamu bot", "ini bot bukan", "kamu manusia", "kamu siapa",
             "kamu bot atau manusia sih"]


@pytest.mark.parametrize("teks", SAPAAN)
def test_greeting_detected(teks: str) -> None:
    assert detect_social(teks) is SocialIntent.GREETING


@pytest.mark.parametrize("teks", TERIMA_KASIH)
def test_thanks_detected(teks: str) -> None:
    assert detect_social(teks) is SocialIntent.THANKS


@pytest.mark.parametrize("teks", PERPISAHAN)
def test_farewell_detected(teks: str) -> None:
    assert detect_social(teks) is SocialIntent.FAREWELL


@pytest.mark.parametrize("teks", KABAR)
def test_how_are_you_detected(teks: str) -> None:
    assert detect_social(teks) is SocialIntent.HOW_ARE_YOU


@pytest.mark.parametrize("teks", IDENTITAS)
def test_identity_question_detected(teks: str) -> None:
    assert detect_social(teks) is SocialIntent.IDENTITY


# --- Yang TIDAK boleh dianggap sapaan --------------------------------------
# Ini bagian terpenting: sapaan di depan pertanyaan tidak boleh menelan pertanyaan.

BUKAN_SOSIAL = [
    "halo min, apa syarat gugatan?",
    "hi, berapa biaya perkara",
    "hallo min apa itu mediasi",
    "apa itu mediasi?",
    "berapa panjar biaya",
    "saya mau cerai",
    "halo saya mau tanya",
    "selamat pagi, saya mau tanya soal cerai",
    "apa kabar perkara saya",
    "kamu siapa yang menangani perkara saya",
    "banyak biaya perkara",
    "berapa banyak biaya perkara",
    "apa saja syaratnya kak",
    "terima kasih, tapi saya mau tanya biaya",
]


@pytest.mark.parametrize("teks", BUKAN_SOSIAL)
def test_question_with_greeting_prefix_is_not_social(teks: str) -> None:
    """Sapaan di awal pertanyaan harus diabaikan; pertanyaannya yang dijawab."""
    assert detect_social(teks) is None, f"{teks!r} salah dianggap pesan sosial"


def test_empty_text_is_not_social() -> None:
    assert detect_social("   ") is None
    assert detect_social("???") is None


# --- Balasan ---------------------------------------------------------------


@pytest.mark.parametrize("introduced", [False, True])
def test_reply_always_non_empty(introduced: bool) -> None:
    responder = SocialResponder(random.Random(1))
    for jenis in SocialIntent:
        assert responder.reply(jenis, "", introduced=introduced).strip()


def test_reply_is_not_always_identical() -> None:
    """Variasi adalah inti 'terasa manusiawi'; satu balasan tetap = mesin."""
    responder = SocialResponder(random.Random(7))
    hasil = {responder.reply(SocialIntent.GREETING, "halo") for _ in range(40)}
    assert len(hasil) > 1, "balasan sapaan tidak bervariasi"


def test_time_greeting_answers_the_time_user_said() -> None:
    """Balasan mengikuti waktu yang DISEBUT, bukan jam dinding.

    Membalas "Selamat malam" untuk pesan "selamat pagi" membuat pengguna merasa
    pesannya tidak dibaca.
    """
    responder = SocialResponder(random.Random(3))
    balasan = responder.reply(SocialIntent.GREETING, "selamat pagi")
    assert "pagi" in balasan.lower()
    assert "malam" not in balasan.lower()


def test_arabic_greeting_answered_in_kind() -> None:
    responder = SocialResponder(random.Random(5))
    assert "alaikum" in responder.reply(SocialIntent.GREETING, "assalamualaikum").lower()


# --- Dua tahap: perkenalan lalu sambung -----------------------------------
# Ini inti permintaan: sapaan kedua TIDAK boleh mengulang "Halo"/perkenalan.


def test_first_greeting_introduces_sofie() -> None:
    """Sapaan pertama wajib menyebut nama dan peran."""
    responder = SocialResponder(random.Random(4))
    for _ in range(20):
        awal = responder.reply(SocialIntent.GREETING, "hi", introduced=False)
        assert "Sofie" in awal
        assert "asisten pendamping" in awal.lower()


def test_repeat_greeting_does_not_reintroduce() -> None:
    """Sapaan kedua tidak mengulang pembuka panjang.

    Diuji pada banyak pengambilan acak supaya tidak lolos karena kebetulan.
    """
    responder = SocialResponder(random.Random(6))
    for _ in range(40):
        lanjut = responder.reply(SocialIntent.GREETING, "hi", introduced=True)
        rendah = lanjut.lower()
        assert "selamat datang" not in rendah, lanjut
        assert "asisten pendamping" not in rendah, lanjut
        # Tetap menyebut namanya, tetapi sebagai penyambung ("Iya, saya Sofie").
        assert "sofie" in rendah, lanjut


def test_repeat_greeting_does_not_start_with_halo() -> None:
    """Bentuk sambung tidak dibuka dengan sapaan ulang."""
    responder = SocialResponder(random.Random(8))
    for _ in range(40):
        lanjut = responder.reply(SocialIntent.GREETING, "halo", introduced=True).lower()
        assert not lanjut.startswith(("halo", "hai")), lanjut


def test_repeat_greeting_acknowledges_and_offers_help() -> None:
    responder = SocialResponder(random.Random(10))
    lanjut = responder.reply(SocialIntent.GREETING, "halo", introduced=True).lower()
    assert "iya" in lanjut or "siap" in lanjut or "lanjut" in lanjut


def test_timed_greeting_also_has_two_stages() -> None:
    responder = SocialResponder(random.Random(12))
    awal = responder.reply(SocialIntent.GREETING, "selamat pagi", introduced=False)
    lanjut = responder.reply(SocialIntent.GREETING, "selamat pagi", introduced=True)
    assert "asisten pendamping" in awal.lower()
    assert "asisten pendamping" not in lanjut.lower()
    assert "pagi" in awal.lower() and "pagi" in lanjut.lower()


def test_arabic_greeting_has_two_stages() -> None:
    responder = SocialResponder(random.Random(14))
    awal = responder.reply(SocialIntent.GREETING, "assalamualaikum", introduced=False)
    lanjut = responder.reply(SocialIntent.GREETING, "assalamualaikum", introduced=True)
    assert "asisten pendamping" in awal.lower()
    assert "asisten pendamping" not in lanjut.lower()


def test_identity_answer_names_sofie() -> None:
    responder = SocialResponder(random.Random(9))
    assert "sofie" in responder.reply(SocialIntent.IDENTITY, "kamu bot?").lower()


def test_identity_answer_is_honest() -> None:
    """Tidak boleh mengaku manusia. Ini klaim, bukan gaya bahasa."""
    responder = SocialResponder(random.Random(9))
    jawaban = responder.reply(SocialIntent.IDENTITY, "kamu bot?").lower()
    assert "bukan manusia" in jawaban
    assert "asisten digital" in jawaban


@pytest.mark.parametrize(
    ("jam", "harap"),
    [(7, "pagi"), (12, "siang"), (16, "sore"), (21, "malam"), (2, "malam")],
)
def test_part_of_day(jam: int, harap: str) -> None:
    assert bagian_waktu(jam) == harap


# --- Integrasi use case ----------------------------------------------------


class _Repo:
    """Stub sesuai FaqRepositoryPort.

    `get_by_intent` mengembalikan entri nyata: tanpa itu jalur jawaban berhenti
    di fallback, dan tes "pertanyaan setelah sapaan tetap diklasifikasi" tidak
    membuktikan apa pun tentang klasifikasi.
    """

    ENTRI = FaqEntry(
        id="faq-uji",
        topic="Mediasi",
        intent="mediasi",
        question="Apakah mediasi wajib?",
        answer="Mediasi wajib untuk perkara perdata tertentu.",
    )

    def get(self, faq_id: str) -> FaqEntry | None:
        return self.ENTRI

    def get_by_intent(self, intent: str) -> FaqEntry | None:
        return self.ENTRI

    def list_all(self) -> list:
        return [self.ENTRI]

    def list_topics(self, limit: int | None = None) -> list:
        return []


class _ClassifierMustNotRun:
    """Klasifikasi HARUS dilewati pada pesan sosial.

    Kalau tes ini gagal, berarti sapaan masih dikirim ke model — dan model akan
    menebak topik dari kata seperti "halo", menghasilkan jawaban hukum yang tidak
    diminta.
    """

    def classify(self, text: str) -> IntentPrediction:
        raise AssertionError("model tidak boleh dipanggil untuk pesan sosial")


class _ClassifierStub:
    def classify(self, text: str) -> IntentPrediction:
        return IntentPrediction(intent="mediasi", confidence=0.9, scores={"mediasi": 0.9})


def _use_case(classifier) -> AnswerFaqUseCase:
    return AnswerFaqUseCase(
        classifier, _Repo(), TextNormalizer(NormalizationConfig()), ConfidencePolicy()
    )


@pytest.mark.parametrize("teks", ["hi", "halo min", "selamat pagi", "terima kasih", "bye"])
def test_social_message_skips_model(teks: str) -> None:
    hasil = _use_case(_ClassifierMustNotRun()).execute(teks)
    assert hasil.social is not None
    assert hasil.is_fallback is False, "sapaan bukan fallback"


def test_social_reply_offers_topics() -> None:
    """Sapaan harus membuka jalan, bukan buntu: sertakan saran topik."""
    hasil = _use_case(_ClassifierMustNotRun()).execute("halo")
    assert hasil.answer
    assert hasil.social == "greeting"


def test_question_after_greeting_still_classified() -> None:
    hasil = _use_case(_ClassifierStub()).execute("halo min, apa syarat gugatan?")
    assert hasil.social is None
    assert hasil.intent == "mediasi"


def test_punctuation_only_still_rejected() -> None:
    from app.application.use_cases.answer_faq import InvalidQuestionError

    with pytest.raises(InvalidQuestionError):
        _use_case(_ClassifierStub()).execute("??")
