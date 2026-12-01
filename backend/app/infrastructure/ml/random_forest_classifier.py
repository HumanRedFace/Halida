"""Infrastructure layer — implementasi IntentClassifierPort dengan TF-IDF + Random Forest.

Tanggung jawab tunggal berkas ini:
  * memuat artefak model yang sudah dilatih dari disk
  * mengubah teks menjadi prediksi (`IntentPrediction`)

Pelatihan TIDAK ada di sini (lihat training/train_model.py) supaya proses
runtime tidak pernah menanggung biaya fitting.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Sequence

import joblib

from app.domain.entities import IntentPrediction
from app.domain.ports import IntentClassifierPort
from app.domain.services.text_normalizer import TextNormalizer

LOGGER = logging.getLogger(__name__)


class ModelNotReadyError(RuntimeError):
    """Artefak model belum tersedia di disk."""


class RandomForestIntentClassifier(IntentClassifierPort):
    """Adapter TF-IDF + Random Forest.

    Artefak yang diharapkan (satu bundel `.joblib`):
        pipeline : Pipeline terlatih penuh (FeatureUnion TF-IDF + classifier)
        labels   : daftar intent (urutan sesuai `model.classes_`)
        metadata : dict berisi metrik evaluasi & versi

    Seluruh pipeline disimpan, bukan vectorizer dan model secara terpisah.
    Dengan fitur gabungan kata + karakter, menyimpan terpisah lalu merangkai
    ulang di runtime membuka peluang urutan/kombinasi yang tidak sinkron.
    """

    def __init__(
        self,
        artifact_path: Path,
        normalizer: TextNormalizer,
        *,
        eager_load: bool = False,
    ) -> None:
        self._artifact_path = Path(artifact_path)
        self._normalizer = normalizer
        self._pipeline = None
        self._labels: tuple[str, ...] = ()
        self._metadata: dict = {}
        if eager_load:
            self.warm_up()

    # ------------------------------------------------------------------ port
    def warm_up(self) -> None:
        if self._pipeline is not None:
            return
        if not self._artifact_path.exists():
            raise ModelNotReadyError(
                f"Artefak model tidak ditemukan di {self._artifact_path}. "
                "Jalankan `python -m training.train_model` lebih dulu."
            )
        bundle = joblib.load(self._artifact_path)
        self._pipeline = bundle["pipeline"]
        self._labels = tuple(bundle["labels"])
        self._metadata = dict(bundle.get("metadata", {}))
        LOGGER.info(
            "Model dimuat dari %s (%d intent, akurasi uji %.3f)",
            self._artifact_path,
            len(self._labels),
            self.evaluation_accuracy,
        )

    def classify(self, text: str) -> IntentPrediction:
        self.warm_up()

        prepared = self._normalizer.normalize(text)
        probabilities = self._pipeline.predict_proba([prepared])[0]

        scores = {
            label: float(prob)
            for label, prob in zip(self._pipeline.classes_, probabilities, strict=True)
        }
        best_intent = max(scores, key=scores.__getitem__)
        return IntentPrediction(
            intent=best_intent,
            confidence=scores[best_intent],
            scores=scores,
        )

    @property
    def labels(self) -> Sequence[str]:
        if not self._labels:
            self.warm_up()
        return self._labels

    @property
    def is_ready(self) -> bool:
        return self._pipeline is not None

    # -------------------------------------------------------------- diagnosa
    @property
    def metadata(self) -> dict:
        return dict(self._metadata)

    @property
    def evaluation_accuracy(self) -> float:
        """Akurasi uji yang tercatat di artefak, atau 0.0 bila tidak ada.

        Satu-satunya tempat membaca angka ini. Sebelumnya jalur log memakai
        `metadata["accuracy"]` sementara endpoint /health memakai
        `metadata["heldout_metrics"]["accuracy"]`; karena kunci pertama tidak
        pernah ada, log startup mencetak 0.000 padahal model nyatanya 0,722.
        """
        metrics = self._metadata.get("heldout_metrics") or {}
        return float(metrics.get("accuracy", 0.0))
