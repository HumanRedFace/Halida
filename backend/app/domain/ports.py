"""Domain layer — port (kontrak) yang harus dipenuhi lapisan infrastructure."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Sequence

from app.domain.entities import FaqEntry, IntentPrediction, TopicSummary
from app.domain.office import Kantor
from app.domain.review import CatatanTinjauan, RingkasanTinjauan


class IntentClassifierPort(ABC):
    """Kontrak pengklasifikasi intent.

    Implementasi konkret boleh memakai TF-IDF + Random Forest, SVM, atau
    transformer. Lapisan domain/aplikasi tidak tahu dan tidak boleh tahu
    mana yang dipakai.
    """

    @abstractmethod
    def classify(self, text: str) -> IntentPrediction:
        """Kembalikan intent beserta probabilitas tiap kelas."""

    @abstractmethod
    def warm_up(self) -> None:
        """Muat model ke memori. Aman dipanggil berulang."""

    @property
    @abstractmethod
    def labels(self) -> Sequence[str]:
        """Daftar intent yang dikenali model."""

    @property
    @abstractmethod
    def is_ready(self) -> bool:
        """True bila model siap melayani prediksi."""


class FaqRepositoryPort(ABC):
    """Kontrak akses basis pengetahuan FAQ."""

    @abstractmethod
    def get(self, faq_id: str) -> FaqEntry | None:
        ...

    @abstractmethod
    def get_by_intent(self, intent: str) -> FaqEntry | None:
        ...

    @abstractmethod
    def list_all(self) -> Sequence[FaqEntry]:
        ...

    @abstractmethod
    def list_topics(self, limit: int | None = None) -> Sequence[TopicSummary]:
        ...


class ReviewQueuePort(ABC):
    """Kontrak antrean tinjauan pertanyaan yang gagal dijawab.

    Implementasi konkret boleh menulis ke JSONL, SQLite, atau layanan lain.
    Lapisan aplikasi hanya perlu tahu bahwa catatan dapat disimpan dan dibaca
    kembali sebagai rekap — ia tidak pernah tahu bentuk berkasnya.

    Semua metode WAJIB aman dipanggil saat terjadi kegagalan I/O: mencatat
    antrean tidak boleh membuat permintaan pengguna ikut gagal. Karena itu
    implementasi yang gagal menulis cukup mencatat galat ke log, bukan
    melempar pengecualian ke atas.
    """

    @abstractmethod
    def catat(self, catatan: CatatanTinjauan) -> None:
        """Tambahkan satu kejadian ke antrean. Tidak melempar galat I/O."""

    @abstractmethod
    def ringkas(self, batas_berulang: int = 10) -> RingkasanTinjauan:
        """Rekap antrean: jumlah total, per alasan, dan pertanyaan teratas."""


class OfficeDirectoryPort(ABC):
    """Kontrak akses data kantor pengadilan.

    Hanya ada satu metode karena yang dibutuhkan sistem memang satu kantor:
    kantor yang berwenang atas wilayah pengguna. Bila kelak aplikasi melayani
    beberapa wilayah, kontraknya menjadi `find_by_wilayah(...)` — dan perubahan
    itu hanya menyentuh adapter serta use case, bukan aturan domain.
    """

    @abstractmethod
    def kantor_utama(self) -> Kantor | None:
        """Kantor default, atau None bila data kantor belum tersedia.

        None adalah keadaan yang sah: deployment tanpa berkas kantor harus
        tetap berjalan, hanya tanpa arahan datang langsung. Mengembalikan
        kantor karangan akan lebih buruk daripada tidak ada arahan sama sekali.
        """
