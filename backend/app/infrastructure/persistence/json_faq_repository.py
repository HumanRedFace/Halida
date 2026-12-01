"""Infrastructure layer — repositori FAQ berbasis JSON.

Memilih JSON (bukan database) karena basis pengetahuan FAQ besifat
kurasi manual, versinya ikut repository, dan tidak butuh transaksi.
Bila kelak butuh CRUD, cukup buat adapter baru yang memenuhi port yang sama.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Sequence

from app.domain.entities import AnswerSection, FaqEntry, TopicSummary
from app.domain.ports import FaqRepositoryPort

LOGGER = logging.getLogger(__name__)


class JsonFaqRepository(FaqRepositoryPort):
    def __init__(self, data_path: Path) -> None:
        self._data_path = Path(data_path)
        self._entries: tuple[FaqEntry, ...] = ()
        self._by_id: dict[str, FaqEntry] = {}
        self._by_intent: dict[str, FaqEntry] = {}

    def load(self) -> None:
        raw = json.loads(self._data_path.read_text(encoding="utf-8"))
        entries = [
            FaqEntry(
                id=item["id"],
                topic=item["topic"],
                intent=item["intent"],
                question=item["question"],
                answer=item["answer"],
                keywords=tuple(item.get("keywords", ())),
                variants=tuple(item.get("variants", ())),
                references=tuple(item.get("references", ())),
                sections=tuple(
                    AnswerSection(
                        title=bagian["title"],
                        points=tuple(bagian["points"]),
                    )
                    for bagian in item.get("sections", ())
                ),
            )
            for item in raw["entries"]
        ]
        self._entries = tuple(entries)
        self._by_id = {entry.id: entry for entry in entries}
        self._by_intent = {entry.intent: entry for entry in entries}
        LOGGER.info("Repositori FAQ dimuat: %d entri dari %s", len(entries), self._data_path)

    def get(self, faq_id: str) -> FaqEntry | None:
        return self._by_id.get(faq_id)

    def get_by_intent(self, intent: str) -> FaqEntry | None:
        return self._by_intent.get(intent)

    def list_all(self) -> Sequence[FaqEntry]:
        return self._entries

    def list_topics(self, limit: int | None = None) -> Sequence[TopicSummary]:
        summaries = [
            TopicSummary(
                intent=entry.intent,
                topic=entry.topic,
                question_count=entry.utterance_count,
                sample_question=entry.question,
            )
            for entry in self._entries
        ]
        return summaries[:limit] if limit else summaries
