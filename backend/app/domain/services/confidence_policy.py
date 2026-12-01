"""Domain layer — kebijakan keyakinan (confidence policy).

Memisahkan "seberapa yakin model" dari "apa yang boleh dilakukan sistem".
Angka ambang sengaja tidak ditanam di router maupun di model, sehingga
bisa diubah lewat konfigurasi tanpa menyentuh kode alur.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.domain.entities import ConfidenceBand, IntentPrediction


@dataclass(frozen=True, slots=True)
class ConfidenceThresholds:
    high: float = 0.65
    medium: float = 0.35

    def __post_init__(self) -> None:
        if not 0.0 < self.medium < self.high <= 1.0:
            raise ValueError("syarat: 0 < medium < high <= 1")


class ConfidencePolicy:
    """Menerjemahkan probabilitas menjadi keputusan penyajian jawaban."""

    def __init__(self, thresholds: ConfidenceThresholds | None = None) -> None:
        self._thresholds = thresholds or ConfidenceThresholds()

    @property
    def thresholds(self) -> ConfidenceThresholds:
        return self._thresholds

    def band(self, prediction: IntentPrediction) -> ConfidenceBand:
        confidence = prediction.confidence
        if confidence >= self._thresholds.high:
            return ConfidenceBand.HIGH
        if confidence >= self._thresholds.medium:
            return ConfidenceBand.MEDIUM
        return ConfidenceBand.LOW

    def should_show_direct_answer(self, prediction: IntentPrediction) -> bool:
        """Jawaban langsung hanya untuk keyakinan tinggi."""
        return self.band(prediction) is ConfidenceBand.HIGH

    def should_offer_alternatives(self, prediction: IntentPrediction) -> bool:
        """Keyakinan menengah: tampilkan jawaban + saran topik lain."""
        return self.band(prediction) is ConfidenceBand.MEDIUM
