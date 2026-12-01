"""Penjawab pertanyaan kantor — lokasi, alamat, dan jam layanan.

Kenapa dipisahkan
-----------------
Pertanyaan kantor bukan pertanyaan hukum: jawabannya tidak berasal dari basis
pengetahuan FAQ dan tidak pernah berupa tebakan. Data kantor dibaca dari satu
berkas yang isinya alamat, koordinat, dan tautan peta yang sudah jadi. Karena
itu jalurnya berbeda secara mendasar dari penjawaban FAQ, dan menaruhnya di
berkas yang sama dengan mesin penjawaban membuat perbedaan itu kabur.

Aturan yang dijaga modul ini: **lebih baik tidak menjawab daripada mengarang.**
Bila berkas kantor tidak ada atau tidak terbaca, `jawab()` mengembalikan `None`
dan pemanggil melanjutkan ke jalur normal. Petugas pengadilan yang alamatnya
salah lebih berbahaya daripada sistem yang mengaku belum tahu.
"""

from __future__ import annotations

from typing import Callable

from app.application.dto import AnswerDto
from app.application.use_cases.pemetaan_jawaban import jawaban_ke_dto
from app.domain.entities import Answer, ConfidenceBand, IntentPrediction
from app.domain.office import Kantor
from app.domain.ports import OfficeDirectoryPort
from app.domain.services import office_guidance
from app.domain.services.domain_evidence import DomainEvidence
from app.domain.services.office_guidance import JenisPertanyaanKantor, kenali
from app.domain.services.confidence_policy import ConfidencePolicy


class PenjawabKantor:
    """Menyusun jawaban lokasi/jam kantor dari data kantor yang terverifikasi."""

    def __init__(
        self,
        office_directory: OfficeDirectoryPort | None,
        ambil_saran: Callable[[int], tuple],
        policy: ConfidencePolicy,
    ) -> None:
        self._office_directory = office_directory
        self._ambil_saran = ambil_saran
        self._policy = policy
        self._tercache: Kantor | None = None
        self._sudah_membaca = False

    def kantor(self) -> Kantor | None:
        """Kantor utama, dibaca sekali per instance.

        Adapter JSON sudah menyimpan hasil bacaan, tetapi cache di sini mencegah
        pemanggilan berulang pada setiap penolakan bila kelak adapter diganti
        dengan yang membaca jaringan atau basis data.
        """
        if self._office_directory is None:
            return None
        if not self._sudah_membaca:
            self._tercache = self._office_directory.kantor_utama()
            self._sudah_membaca = True
        return self._tercache

    def coba(
        self,
        raw: str,
        bukti: DomainEvidence,
        prediction: IntentPrediction,
        limit_alternatives: int,
    ) -> AnswerDto | None:
        """Jawab pertanyaan lokasi/jam kantor bila memang itu maksudnya.

        Dipanggil SETELAH bukti domain dinilai, bukan sebelumnya. Urutan ini
        penting dan ditemukan lewat tes yang gagal: "Saya mau mengajukan gugatan
        cerai, ke pengadilan mana?" memuat frasa lokasi, padahal itu pertanyaan
        HUKUM — jawabannya ada di topik perceraian (pengadilan agama bagi yang
        beragama Islam, negeri bagi yang lain), bukan di peta. Karena itu, bila
        pertanyaan jelas menunjuk topik yang ada dan modelnya cukup yakin, jalur
        FAQ yang menang dan `None` dikembalikan.

        Aturan urutan ini tinggal di sini, bukan di use case, karena ia hanya
        masuk akal bila dibaca bersama `jawab()` di bawahnya.
        """
        jenis = kenali(raw)
        if jenis is JenisPertanyaanKantor.BUKAN:
            return None
        if (
            bukti.dari_kata_kunci
            and prediction.confidence >= self._policy.thresholds.medium
        ):
            return None
        return self.jawab(jenis, limit_alternatives)

    def jawab(
        self, jenis: JenisPertanyaanKantor, limit_alternatives: int
    ) -> AnswerDto | None:
        """Jawab pertanyaan lokasi/jam kantor. `None` bila data kantor tiada.

        `jawaban_ke_dto` dipanggil di sini, bukan `office_guidance.bangun`
        saja, karena pemanggil membutuhkan `AnswerDto` yang siap dikirim.
        """
        kantor = self.kantor()
        if kantor is None:
            return None

        if jenis is JenisPertanyaanKantor.JAM:
            pesan = office_guidance.pesan_jam(kantor)
        else:
            pesan = office_guidance.pesan_lokasi(kantor)

        # Pita HIGH dan `source_faq_id=None`: ini bukan hasil tebakan model, dan
        # bukan pula jawaban FAQ. Antarmuka tidak menampilkan meter keyakinan
        # untuk jawaban seperti ini karena tidak ada ketidakpastian yang perlu
        # dikomunikasikan — lokasi kantor bukan soal probabilitas.
        answer = Answer(
            answer=pesan,
            intent=None,
            topic=kantor.nama,
            confidence=1.0,
            band=ConfidenceBand.HIGH,
            source_faq_id=None,
            alternatives=self._ambil_saran(limit_alternatives),
            references=(),
            arahan_kantor=office_guidance.bangun(kantor, jenis.value, pesan),
        )
        return jawaban_ke_dto(answer)


__all__ = ["PenjawabKantor"]
