"""Balasan non-FAQ: pesan sosial, pembuka tanpa topik, dan ajakan memilih topik.

Kenapa berkas terpisah
---------------------
Ketiganya berbagi satu sifat yang membedakannya dari jawaban FAQ: **bukan hasil
klasifikasi**. Sistem tahu persis apa yang dihadapinya — sapaan, ucapan terima
kasih, atau orang yang baru membuka mulut — sehingga tidak ada probabilitas yang
perlu dikomunikasikan. Itulah sebabnya `source_faq_id` selalu `None` dan pita
keyakinan dilaporkan HIGH: bukan karena yakin, tetapi karena tidak ada yang
ditebak.

Menyatukannya dengan `answer_faq.py` membuat perbedaan penting itu kabur —
berkas penjawaban berisi jalur "model memprediksi" dan jalur "model tidak
dipakai" sekaligus.

Modul ini tetap fungsi murni atas port yang disuntikkan: tidak menyimpan
keadaan, tidak menyentuh jaringan.
"""

from __future__ import annotations

import re

from app.application.dto import AnswerDto
from app.application.social_responses import SocialResponder
from app.application.use_cases.pemetaan_jawaban import jawaban_ke_dto
from app.application.use_cases.penolakan import PEMBUKA_TANPA_TOPIK
from app.domain.entities import Answer, ConfidenceBand, IntentPrediction
from app.domain.services.social_intent import (
    _ADDRESS_WORDS,
    _FILLER_WORDS,
    _OPENER_WORDS,
    SocialIntent,
)

# Kata ganti ditambahkan di sini, BUKAN ke `_OPENER_WORDS`: daftar itu dipakai
# pengenal sapaan, dan menambahkan "saya" ke sana akan membuat pesan "saya"
# tunggal dikenali sebagai sapaan — jelas keliru. Di konteks ini kata ganti
# memang tidak membawa topik apa pun, jadi ia layak diabaikan.
_KATA_GANTI = frozenset({"saya", "aku", "ane", "gua", "gue", "gw", "kami", "kita"})
OPENER_AND_GREETING: frozenset[str] = (
    _OPENER_WORDS | _ADDRESS_WORDS | _FILLER_WORDS | _KATA_GANTI
)

# Pemecah kata untuk pesan pembuka. Hanya huruf dan angka, seperti di
# domain_evidence, agar "tanya?" dan "tanya" sama-sama dikenali.
#
# Dipakai dengan `.split`, BUKAN `.findall`: pada kelas karakter ternegasi,
# findall mengembalikan PEMISAH-nya (" ", ","), bukan kata-katanya. Versi
# pertama memakai findall sehingga daftar katanya berisi spasi, dan setiap pesan
# pembuka dinilai "bukan pembuka" — fitur yang tidak pernah menyala.
_KATA_PEMBUKA = re.compile(r"[^\w]+", re.UNICODE)


def hanya_pembuka(teks: str) -> bool:
    """Benar bila pesan hanya berisi pembuka tanpa satu pun kata isi.

    "saya mau tanya" dan "mau nanya min" adalah niat bertanya yang belum lengkap
    — bukan pertanyaan di luar wilayah layanan. Bedanya penting: yang pertama
    harus disambut dengan tawaran topik, yang kedua baru ditolak.

    Diuji terhadap himpunan kata yang sama dengan pengenal sapaan
    (`OPENER_AND_GREETING`), sehingga tidak ada daftar kata kedua yang harus
    dipelihara terpisah.
    """
    kata = [k for k in _KATA_PEMBUKA.split(teks.lower()) if k]
    if len(kata) < 2:
        # Satu kata saja ("tanya") terlalu ambigu untuk disimpulkan; biarkan jalur
        # normal yang memutuskan.
        return False
    return all(k in OPENER_AND_GREETING for k in kata)


class PenjawabNonFaq:
    """Menyusun balasan untuk pesan yang bukan pertanyaan hukum."""

    def __init__(
        self,
        social_responder: SocialResponder,
        ambil_saran: callable,
    ) -> None:
        self._social = social_responder
        # `ambil_saran` = PemilihTopik.teratas. Disuntikkan, bukan diimpor
        # langsung, supaya modul ini tidak perlu tahu dari mana daftar topik
        # berasal (basis pengetahuan, cache, atau tiruan saat diuji).
        self._ambil_saran = ambil_saran

    def sapaan(
        self,
        sosial: SocialIntent,
        raw: str,
        limit_alternatives: int,
        introduced: bool,
    ) -> AnswerDto:
        """Balasan pesan sosial, dengan tawaran topik agar percakapan tidak buntu."""
        answer = Answer(
            answer=self._social.reply(sosial, raw, introduced=introduced),
            intent=None,
            topic=None,
            confidence=1.0,
            band=ConfidenceBand.HIGH,
            source_faq_id=None,
            alternatives=self._ambil_saran(limit_alternatives),
            references=(),
            social=sosial.value,
        )
        return jawaban_ke_dto(answer)

    def ajak_pilih_topik(
        self, prediction: IntentPrediction, limit_alternatives: int
    ) -> AnswerDto:
        """Sambutan untuk pesan pembuka tanpa topik ("saya mau tanya").

        Bukan penolakan dan bukan jawaban FAQ: `source_faq_id` tetap None
        sehingga antarmuka tidak menampilkan meter keyakinan. Pita dilaporkan
        HIGH karena ini bukan hasil tebakan model — sistem memang tahu pesan ini
        belum memuat topik, dan menyatakan itu secara jujur.

        `prediction` diterima tetapi tidak dipakai: tanda tangan ini sengaja
        dipertahankan agar pemanggil tidak perlu bercabang. Bila kelak sambutan
        ingin memakai skor model (mis. menyebut topik terdekat), nilainya sudah
        tersedia di sini.
        """
        del prediction
        answer = Answer(
            answer=PEMBUKA_TANPA_TOPIK,
            intent=None,
            topic=None,
            confidence=1.0,
            band=ConfidenceBand.HIGH,
            source_faq_id=None,
            alternatives=self._ambil_saran(limit_alternatives),
            references=(),
        )
        return jawaban_ke_dto(answer)


__all__ = ["PenjawabNonFaq", "hanya_pembuka"]
