"""Penyusun penolakan: jawaban jujur saat pertanyaan tidak dapat dipetakan.

Kenapa dipisahkan dari use case
------------------------------
Penolakan punya aturan sendiri yang cukup banyak — rotasi teks, pencatatan
antrean tinjauan, pemilihan saran topik dari skor, dan penyertaan arahan kantor
dengan sebab yang berbeda-beda. Menumpuk semuanya di `answer_faq.py` membuat
berkas itu berisi dua urusan: memilih jawaban dan menyusun penolakan.

Modul ini TIDAK memutuskan kapan menolak. Itu tetap keputusan use case, karena
hanya use case yang melihat bukti domain dan keyakinan model. Di sini hanya
"bagaimana penolakan ditulis".

Keadaan yang disimpan
---------------------
Satu penghitung putaran. Ia sengaja hidup di objek ini, yang umurnya sama dengan
proses layanan, supaya warga yang bertanya berturut-turut melihat kalimat
pembuka yang bergilir — bukan kalimat pertama setiap kali. Penghitung dipakai
bergiliran, bukan acak, agar pengujian tetap dapat diulang.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from app.application.dto import AnswerDto
from app.application.use_cases.pemetaan_jawaban import jawaban_ke_dto, topik_ke_dto
from app.domain.entities import Answer, ConfidenceBand, IntentPrediction, TopicSummary
from app.domain.office import ArahanKantor, Kantor
from app.domain.services import office_guidance

# Pembuka jawaban ragu-ragu. Ditempatkan SEBELUM jawaban kurasi, tidak
# menggantikannya: pengguna tetap menerima isi yang benar, tetapi tahu bahwa
# sistem sedang menebak topiknya. Untuk layanan yang menyangkut hak orang,
# menyembunyikan keraguan lebih berbahaya daripada mengakuinya.
PEMBUKA_RAGU = (
    "Sepertinya Anda menanyakan topik “{topik}”. Berikut penjelasannya — bila "
    "yang Anda maksud topik lain, silakan pilih dari daftar di bawah."
)

# Empat rumusan untuk keadaan yang sama, diputar bergiliran.
#
# Kenapa lebih dari satu?
#   Satu teks berarti warga yang bertanya tiga kali membaca kalimat yang sama
#   persis tiga kali. Itu sinyal paling kuat bahwa yang menjawab adalah mesin,
#   dan pada layanan bantuan hukum sinyal itu mengurangi kepercayaan pada
#   jawaban yang sebenarnya benar.
#
# Kenapa diputar, bukan dipilih acak?
#   Acak membuat pengujian rapuh dan membuat dua pengguna dengan pertanyaan sama
#   mendapat balasan berbeda tanpa alasan. Putaran bergiliran memberi variasi
#   antar-giliran percakapan sambil tetap dapat diprediksi saat diuji.
FALLBACK_ANSWERS = (
    (
        "Maaf, pertanyaan Anda belum dapat saya petakan ke topik pendampingan "
        "yang tersedia. Silakan pilih salah satu topik di bawah, atau hubungi "
        "petugas pengadilan / layanan bantuan hukum setempat untuk arahan langsung."
    ),
    (
        "Saya belum menemukan topik yang cocok untuk pertanyaan itu. Boleh "
        "diperjelas — misalnya jenis perkaranya (perdata, pidana, keluarga) atau "
        "tahap yang sedang Anda hadapi? Topik di bawah juga bisa menjadi titik mulai."
    ),
    (
        "Pertanyaan ini di luar cakupan materi yang saya dampingi, jadi saya "
        "tidak akan menebak jawabannya. Silakan pilih topik terdekat di bawah, "
        "atau sampaikan langsung kepada petugas pengadilan agar tidak keliru."
    ),
    (
        "Untuk pertanyaan tersebut saya belum punya rujukan yang dapat "
        "dipertanggungjawabkan, dan saya memilih tidak mengarang. Silakan pilih "
        "topik di bawah, atau hubungi Posbakum / petugas pengadilan setempat."
    ),
)

# Teks pertama dipertahankan sebagai rujukan untuk pengujian dan dokumentasi.
FALLBACK_ANSWER = FALLBACK_ANSWERS[0]

# Pembuka tanpa isi ("saya mau tanya", "mau nanya min"). Ini BUKAN penolakan:
# pengguna jelas bermaksud bertanya, hanya belum menyebutkan topiknya. Menjawab
# dengan teks penolakan di sini adalah kesalahan nada — sistem menolak orang yang
# baru membuka mulut. Yang benar: sambut, lalu tawarkan topik.
PEMBUKA_TANPA_TOPIK = (
    "Tentu, silakan. Saya belum menangkap topik yang Anda maksud, jadi saya "
    "tampilkan topik yang tersedia — pilih salah satu, atau tulis pertanyaan "
    "lengkap Anda (misalnya: “apa syarat mengajukan gugatan cerai?”)."
)



@dataclass(frozen=True, slots=True)
class PermintaanPenolakan:
    """Seluruh masukan satu penolakan, dikumpulkan agar tidak jadi 7 parameter.

    `alasan` tidak pernah sampai ke pengguna. Ia ada untuk log, antrean
    tinjauan, dan pengujian — supaya "ditolak karena di luar wilayah" dapat
    dibedakan dari "ditolak karena topiknya belum punya jawaban".
    """

    prediction: IntentPrediction
    band: ConfidenceBand
    limit_alternatives: int
    pertanyaan: str
    alasan: str = ""
    di_luar_wilayah: bool = False


class PenyusunPenolakan:
    """Merakit teks penolakan beserta saran topik dan arahan kantor."""

    def __init__(
        self,
        ambil_kantor: Callable[[], Kantor | None],
        catat_tinjauan: Callable[..., None],
        saran_topik: Callable[[IntentPrediction, int], tuple],
        daftar_topik: Callable[[int], tuple[TopicSummary, ...]] | None = None,
    ) -> None:
        self._ambil_kantor = ambil_kantor
        self._catat_tinjauan = catat_tinjauan
        self._saran_topik = saran_topik
        self._daftar_topik = daftar_topik
        self._putaran = 0

    def susun(self, permintaan: PermintaanPenolakan) -> AnswerDto:
        """Bangun jawaban penolakan lengkap.

        Penolakan SELALU dicatat ke antrean tinjauan bila antrean tersedia:
        inilah daftar pertanyaan nyata yang belum terlayani, dan tanpanya
        penambahan kata kunci serta topik hanya menebak.
        """
        self._catat_tinjauan(
            pertanyaan=permintaan.pertanyaan, prediction=permintaan.prediction
        )

        # Ambil putaran lalu majukan. Penambahan dilakukan di sini supaya setiap
        # penolakan — dari jalur mana pun — ikut memutar teks, dan tidak ada
        # jalur yang terlewat.
        teks = FALLBACK_ANSWERS[self._putaran % len(FALLBACK_ANSWERS)]
        self._putaran += 1

        # Setiap penolakan disertai jalan keluar yang nyata: alamat kantor dan
        # tautan rute. Tanpa ini, warga yang pertanyaannya tidak terpetakan hanya
        # menerima "maaf" dan tiga saran topik — dan sebagian memilih menutup
        # halaman, padahal jawabannya ada di kantor.
        arahan = self._arahan(permintaan.di_luar_wilayah)
        if arahan is not None:
            teks = f"{teks}\n\n{arahan.pesan}"

        answer = Answer(
            answer=teks,
            intent=None,
            topic=None,
            confidence=permintaan.prediction.confidence,
            band=permintaan.band,
            source_faq_id=None,
            alternatives=self._saran_topik(permintaan.prediction, permintaan.limit_alternatives),
            references=(),
            arahan_kantor=arahan,
        )
        return jawaban_ke_dto(answer)

    def _arahan(self, di_luar_wilayah: bool) -> ArahanKantor | None:
        """Rakit arahan kantor untuk sebuah penolakan.

        Sebab "di luar wilayah" dibedakan dari "topik belum ada" karena
        konsekuensinya berbeda bagi warga: pada yang pertama, kantor pun tidak
        dapat menjawab (harga motor, resep masakan), sehingga menjanjikan bantuan
        kantor akan menyesatkan. Pada yang kedua, kantor memang tempat yang tepat.

        Sebab ditentukan oleh PEMANGGIL berdasarkan bukti domain, bukan ditebak
        dari ambang skor di sini. Versi pertama menebak dari `confidence < 0,20`,
        dan hasilnya salah: "cara daftar gojek" berskor 0,368 lalu diberi tahu
        bahwa urusannya ada di pengadilan — padahal jelas bukan. Skor model tidak
        dapat membedakan "di luar wilayah" dari "topik belum ada"; bukti kata
        kunci bisa.
        """
        kantor = self._ambil_kantor()
        if kantor is None:
            return None
        sebab = "di luar wilayah" if di_luar_wilayah else "topik belum ada"
        pesan = office_guidance.pesan_penolakan(kantor, sebab)
        return office_guidance.bangun(kantor, sebab, pesan)

    def saran_cadangan(self, limit: int) -> tuple:
        """Saran topik default, dipakai bila skor model tidak tersedia."""
        if self._daftar_topik is None:
            return ()
        return tuple(topik_ke_dto(ringkas) for ringkas in self._daftar_topik(limit))


__all__ = ["FALLBACK_ANSWERS", "PermintaanPenolakan", "PenyusunPenolakan"]
