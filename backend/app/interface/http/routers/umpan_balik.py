"""Interface layer — router umpan balik & rekap antrean tinjauan.

Dua endpoint, dua audiens berbeda:

    POST /api/v1/feedback        dipakai antarmuka pengguna (tombol penilaian)
    GET  /api/v1/review/summary  dipakai panitia/pengembang — default MATI

Endpoint rekap sengaja tidak aktif secara bawaan. Ia membuka informasi tentang
pertanyaan warga (jumlah, alasan, sidik pertanyaan), dan deployment publik tidak
boleh tanpa sengaja mempublikasikannya. Untuk menyalakannya:

    FAQ_REVIEW_ENDPOINT_AKTIF=true ./run_backend.sh
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.use_cases.baca_metrik import BacaMetrikUseCase
from app.application.use_cases.kirim_umpan_balik import KirimUmpanBalikUseCase
from app.interface.http.dependencies import Container, get_container
from app.interface.http.schemas import (
    ConfidenceIntervalResponse,
    ErrorResponse,
    FeedbackRequest,
    FeedbackResponse,
    ModelMetricsResponse,
    ReviewSummaryResponse,
)

router = APIRouter(prefix="/api/v1", tags=["feedback"])


@router.post(
    "/feedback",
    response_model=FeedbackResponse,
    summary="Nilai satu jawaban (membantu / tidak membantu)",
)
def kirim_umpan_balik(
    payload: FeedbackRequest,
    container: Container = Depends(get_container),
) -> FeedbackResponse:
    use_case = KirimUmpanBalikUseCase(
        container.review_queue,
        simpan_teks=container.settings.simpan_teks_tinjauan,
    )
    hasil = use_case.execute(
        payload.question,
        membantu=payload.helpful,
        intent=payload.intent,
        topik=payload.topic,
        keyakinan=payload.confidence,
        pita=payload.band,
    )
    return FeedbackResponse(accepted=hasil.diterima, message=hasil.pesan)


@router.get(
    "/metrics",
    response_model=ModelMetricsResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Metrik model, dibaca dari artifacts/metrics.json",
)
def metrik_model(container: Container = Depends(get_container)) -> ModelMetricsResponse:
    """Sajikan angka hasil pelatihan untuk panel Metrik.

    404 bila berkas metrik tidak ada — antarmuka lalu menampilkan status "belum
    ada" alih-alih mengarang angka. Endpoint ini publik karena isinya sama
    dengan yang memang ditampilkan di halaman Metrik; tidak ada data pribadi.
    """
    use_case = BacaMetrikUseCase(
        metrics_path=container.settings.artifact_path.parent / "metrics.json",
        data_path=container.settings.data_path,
    )
    metrik = use_case.execute()
    if metrik is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Metrik model belum tersedia. Jalankan pelatihan lebih dulu.",
        )

    return ModelMetricsResponse(
        scenario=metrik.skenario,
        accuracy=metrik.akurasi,
        macro_f1=metrik.macro_f1,
        cv_macro_f1_mean=metrik.cv_macro_f1_mean,
        cv_macro_f1_std=metrik.cv_macro_f1_std,
        test_size=metrik.jumlah_uji,
        interval=(
            ConfidenceIntervalResponse(bawah=metrik.selang.bawah, atas=metrik.selang.atas)
            if metrik.selang
            else None
        ),
        comparators=dict(metrik.pembanding),
        topic_count=metrik.jumlah_topik,
        curated_utterances=metrik.jumlah_kalimat_kurasi,
        training_rows=metrik.jumlah_baris_latih,
        source=metrik.sumber,
    )


@router.get(
    "/review/summary",
    response_model=ReviewSummaryResponse,
    summary="Rekap antrean tinjauan (default mati; lihat FAQ_REVIEW_ENDPOINT_AKTIF)",
)
def rekap_tinjauan(container: Container = Depends(get_container)) -> ReviewSummaryResponse:
    if not container.settings.review_endpoint_aktif:
        # 404, bukan 403: endpoint yang tidak diaktifkan memang tidak ada bagi
        # pemanggil luar. Menjawab 403 justru memberi tahu bahwa ia ada.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")

    rekap = container.review_queue.ringkas(batas_berulang=20)
    return ReviewSummaryResponse(
        total=rekap.total,
        per_alasan=dict(rekap.per_alasan),
        pertanyaan_berulang=[
            {"sidik": sidik, "jumlah": jumlah} for sidik, jumlah in rekap.pertanyaan_berulang
        ],
        teks_disimpan=container.settings.simpan_teks_tinjauan,
    )
