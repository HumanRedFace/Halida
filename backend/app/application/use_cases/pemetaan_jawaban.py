"""Pemetaan entity → DTO untuk jawaban FAQ.

Kenapa dipisahkan dari use case
------------------------------
Pemetaan ini murni mekanis: tidak ada keputusan bisnis di dalamnya. Menaruhnya
di dalam `answer_faq.py` membuat berkas itu memuat tiga urusan sekaligus —
memilih jawaban, menyusun penolakan, dan mengubah bentuk data — sehingga setiap
tambah satu bidang DTO memaksa membuka berkas berisi aturan penjawaban.

Berkas ini tidak menyimpan keadaan dan tidak menyentuh port apa pun, jadi bisa
diuji tanpa satu pun tiruan (stub).
"""

from __future__ import annotations

from app.application.dto import AnswerDto, AnswerSectionDto, TopicDto
from app.application.kantor_dto import ArahanKantorDto, KantorDto
from app.domain.entities import Answer, TopicSummary
from app.domain.office import ArahanKantor, Kantor


def topik_ke_dto(ringkasan: TopicSummary) -> TopicDto:
    return TopicDto(
        intent=ringkasan.intent,
        topic=ringkasan.topic,
        question_count=ringkasan.question_count,
        sample_question=ringkasan.sample_question,
    )


def kantor_ke_dto(kantor: Kantor) -> KantorDto:
    """Petakan kantor domain → DTO.

    Ditulis sebagai pemetaan eksplisit, bukan `model_validate(kantor.__dict__)`.
    Alasannya: bila kelak field baru ditambahkan di domain tetapi lupa
    ditambahkan di sini, tes DTO akan gagal — sedangkan pemetaan otomatis akan
    diam-diam menyertakannya ke respons publik tanpa ada yang memutuskan.
    Untuk data yang tampil ke warga, "gagal berisik" lebih baik daripada
    "lolos diam-diam".
    """
    return KantorDto(
        id=kantor.id,
        nama=kantor.nama,
        jenis=kantor.jenis,
        alamat=kantor.alamat,
        alamat_singkat=kantor.alamat_singkat,
        kota=kantor.kota,
        provinsi=kantor.provinsi,
        koordinat=kantor.koordinat,
        tautan_rute=kantor.tautan_rute,
        tautan_peta=kantor.tautan_peta,
        foto=kantor.foto,
        foto_alt=kantor.foto_alt,
        kode_pos=kantor.kode_pos,
        jam_layanan=kantor.jam_layanan,
        telepon=kantor.telepon,
        tautan_telepon=kantor.tautan_telepon,
        catatan_jam=kantor.catatan_jam,
        catatan_kunjungan=kantor.catatan_kunjungan,
    )


def arahan_ke_dto(arahan: ArahanKantor) -> ArahanKantorDto:
    return ArahanKantorDto(
        alasan=arahan.alasan,
        pesan=arahan.pesan,
        kantor=kantor_ke_dto(arahan.kantor),
    )


def jawaban_ke_dto(answer: Answer) -> AnswerDto:
    """Entity jawaban → DTO, termasuk rincian berbutir dan arahan kantor."""
    return AnswerDto(
        answer=answer.answer,
        intent=answer.intent,
        topic=answer.topic,
        confidence=round(answer.confidence, 4),
        band=answer.band.value,
        is_fallback=answer.is_fallback,
        source_faq_id=answer.source_faq_id,
        alternatives=tuple(topik_ke_dto(item) for item in answer.alternatives),
        references=tuple(answer.references),
        sections=tuple(
            AnswerSectionDto(title=bagian.title, points=tuple(bagian.points))
            for bagian in answer.sections
        ),
        # Dua saran teratas dipakai antarmuka sebagai tombol cepat setelah jawaban.
        suggestions=tuple(item.sample_question for item in answer.alternatives[:2]),
        social=answer.social,
        arahan_kantor=(
            arahan_ke_dto(answer.arahan_kantor) if answer.arahan_kantor is not None else None
        ),
    )


__all__ = ["arahan_ke_dto", "jawaban_ke_dto", "kantor_ke_dto", "topik_ke_dto"]
