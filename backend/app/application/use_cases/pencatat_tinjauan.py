"""Pencatat tinjauan — jembatan antara use case dan antrean tinjauan.

Kenapa dipisahkan dari use case
------------------------------
Pencatatan punya satu aturan yang mudah dilanggar dan mahal akibatnya:
**kegagalan mencatat tidak boleh menggagalkan jawaban pengguna.** Warga yang
bertanya berhak mendapat jawaban meski berkas antrean penuh atau tidak bisa
ditulis. Aturan itu lebih mudah dijaga bila hidup di satu tempat, bukan
tersebar di beberapa cabang `if` dalam alur penjawaban.

Alasan kedua: `PenyusunPenolakan` perlu tahu "catat penolakan ini", tetapi tidak
perlu tahu kosakata `AlasanTinjauan`. Pemetaan ke enum domain tetap terjadi di
sini, sehingga penyusun teks tidak ikut bergantung pada kosakata pelaporan.
"""

from __future__ import annotations

from typing import Callable

from app.domain.entities import FaqEntry, IntentPrediction
from app.domain.ports import ReviewQueuePort
from app.domain.review import AlasanTinjauan, CatatanTinjauan
from app.domain.services.confidence_policy import ConfidencePolicy


class PencatatTinjauan:
    """Menulis kejadian ke antrean tinjauan, bila antrean tersedia."""

    def __init__(
        self,
        review_queue: ReviewQueuePort | None,
        policy: ConfidencePolicy,
        simpan_teks: bool,
    ) -> None:
        self._review_queue = review_queue
        self._policy = policy
        self._simpan_teks = simpan_teks

    def catat(
        self,
        alasan: AlasanTinjauan,
        pertanyaan: str,
        *,
        prediction: IntentPrediction,
        faq: FaqEntry | None = None,
        pita: str = "",
    ) -> None:
        """Simpan satu kejadian tinjauan.

        Hanya pertanyaan yang benar-benar bermakna yang dicatat — pesan kosong
        atau hanya tanda baca bukan bahan tinjauan, dan memenuhinya dengan
        sampah membuat antrean tidak lagi bisa dipercaya sebagai daftar kerja.

        `pita` diisi pemanggil bila ia sudah tahu pita yang ditampilkan; bila
        kosong, pita dihitung ulang dari kebijakan. Tanpa argumen ini, catatan
        "tentative" akan tersimpan dengan pita "low" — angka yang membingungkan
        saat ditinjau nanti.
        """
        if self._review_queue is None or not pertanyaan.strip():
            return
        self._review_queue.catat(
            CatatanTinjauan.sekarang(
                alasan,
                pertanyaan,
                intent=prediction.intent or None,
                topik=faq.topic if faq else None,
                keyakinan=prediction.confidence,
                pita=pita or self._policy.band(prediction).value,
                simpan_teks=self._simpan_teks,
            )
        )

    def tolak(self, *, pertanyaan: str, prediction: IntentPrediction) -> None:
        """Adaptor sempit untuk `PenyusunPenolakan`: penolakan selalu tanpa bukti."""
        self.catat(
            AlasanTinjauan.DITOLAK_TANPA_BUKTI,
            pertanyaan,
            prediction=prediction,
        )


# Tanda tangan `simpan_teks` yang diharapkan `CatatanTinjauan`. Didaftarkan di
# sini supaya perubahan bentuknya ketahuan saat berkas ini dibaca, bukan saat
# antrean dipanggil di tengah permintaan pengguna.
PenyimpanTeks = Callable[[], bool]


__all__ = ["PencatatTinjauan", "PenyimpanTeks"]
