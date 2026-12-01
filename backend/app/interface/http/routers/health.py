"""Interface layer — health check."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from app.interface.http.dependencies import Container, get_container
from app.interface.http.schemas import HealthResponse

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse, summary="Status layanan & model")
def health(container: Container = Depends(get_container)) -> HealthResponse:
    classifier = container.classifier
    return HealthResponse(
        status="ok" if classifier.is_ready else "degraded",
        model_ready=classifier.is_ready,
        intents=len(classifier.labels) if classifier.is_ready else 0,
        # Dibaca dari properti classifier, bukan dari metadata mentah, agar
        # log startup dan isi endpoint tidak mungkin menampilkan angka berbeda.
        model_accuracy=classifier.evaluation_accuracy,
        total_entries=len(container.faq_repository.list_all()),
        version=container.settings.app_version,
    )
