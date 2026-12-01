"""Domain layer — entities.

Aturan keras lapisan ini:
  * TIDAK boleh import FastAPI, sklearn, pandas, joblib, numpy, atau apa pun
    dari infrastructure / interface.
  * Hanya standard library (dataclasses, enum, typing).

Cek otomatis ada di tests/test_domain_purity.py
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Mapping, Sequence

from app.domain.office import ArahanKantor


class ConfidenceBand(str, Enum):
    """Pita keyakinan hasil klasifikasi.

    Dipakai lapisan aplikasi untuk memutuskan apakah jawaban boleh
    ditampilkan langsung, perlu ditawarkan pilihan topik, atau harus
    dialihkan ke kanal bantuan manusia.

    `TENTATIVE` dipakai untuk jawaban yang modelnya ragu tetapi pertanyaannya
    terbukti membicarakan wilayah layanan (lihat domain/services/domain_evidence.py).
    Jawaban seperti ini tetap disajikan, dengan kalimat pembuka yang menyatakan
    keraguan secara jujur — menolak pertanyaan sah karena skornya 0,008 di bawah
    ambang justru membuat sistem terasa tidak membaca pertanyaan.
    """

    HIGH = "high"
    MEDIUM = "medium"
    TENTATIVE = "tentative"
    LOW = "low"


@dataclass(frozen=True, slots=True)
class AnswerSection:
    """Satu kelompok butir di dalam jawaban.

    KENAPA STRUKTUR, BUKAN PARAGRAF
        Sebelum ini jawaban hanya satu string. Setiap kali isinya berupa daftar —
        berkas apa saja yang harus dibawa, di mana memperolehnya — daftar itu
        dipaksa menjadi satu paragraf bertitik-koma. Hasilnya sulit dibaca dan
        mudah salah tafsir, padahal pertanyaan seperti itu justru yang paling
        sering ditanyakan masyarakat.

        Dengan memisahkan `title` dan `points`, antarmuka dapat menampilkannya
        sebagai daftar berbutir, dan isinya tetap dapat ditelusuri ke sumber
        yang sama karena masih bagian dari entri FAQ yang dikurasi.
    """

    title: str
    points: tuple[str, ...]

    def __post_init__(self) -> None:
        if not self.title.strip():
            raise ValueError("AnswerSection wajib punya judul")
        if not self.points:
            raise ValueError(f"Bagian '{self.title}' tidak punya butir")
        if any(not butir.strip() for butir in self.points):
            raise ValueError(f"Bagian '{self.title}' punya butir kosong")


@dataclass(frozen=True, slots=True)
class FaqEntry:
    """Satu butir pengetahuan FAQ.

    Nilai-nilai ini berasal dari basis pengetahuan kurasi (bukan hasil
    generasi model), sehingga jawaban yang tampil ke pengguna selalu
    dapat ditelusuri ke sumbernya.
    """

    id: str
    topic: str
    intent: str
    question: str
    answer: str
    keywords: tuple[str, ...] = ()
    variants: tuple[str, ...] = ()
    references: tuple[str, ...] = ()
    # Rincian berbutir, dipakai bila jawaban memang berbentuk daftar. Kosong
    # berarti jawaban cukup ditampilkan sebagai paragraf (perilaku lama).
    sections: tuple[AnswerSection, ...] = ()

    def __post_init__(self) -> None:
        if not self.id or not self.intent:
            raise ValueError("FaqEntry wajib punya id dan intent")
        if not self.answer.strip():
            raise ValueError(f"FaqEntry {self.id} tidak punya jawaban")

    @property
    def utterance_count(self) -> int:
        """Jumlah kalimat latih yang bisa diturunkan dari entri ini."""
        return 1 + len(self.variants)



@dataclass(frozen=True, slots=True)
class IntentPrediction:
    """Keluaran mentah dari pengklasifikasi intent.

    `scores` memuat probabilitas seluruh kelas sehingga lapisan aplikasi
    dapat menyusun saran topik alternatif saat keyakinan rendah.
    """

    intent: str
    confidence: float
    scores: Mapping[str, float] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if not 0.0 <= self.confidence <= 1.0:
            raise ValueError("confidence harus berada di rentang 0..1")

    def ranked(self, limit: int = 3) -> list[tuple[str, float]]:
        """Intent terurut dari probabilitas tertinggi."""
        ordered = sorted(self.scores.items(), key=lambda item: item[1], reverse=True)
        return ordered[: max(1, limit)]


@dataclass(frozen=True, slots=True)
class TopicSummary:
    """Ringkasan topik untuk ditampilkan di beranda."""

    intent: str
    topic: str
    question_count: int
    sample_question: str


@dataclass(frozen=True, slots=True)
class Answer:
    """Jawaban final yang dikirim ke antarmuka."""

    answer: str
    intent: str | None
    topic: str | None
    confidence: float
    band: ConfidenceBand
    source_faq_id: str | None
    alternatives: Sequence[TopicSummary] = ()
    references: Sequence[str] = ()
    # Rincian berbutir dari entri FAQ (judul + butir). Kosong berarti jawaban
    # cukup dibaca sebagai paragraf. Antarmuka memakai ini untuk menampilkan
    # daftar, bukan menebak dari tanda baca di dalam `answer`.
    sections: Sequence[AnswerSection] = ()
    # Jenis pesan sosial bila jawaban ini balasan sapaan ("greeting", "thanks",
    # "farewell", "how_are_you", "identity"). None berarti ini jawaban FAQ biasa.
    # Antarmuka memakai ini untuk tidak menampilkan meter keyakinan pada sapaan —
    # angka "keyakinan 0%" pada ucapan "halo" akan terasa aneh dan menyesatkan.
    social: str | None = None
    # Arahan datang ke kantor. Diisi saat penolakan (pertanyaan belum terpetakan)
    # dan saat warga menanyakan lokasi/jam layanan secara langsung. None berarti
    # jawaban ini tidak butuh arahan — antarmuka tidak menampilkan blok apa pun.
    arahan_kantor: ArahanKantor | None = None

    @property
    def is_fallback(self) -> bool:
        # Penolakan tetap penolakan meski disertai arahan kantor: `source_faq_id`
        # tetap None. Arahan bukan jawaban atas pertanyaannya, melainkan jalan
        # keluar — dan antarmuka menampilkan keduanya secara berbeda.
        return self.source_faq_id is None and self.social is None

    @property
    def is_social(self) -> bool:
        return self.social is not None
