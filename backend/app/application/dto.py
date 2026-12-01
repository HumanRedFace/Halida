"""Application layer — DTO (data transfer antar lapisan).

DTO dipisahkan dari entity supaya shape yang dikirim ke antarmuka bisa
berubah tanpa mengubah aturan domain, dan sebaliknya.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.application.kantor_dto import ArahanKantorDto, KantorDto


@dataclass(frozen=True, slots=True)
class TopicDto:
    intent: str
    topic: str
    question_count: int
    sample_question: str


@dataclass(frozen=True, slots=True)
class AnswerSectionDto:
    """Satu kelompok butir yang siap ditampilkan sebagai daftar."""

    title: str
    points: tuple[str, ...]




@dataclass(frozen=True, slots=True)
class AnswerDto:
    answer: str
    intent: str | None
    topic: str | None
    confidence: float
    band: str
    is_fallback: bool
    source_faq_id: str | None = None
    alternatives: tuple[TopicDto, ...] = ()
    references: tuple[str, ...] = ()
    # Rincian berbutir; kosong berarti jawaban cukup dibaca sebagai paragraf.
    sections: tuple[AnswerSectionDto, ...] = ()
    suggestions: tuple[str, ...] = field(default_factory=tuple)
    # "greeting"/"thanks"/"farewell"/"how_are_you"/"identity" bila ini balasan
    # sosial; None bila jawaban FAQ biasa. Antarmuka memakainya untuk menyembunyikan
    # meter keyakinan dan label topik pada sapaan.
    social: str | None = None
    # Arahan datang ke kantor. Ada pada penolakan (pertanyaan tak terpetakan)
    # dan pada jawaban yang memang menanyakan lokasi/jam layanan. None berarti
    # tidak ada arahan — antarmuka tidak menampilkan apa pun.
    arahan_kantor: ArahanKantorDto | None = None
