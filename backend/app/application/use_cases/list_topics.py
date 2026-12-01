"""Application layer — use case: menampilkan katalog topik pendampingan."""

from __future__ import annotations

from app.application.dto import TopicDto
from app.domain.ports import FaqRepositoryPort


class ListTopicsUseCase:
    def __init__(self, faq_repository: FaqRepositoryPort) -> None:
        self._faq_repository = faq_repository

    def execute(self, limit: int | None = None) -> tuple[TopicDto, ...]:
        return tuple(
            TopicDto(
                intent=summary.intent,
                topic=summary.topic,
                question_count=summary.question_count,
                sample_question=summary.sample_question,
            )
            for summary in self._faq_repository.list_topics(limit)
        )

    def total_entries(self) -> int:
        """Jumlah entri topik, bukan jumlah kalimat.

        Dipisahkan dari total_utterances() karena kedua angka itu berbeda dan
        pernah tertukar di antarmuka: 18 adalah jumlah topik, sedangkan jumlah
        kalimat latih jauh lebih besar. Menamainya eksplisit mencegah
        kesalahan yang sama terulang.
        """
        return len(self._faq_repository.list_all())

    def total_utterances(self) -> int:
        """Jumlah seluruh kalimat di basis pengetahuan (pertanyaan + parafrase)."""
        return sum(entry.utterance_count for entry in self._faq_repository.list_all())
