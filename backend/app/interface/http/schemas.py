"""Interface layer — skema HTTP (kontrak publik API).

Skema ini sengaja terpisah dari DTO aplikasi: perubahan bentuk JSON
tidak boleh memaksa perubahan use case, dan sebaliknya.
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from app.application.kantor_dto import ArahanKantorDto, KantorDto

# Nama di kontrak OpenAPI tetap "Response" supaya jelas ini bentuk respons,
# tetapi definisinya hanya satu: `app/application/kantor_dto.py`.
KantorResponse = KantorDto
ArahanKantorResponse = ArahanKantorDto

__all__ = [
    "AnswerSectionResponse",
    "ArahanKantorResponse",
    "AskRequest",
    "AskResponse",
    "ErrorResponse",
    "KantorResponse",
    "TopicListResponse",
    "TopicResponse",
]


class AskRequest(BaseModel):
    question: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Pertanyaan pengguna dalam Bahasa Indonesia.",
        examples=["Apa syarat mengajukan gugatan cerai?"],
    )
    limit_alternatives: int = Field(
        default=3,
        ge=1,
        le=6,
        description="Jumlah saran topik alternatif saat keyakinan rendah.",
    )
    # Endpoint ini sengaja TANPA state: server tidak menyimpan sesi, sehingga ia
    # tidak bisa tahu sendiri apakah Sofie sudah memperkenalkan diri di percakapan
    # ini. Klien yang memegang riwayat itu memberitahunya. Tanpa penanda ini,
    # sapaan kedua akan mengulang perkenalan panjang — persis yang terasa seperti
    # mesin. Default False supaya pemanggil lama tetap mendapat perkenalan.
    introduced: bool = Field(
        default=False,
        description="True bila asisten sudah memperkenalkan diri di percakapan ini.",
    )


class TopicResponse(BaseModel):
    intent: str
    topic: str
    question_count: int
    sample_question: str


class AnswerSectionResponse(BaseModel):
    """Satu kelompok butir di dalam jawaban (judul + daftar butir)."""

    title: str
    points: list[str]


class AskResponse(BaseModel):
    answer: str
    intent: str | None
    topic: str | None
    confidence: float = Field(ge=0.0, le=1.0)
    band: str
    is_fallback: bool
    source_faq_id: str | None = None
    alternatives: list[TopicResponse] = []
    references: list[str] = []
    # Rincian berbutir; kosong berarti jawaban cukup dibaca sebagai paragraf.
    sections: list[AnswerSectionResponse] = []
    suggestions: list[str] = []
    # Jenis pesan sosial ("greeting", "thanks", "farewell", "how_are_you",
    # "identity") bila balasan ini bukan jawaban FAQ. Klien memakainya untuk
    # menyembunyikan meter keyakinan pada sapaan.
    social: str | None = None
    # Kartu alamat + tombol rute. None berarti tidak ada arahan untuk jawaban ini.
    arahan_kantor: ArahanKantorResponse | None = None


class TopicListResponse(BaseModel):
    total_topics: int
    total_utterances: int
    topics: list[TopicResponse]


class HealthResponse(BaseModel):
    status: str
    model_ready: bool
    intents: int
    model_accuracy: float | None = None
    total_entries: int
    version: str


class ErrorResponse(BaseModel):
    detail: str


class FeedbackRequest(BaseModel):
    """Penilaian pengguna atas satu jawaban yang sudah tampil.

    `question` dikirim ulang oleh klien karena endpoint ini tanpa sesi: server
    tidak menyimpan riwayat percakapan, jadi klien-lah yang tahu pertanyaan mana
    yang sedang dinilai.
    """

    question: str = Field(..., min_length=1, max_length=500)
    helpful: bool = Field(..., description="True bila jawaban membantu pengguna.")
    intent: str | None = Field(default=None, max_length=64)
    topic: str | None = Field(default=None, max_length=200)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    band: str = Field(default="", max_length=16)


class FeedbackResponse(BaseModel):
    accepted: bool
    message: str


class ReviewDigestItem(BaseModel):
    """Satu sidik pertanyaan beserta jumlah kemunculannya di antrean."""

    sidik: str
    jumlah: int


class ReviewSummaryResponse(BaseModel):
    total: int
    per_alasan: dict[str, int] = {}
    pertanyaan_berulang: list[ReviewDigestItem] = []
    teks_disimpan: bool = False


class ConfidenceIntervalResponse(BaseModel):
    """Selang kepercayaan 95 % untuk akurasi (pendekatan Wilson)."""

    bawah: float
    atas: float


class ModelMetricsResponse(BaseModel):
    """Metrik yang dibaca dari artifacts/metrics.json, bukan ditulis di UI.

    Semua angka di sini berasal dari berkas hasil pelatihan. Antarmuka tidak
    menyimpan salinan angka apa pun — melatih ulang model lalu me-restart
    layanan sudah cukup untuk memperbarui halaman Metrik.
    """

    scenario: str
    accuracy: float
    macro_f1: float
    cv_macro_f1_mean: float
    cv_macro_f1_std: float
    test_size: int
    interval: ConfidenceIntervalResponse | None = None
    # Akurasi pembanding (Logistic Regression, SVM, Complement NB). Dilaporkan
    # apa adanya, termasuk yang lebih tinggi dari model terpilih.
    comparators: dict[str, float] = {}
    topic_count: int = 0
    curated_utterances: int = 0
    training_rows: int = 0
    source: str = ""
