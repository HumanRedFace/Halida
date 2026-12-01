"""Application layer — use case: menerima umpan balik atas satu jawaban.

Kenapa umpan balik dipisah dari use case jawaban?
    Menjawab dan menilai adalah dua peristiwa berbeda yang terjadi pada waktu
    berbeda. Menggabungkannya berarti permintaan jawaban harus menunggu
    penilaian yang belum tentu datang, atau use case jawaban menyimpan state
    percakapan yang sengaja dihindari (endpoint ini tanpa sesi).

    Dipisah juga membuat penilaian dapat diuji sendiri, tanpa model dan tanpa
    basis pengetahuan.

Batas kejujuran
    Umpan balik tidak mengubah jawaban yang sudah tampil, dan tidak menjadi
    pelatihan otomatis. Ia hanya menandai kejadian untuk ditinjau manusia.
    Sistem yang belajar sendiri dari tombol "tidak membantu" tanpa kurasi akan
    menurunkan mutu jawaban hukum — dan itu berbahaya.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.ports import ReviewQueuePort
from app.domain.review import AlasanTinjauan, CatatanTinjauan


@dataclass(frozen=True, slots=True)
class PenilaianDto:
    """Hasil pencatatan umpan balik."""

    diterima: bool
    pesan: str


class KirimUmpanBalikUseCase:
    """Catat penilaian pengguna atas satu jawaban ke antrean tinjauan."""

    def __init__(
        self,
        review_queue: ReviewQueuePort | None,
        *,
        simpan_teks: bool = False,
    ) -> None:
        self._review_queue = review_queue
        self._simpan_teks = simpan_teks

    def execute(
        self,
        pertanyaan: str,
        *,
        membantu: bool,
        intent: str | None = None,
        topik: str | None = None,
        keyakinan: float = 0.0,
        pita: str = "",
    ) -> PenilaianDto:
        """Simpan satu penilaian.

        Bila antrean tidak tersedia (pemakaian pustaka, pengujian), hasilnya
        tetap "diterima" dengan pesan yang jujur: penilaian tidak tersimpan.
        Mengembalikan galat akan membuat antarmuka menampilkan kegagalan yang
        tidak dapat dilakukan apa-apa oleh pengguna.
        """
        if not pertanyaan.strip():
            return PenilaianDto(diterima=False, pesan="Pertanyaan yang dinilai kosong.")

        alasan = (
            AlasanTinjauan.DINILAI_MEMBANTU if membantu else AlasanTinjauan.DINILAI_TIDAK_MEMBANTU
        )

        if self._review_queue is None:
            return PenilaianDto(
                diterima=False,
                pesan="Antrean tinjauan tidak aktif; penilaian tidak tersimpan.",
            )

        self._review_queue.catat(
            CatatanTinjauan.sekarang(
                alasan,
                pertanyaan,
                intent=intent,
                topik=topik,
                keyakinan=keyakinan,
                pita=pita,
                simpan_teks=self._simpan_teks,
            )
        )
        return PenilaianDto(
            diterima=True,
            pesan="Terima kasih. Penilaian Anda membantu perbaikan jawaban berikutnya.",
        )
