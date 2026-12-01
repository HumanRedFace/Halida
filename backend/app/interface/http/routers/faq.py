"""Interface layer — router FAQ (tipis: hanya terjemahan HTTP ↔ use case)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from app.application.dto import AnswerDto
from app.application.use_cases.answer_faq import AnswerFaqUseCase, InvalidQuestionError
from app.application.use_cases.list_topics import ListTopicsUseCase
from app.domain.ports import FaqRepositoryPort
from app.infrastructure.ml.random_forest_classifier import ModelNotReadyError
from app.interface.http.dependencies import get_container, Container
from app.interface.http.schemas import (
    AnswerSectionResponse,
    ArahanKantorResponse,
    AskRequest,
    AskResponse,
    ErrorResponse,
    KantorResponse,
    TopicListResponse,
    TopicResponse,
)

router = APIRouter(prefix="/api/v1", tags=["faq"])


def _to_topic(item) -> TopicResponse:
    return TopicResponse(
        intent=item.intent,
        topic=item.topic,
        question_count=item.question_count,
        sample_question=item.sample_question,
    )


def _to_kantor(item) -> KantorResponse:
    return KantorResponse(
        id=item.id,
        nama=item.nama,
        jenis=item.jenis,
        alamat=item.alamat,
        alamat_singkat=item.alamat_singkat,
        kota=item.kota,
        provinsi=item.provinsi,
        koordinat=item.koordinat,
        tautan_rute=item.tautan_rute,
        tautan_peta=item.tautan_peta,
        foto=item.foto,
        foto_alt=item.foto_alt,
        kode_pos=item.kode_pos,
        jam_layanan=item.jam_layanan,
        telepon=item.telepon,
        tautan_telepon=item.tautan_telepon,
        catatan_jam=item.catatan_jam,
        catatan_kunjungan=item.catatan_kunjungan,
    )


def _to_arahan(item) -> ArahanKantorResponse:
    return ArahanKantorResponse(
        alasan=item.alasan,
        pesan=item.pesan,
        kantor=_to_kantor(item.kantor),
    )


def _to_response(answer: AnswerDto) -> AskResponse:
    return AskResponse(
        answer=answer.answer,
        intent=answer.intent,
        topic=answer.topic,
        confidence=answer.confidence,
        band=answer.band,
        is_fallback=answer.is_fallback,
        source_faq_id=answer.source_faq_id,
        alternatives=[_to_topic(item) for item in answer.alternatives],
        references=list(answer.references),
        sections=[
            AnswerSectionResponse(title=bagian.title, points=list(bagian.points))
            for bagian in answer.sections
        ],
        suggestions=list(answer.suggestions),
        social=answer.social,
        arahan_kantor=(
            _to_arahan(answer.arahan_kantor) if answer.arahan_kantor is not None else None
        ),
    )


@router.post(
    "/ask",
    response_model=AskResponse,
    responses={422: {"model": ErrorResponse}, 503: {"model": ErrorResponse}},
    summary="Ajukan pertanyaan pendampingan peradilan",
)
def ask(
    payload: AskRequest,
    container: Container = Depends(get_container),
) -> AskResponse:
    use_case: AnswerFaqUseCase = container.answer_use_case
    try:
        answer = use_case.execute(
            payload.question, payload.limit_alternatives, introduced=payload.introduced
        )
    except InvalidQuestionError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)
        ) from exc
    except ModelNotReadyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc
    return _to_response(answer)


@router.get(
    "/topics",
    response_model=TopicListResponse,
    summary="Daftar topik pendampingan yang tersedia",
)
def list_topics(container: Container = Depends(get_container)) -> TopicListResponse:
    use_case: ListTopicsUseCase = container.list_topics_use_case
    topics = use_case.execute()
    return TopicListResponse(
        total_topics=len(topics),
        total_utterances=use_case.total_utterances(),
        topics=[_to_topic(item) for item in topics],
    )


@router.get(
    "/faq/{faq_id}",
    response_model=TopicResponse,
    responses={404: {"model": ErrorResponse}},
    summary="Detail satu entri FAQ",
)
def get_faq(faq_id: str, container: Container = Depends(get_container)) -> TopicResponse:
    repository: FaqRepositoryPort = container.faq_repository
    entry = repository.get(faq_id)
    if entry is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Entri FAQ '{faq_id}' tidak ditemukan.",
        )
    return TopicResponse(
        intent=entry.intent,
        topic=entry.topic,
        question_count=entry.utterance_count,
        sample_question=entry.question,
    )
