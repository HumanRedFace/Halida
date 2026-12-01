"""Pemilih saran topik — dihitung seluruhnya dari basis pengetahuan.

Kenapa dipisahkan dari use case
------------------------------
Ketiga fungsi di sini murni membaca basis pengetahuan dan peringkat skor model.
Tidak ada keadaan, tidak ada keputusan menjawab: hanya "topik mana yang pantas
ditawarkan". Menumpuknya di `answer_faq.py` membuat berkas itu memuat urusan
penjawaban sekaligus urusan pemilihan saran.

Kenapa saran diambil dari skor model, bukan dari daftar default
---------------------------------------------------------------
Tanpa ini, setiap penolakan menawarkan tiga topik pertama basis pengetahuan —
"Syarat Gugatan", "Biaya Perkara", "Prodeo" — untuk pertanyaan apa pun, termasuk
pertanyaan perceraian. Pengguna yang menanyakan cerai lalu ditawari biaya
perkara akan menyimpulkan sistemnya tidak membaca pertanyaannya, padahal model
sudah menempatkan `perceraian` di peringkat atas daftar skor itu sendiri.

Model memberi skor untuk SEMUA kelas, jadi saran tetap ada meski keyakinan
rendah. Bila skor tidak tersedia, baru jatuh ke daftar default.
"""

from __future__ import annotations

from app.application.dto import TopicDto
from app.application.use_cases.pemetaan_jawaban import topik_ke_dto
from app.domain.entities import IntentPrediction, TopicSummary
from app.domain.ports import FaqRepositoryPort


class PemilihTopik:
    """Penghitung saran topik dari satu port basis pengetahuan."""

    def __init__(self, faq_repository: FaqRepositoryPort) -> None:
        self._repo = faq_repository

    def dari_skor(self, prediction: IntentPrediction, limit: int) -> tuple[TopicDto, ...]:
        """Topik dengan skor model tertinggi, selain intent yang sedang dijawab."""
        ringkas = {s.intent: s for s in self._repo.list_topics()}
        urut = [
            (intent, skor)
            for intent, skor in prediction.ranked(len(ringkas) or limit)
            if intent in ringkas
        ]
        if not urut:
            return self.teratas(limit)
        return tuple(topik_ke_dto(ringkas[intent]) for intent, _ in urut[:limit])

    def alternatif(self, prediction: IntentPrediction, limit: int) -> tuple[TopicDto, ...]:
        """Saran untuk jawaban yang disajikan dengan ragu.

        Intent yang sedang dijawab dibuang dari daftar: menawarkan "Biaya
        Perkara" sebagai alternatif ketika jawabannya sendiri soal biaya perkara
        hanya membingungkan.
        """
        intents = [
            intent
            for intent, _ in prediction.ranked(limit + 1)
            if intent != prediction.intent
        ]
        ringkas = {s.intent: s for s in self._repo.list_topics()}
        dipilih = [ringkas[intent] for intent in intents if intent in ringkas]
        return tuple(topik_ke_dto(s) for s in dipilih[:limit])

    def teratas(self, limit: int) -> tuple[TopicDto, ...]:
        """Cadangan terakhir: urutan bawaan basis pengetahuan."""
        return tuple(topik_ke_dto(s) for s in self._repo.list_topics(limit))

    def ringkasan(self, limit: int) -> tuple[TopicSummary, ...]:
        """Ringkasan mentah, dipakai penyusun penolakan sebagai cadangan."""
        return tuple(self._repo.list_topics(limit))


__all__ = ["PemilihTopik"]
