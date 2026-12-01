"""Interface layer — dependency provider (composition root HTTP).

Satu-satunya tempat yang merangkai implementasi konkret menjadi use case.
Router tidak pernah meng-instansiasi kelas infrastructure sendiri.
"""

from __future__ import annotations

from functools import lru_cache

from app.application.use_cases.answer_faq import AnswerFaqUseCase
from app.application.use_cases.list_topics import ListTopicsUseCase
from app.domain.services.confidence_policy import ConfidencePolicy, ConfidenceThresholds
from app.domain.services.text_normalizer import NormalizationConfig, TextNormalizer
from app.infrastructure.config.settings import Settings, get_settings
from app.infrastructure.config.vocabulary import load_vocabulary
from app.infrastructure.ml.random_forest_classifier import RandomForestIntentClassifier
from app.infrastructure.persistence.json_faq_repository import JsonFaqRepository
from app.infrastructure.persistence.json_office_directory import JsonOfficeDirectory
from app.infrastructure.persistence.jsonl_review_queue import JsonlReviewQueue


class Container:
    """Wadah dependensi. Dipakai ulang sepanjang siklus hidup aplikasi."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

        # Kosakata untuk koreksi typo dibangun dari basis pengetahuan, bukan
        # dari kamus umum. Urutannya penting: repository dimuat lebih dulu agar
        # normalizer memakai kosakata yang sama dengan saat pelatihan model.
        self.faq_repository = JsonFaqRepository(settings.data_path)
        self.faq_repository.load()

        vocabulary = load_vocabulary(settings.data_path)
        self.normalizer = TextNormalizer(
            NormalizationConfig(fuzzy_vocabulary=vocabulary)
        )

        self.classifier = RandomForestIntentClassifier(
            artifact_path=settings.artifact_path,
            normalizer=self.normalizer,
            eager_load=False,
        )

        self.policy = ConfidencePolicy(
            ConfidenceThresholds(
                high=settings.confidence_high,
                medium=settings.confidence_medium,
            )
        )

        # Antrean tinjauan selalu dipasang (menulis berkas lokal, biaya kecil),
        # tetapi teks pertanyaan hanya ikut tersimpan bila diaktifkan sadar.
        # Endpoint rekapnya terpisah dan default mati — lihat Settings.
        self.review_queue = JsonlReviewQueue(settings.review_queue_path)

        # Direktori kantor: dipakai saat penolakan dan saat warga menanyakan
        # lokasi/jam layanan. Bila berkasnya hilang, adapter mengembalikan None
        # dan aplikasi tetap berjalan tanpa kartu alamat.
        self.office_directory = JsonOfficeDirectory(settings.office_path)

        self.answer_use_case = AnswerFaqUseCase(
            classifier=self.classifier,
            faq_repository=self.faq_repository,
            normalizer=self.normalizer,
            policy=self.policy,
            review_queue=self.review_queue,
            simpan_teks_tinjauan=settings.simpan_teks_tinjauan,
            office_directory=self.office_directory,
        )
        self.list_topics_use_case = ListTopicsUseCase(faq_repository=self.faq_repository)

    def warm_up(self) -> None:
        self.classifier.warm_up()


@lru_cache(maxsize=1)
def get_container() -> Container:
    return Container(get_settings())
