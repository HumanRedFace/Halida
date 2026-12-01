"""Application layer — use case: menjawab pertanyaan pengguna.

Alur (satu arah, mudah diuji):
  1. validasi & normalisasi teks
  2. pesan sosial / pertanyaan kantor ditangani lebih dulu (bukan klasifikasi)
  3. klasifikasi intent lewat port
  4. terapkan kebijakan keyakinan + penjaga bukti domain
  5. ambil jawaban kurasi, atau tolak dengan jujur + saran topik

Bagian-bagiannya tinggal di berkas sendiri: perakitan jawaban
(`pemetaan_jawaban`), penolakan (`penolakan`), saran topik (`pemilih_topik`),
balasan non-FAQ (`balasan_non_faq`), pertanyaan kantor (`penjawab_kantor`), dan
pencatatan tinjauan (`pencatat_tinjauan`). Berkas ini hanya mengatur urutannya.
"""

from __future__ import annotations

from app.application.dto import AnswerDto
from app.application.social_responses import SocialResponder
from app.application.use_cases.balasan_non_faq import PenjawabNonFaq, hanya_pembuka
from app.application.use_cases.pemetaan_jawaban import jawaban_ke_dto, topik_ke_dto
from app.application.use_cases.pencatat_tinjauan import PencatatTinjauan
from app.application.use_cases.penjawab_kantor import PenjawabKantor
from app.application.use_cases.pemilih_topik import PemilihTopik
from app.application.use_cases.penolakan import (
    FALLBACK_ANSWER,
    FALLBACK_ANSWERS,
    PEMBUKA_RAGU,
    PEMBUKA_TANPA_TOPIK,
    PermintaanPenolakan,
    PenyusunPenolakan,
)
from app.domain.entities import (
    Answer,
    ConfidenceBand,
    FaqEntry,
    IntentPrediction,
)
from app.domain.office import ArahanKantor, Kantor
from app.domain.review import AlasanTinjauan
from app.domain.ports import (
    FaqRepositoryPort,
    IntentClassifierPort,
    OfficeDirectoryPort,
    ReviewQueuePort,
)
from app.domain.services import office_guidance
from app.domain.services.confidence_policy import ConfidencePolicy
from app.domain.services.domain_evidence import DomainEvidence, periksa_dengan_koreksi
from app.domain.services.office_guidance import JenisPertanyaanKantor, kenali
from app.domain.services.social_intent import (
    _ADDRESS_WORDS,
    _FILLER_WORDS,
    _OPENER_WORDS,
    SocialIntent,
    detect_social,
)
from app.domain.services.text_normalizer import TextNormalizer

# Kata yang boleh muncul pada pesan pembuka tanpa isi: sapaan, penyapa, partikel,
# dan kata pembuka ("mau", "tanya"). Digabung sekali di sini supaya aturan
# "pembuka tanpa topik" memakai daftar yang sama dengan pengenal sapaan — satu
# sumber kebenaran, bukan daftar kedua yang harus dipelihara terpisah.
#
# Yang ditolak BUKAN "pertanyaan pendek", melainkan "permintaan tanpa isi".
# "Hi" dan "p" tetap dilayani (diarahkan ke daftar topik), sedangkan "??" atau
# "..." ditolak karena tidak memuat satu pun huruf atau angka. Menolak berdasarkan
# panjang akan salah dua arah: "Hi" ikut tertolak, sementara "????????" lolos.
MIN_MEANINGFUL_CHARS = 1
DEFAULT_ALTERNATIVE_COUNT = 3

def _empty_prediction() -> IntentPrediction:
    """Prediksi kosong untuk pertanyaan tanpa kata bermakna.

    Dipakai agar jalur fallback tetap sama persis dengan jalur keyakinan rendah:
    pengguna tetap menerima pesan jujur dan daftar topik yang bisa dipilih.
    """
    return IntentPrediction(intent="", confidence=0.0, scores={})


class InvalidQuestionError(ValueError):
    """Pertanyaan kosong atau terlalu pendek."""


class AnswerFaqUseCase:
    """Use case tunggal: pertanyaan masuk → jawaban bertanggung jawab keluar."""

    def __init__(
        self,
        classifier: IntentClassifierPort,
        faq_repository: FaqRepositoryPort,
        normalizer: TextNormalizer,
        policy: ConfidencePolicy,
        social_responder: SocialResponder | None = None,
        review_queue: ReviewQueuePort | None = None,
        simpan_teks_tinjauan: bool = False,
        office_directory: OfficeDirectoryPort | None = None,
    ) -> None:
        self._classifier = classifier
        self._faq_repository = faq_repository
        self._normalizer = normalizer
        self._policy = policy
        self._social = social_responder or SocialResponder()
        # Antrean tinjauan bersifat opsional: use case harus tetap dapat dipakai
        # tanpa penyimpanan apa pun (pengujian, pemakaian pustaka). Tanpa
        # antrean, pertanyaan yang gagal dijawab hanya tercatat di log.
        self._review_queue = review_queue
        self._simpan_teks_tinjauan = simpan_teks_tinjauan
        # Direktori kantor juga opsional. Bila tidak ada, penolakan tetap jujur
        # menyebutkan bahwa jawaban belum tersedia — hanya tanpa kartu alamat.
        # Use case tidak boleh gagal hanya karena data kantor tidak tersedia.
        self._office_directory = office_directory
        # Pemilih topik membaca basis pengetahuan; dibuat sekali per instance.
        self._topik = PemilihTopik(self._faq_repository)
        # Pencatat tinjauan berdiri sebelum penyusun penolakan: penyusun
        # memanggil `catat_penolakan` untuk setiap penolakan yang dirakitnya.
        self._pencatat = PencatatTinjauan(
            review_queue, policy, self._simpan_teks_tinjauan
        )
        # Jalur pertanyaan kantor: alamat/jam, bukan jawaban FAQ.
        self._penjawab_kantor = PenjawabKantor(
            self._office_directory, self._topik.teratas, policy
        )
        # Balasan non-FAQ (sapaan, pembuka tanpa topik) tidak memakai model.
        self._non_faq = PenjawabNonFaq(self._social, self._topik.teratas)
        # Penyusun penolakan memegang penghitung putaran teks dan seluruh aturan
        # perakitan penolakan. Disusun di sini (bukan di pemanggil) supaya setiap
        # penolakan — dari jalur mana pun — ikut memutar teks.
        self._penolakan = PenyusunPenolakan(
            ambil_kantor=self._penjawab_kantor.kantor,
            catat_tinjauan=self._pencatat.tolak,
            saran_topik=self._topik.dari_skor,
            daftar_topik=self._topik.ringkasan,
        )
        # Kata kunci seluruh topik dipakai sebagai penjaga: pertanyaan hanya
        # dijawab bila ia terbukti membicarakan wilayah layanan. Dihitung sekali
        # saat konstruksi karena basis pengetahuan tidak berubah saat berjalan.
        self._kata_kunci_domain: frozenset[str] = frozenset(
            kata.lower()
            for entri in self._faq_repository.list_all()
            for kata in entri.keywords
        )

    def execute(
        self,
        question: str,
        limit_alternatives: int = DEFAULT_ALTERNATIVE_COUNT,
        introduced: bool = False,
    ) -> AnswerDto:
        # Dua kegagalan yang berbeda dan tidak boleh disamakan:
        #   1. pengguna memang mengetik terlalu pendek -> galat validasi
        #   2. pengguna mengetik cukup panjang, tetapi setelah normalisasi tidak
        #      ada kata bermakna tersisa (mis. "zzz qqq") -> BUKAN galat; ini
        #      pertanyaan yang tidak dikenali, jadi dijawab dengan saran topik.
        raw = question.strip()
        # Hitung karakter yang benar-benar bermakna: huruf atau angka. Tanda
        # baca saja ("??", "...") bukan pertanyaan dan tidak boleh dilayani.
        bermakna = sum(1 for ch in raw if ch.isalnum())
        if bermakna < MIN_MEANINGFUL_CHARS:
            raise InvalidQuestionError(
                "Pertanyaan belum berisi kata. Tuliskan pertanyaan Anda, "
                "misalnya: apa syarat mengajukan gugatan?"
            )

        # Pesan sosial dicek SEBELUM klasifikasi dan sebelum normalisasi.
        # Alasannya bukan efisiensi, melainkan mutu: "halo kak" tidak mengandung
        # topik apa pun, jadi model intent hanya bisa menebak — dan tebakan pada
        # sapaan menghasilkan jawaban hukum yang tidak diminta.
        sosial = detect_social(raw)
        if sosial is not None:
            return self._non_faq.sapaan(sosial, raw, limit_alternatives, introduced)

        cleaned = self._normalizer.normalize(raw)
        if not cleaned:
            return self._fallback(_empty_prediction(), ConfidenceBand.LOW, limit_alternatives)

        prediction = self._classifier.classify(cleaned)
        # Bukti domain diperiksa atas teks MENTAH lebih dulu, lalu teks
        # ternormalisasi dengan syarat ketat: kata yang diterima harus berjarak
        # sunting kecil dari kata yang benar-benar diketik pengguna. Tanpa syarat
        # itu, normalizer yang menulis ulang "daftar" menjadi "pendaftaran"
        # menciptakan bukti domain yang tidak pernah ada di pertanyaannya.
        bukti = periksa_dengan_koreksi(raw, cleaned, self._kata_kunci_domain)

        jawaban_kantor = self._penjawab_kantor.coba(
            raw, bukti, prediction, limit_alternatives
        )
        if jawaban_kantor is not None:
            return jawaban_kantor

        return self._build_answer(prediction, limit_alternatives, bukti, raw)

    def _build_answer(
        self,
        prediction: IntentPrediction,
        limit_alternatives: int,
        bukti: DomainEvidence,
        pertanyaan: str,
    ) -> AnswerDto:
        """Susun jawaban dari prediksi model, dengan bukti domain sebagai penjaga.

        Empat katup, dan urutannya penting. Setiap katup punya alasannya sendiri
        yang ditulis di fungsi pemutusnya (`_tolak_karena_*`); di sini hanya
        urutannya:

        1. Pesan pembuka tanpa isi -> sambut, jangan tolak.
        2. Tidak ada bukti domain dan model tidak sangat yakin -> tolak sebagai
           "di luar wilayah".
        3. Topik yang diprediksi tidak punya jawaban -> tolak sebagai "topik
           belum ada".
        4. Bukti hanya kata umum administratif dan model tidak yakin -> tawarkan
           pilihan, jangan menebak.

        Bila keempatnya lolos, jawaban disusun; keyakinan rendah tetap dijawab,
        tetapi dengan pembuka ragu dan saran topik wajib ada.

        `pertanyaan` hanya dipakai untuk antrean tinjauan — ia tidak pernah
        memengaruhi keputusan menjawab.
        """
        # Katup 1: "saya mau tanya" tidak memuat satu pun kata isi, jadi apa pun
        # skor modelnya, jawaban topik mana pun berarti menjawab pertanyaan yang
        # belum diajukan.
        if hanya_pembuka(pertanyaan):
            return self._non_faq.ajak_pilih_topik(prediction, limit_alternatives)

        band = self._policy.band(prediction)

        ditolak = self._tolak_bila_perlu(
            prediction, band, bukti, limit_alternatives, pertanyaan
        )
        if ditolak is not None:
            return ditolak

        faq = self._faq_repository.get_by_intent(prediction.intent)
        # `faq` dijamin ada: katup 3 sudah menolak bila tidak.
        assert faq is not None

        teks, alternatives, band = self._isi_jawaban(
            faq, prediction, band, limit_alternatives
        )

        # Jawaban ragu tetap dicatat: pengguna menerima teks pembuka keraguan,
        # dan itulah bukti terkuat bahwa kata kunci atau data latih topik ini
        # masih lemah. Tanpa pencatatan, perbaikan mutu bergantung pada ingatan.
        if band is ConfidenceBand.TENTATIVE:
            self._pencatat.catat(
                AlasanTinjauan.KEYAKINAN_RENDAH,
                pertanyaan,
                prediction=prediction,
                faq=faq,
                pita=band.value,
            )

        answer = Answer(
            answer=teks,
            intent=prediction.intent,
            topic=faq.topic,
            confidence=prediction.confidence,
            band=band,
            source_faq_id=faq.id,
            alternatives=alternatives,
            references=faq.references,
            sections=faq.sections,
        )
        return jawaban_ke_dto(answer)

    def _tolak_bila_perlu(
        self,
        prediction: IntentPrediction,
        band: ConfidenceBand,
        bukti: DomainEvidence,
        limit_alternatives: int,
        pertanyaan: str,
    ) -> AnswerDto | None:
        """Tiga katup penolakan. `None` berarti jawaban boleh disusun.

        Dipisahkan dari `_build_answer` supaya alasan setiap penolakan tinggal
        menempel pada keputusannya, bukan tersebar di tengah alur penyusunan.
        """
        # Katup 2: katup pengaman sekaligus. Penjaga bukti domain bisa keliru
        # menolak pertanyaan sah yang tidak memakai satu pun kata kunci terkurasi,
        # jadi model SANGAT yakin (>= ambang tinggi) tetap dijawab meski tanpa
        # kata kunci. Tanpa ini, penjaga menukar satu masalah (menjawab pertanyaan
        # ngawur) dengan masalah lain (menolak pertanyaan sah). Pertanyaan ngawur
        # yang terukur tertinggi hanya 0,472 — jauh di bawah ambang 0,65 — jadi
        # katup ini tidak membukakan pintu bagi mereka.
        #
        # `di_luar_wilayah=True` karena di sini memang TIDAK ADA bukti bahwa
        # pertanyaannya menyentuh wilayah layanan. Inilah satu-satunya jalur yang
        # berhak menyimpulkan "di luar urusan peradilan"; jalur lain memakai
        # arahan "topik belum ada", sebab pertanyaannya terbukti soal pengadilan
        # hanya topiknya belum tercatat.
        if not bukti.ada and band is not ConfidenceBand.HIGH:
            return self._fallback(
                prediction,
                ConfidenceBand.LOW,
                limit_alternatives,
                alasan="tanpa bukti domain",
                pertanyaan=pertanyaan,
                di_luar_wilayah=True,
            )

        # Katup 2b: bukti yang cocok HANYA kata umum ("biaya", "dokumen").
        #
        # Kata-kata itu sah dimiliki topiknya, tetapi sendirian tidak menunjuk
        # topik. Terukur: "biaya masuk kolam renang" lolos penjaga karena memuat
        # "biaya", lalu dijawab sebagai Surat Masuk; "cara arsip dokumen di
        # google drive" lolos karena memuat "dokumen".
        #
        # Karena itu bukti lemah hanya boleh dipakai bila modelnya sendiri tidak
        # berada di pita terendah.
        #
        # Ambangnya MEDIUM, bukan HIGH — dan itu diukur, bukan ditebak. Delapan
        # pertanyaan diuji lewat `training/diagnosa_katup_umum.py`, hasilnya
        # memisahkan diri dengan bersih:
        #
        #   SAH, harus dijawab          conf   pita
        #   berkas apa aja yg hrs disiapin  0,366  MEDIUM
        #   biaya cerai                     0,466  MEDIUM
        #   syarat cerai                    0,302  LOW  (punya kata kunci pendamping)
        #
        #   NGAWUR, harus ditolak       conf   pita
        #   biaya masuk kolam renang        0,220  LOW
        #   cara arsip dokumen di gdrive    0,270  LOW
        #
        # Memakai HIGH akan ikut menolak "berkas apa aja yg hrs disiapin" yang
        # sah (0,366). Memakai LOW tidak menutup satu pun kebocoran. MEDIUM
        # memisahkan keduanya tanpa menurunkan ambang mana pun.
        if bukti.hanya_kata_umum and band is ConfidenceBand.LOW:
            return self._fallback(
                prediction,
                ConfidenceBand.LOW,
                limit_alternatives,
                alasan="bukti hanya kata umum administratif",
                pertanyaan=pertanyaan,
                di_luar_wilayah=True,
            )

        # Katup 3: topik terprediksi tidak ada jawabannya di basis pengetahuan.
        if self._faq_repository.get_by_intent(prediction.intent) is None:
            return self._fallback(
                prediction,
                ConfidenceBand.LOW,
                limit_alternatives,
                alasan="topik tanpa jawaban",
                pertanyaan=pertanyaan,
            )

        # Katup 4: bukti berupa kata umum ("dokumen") membuktikan pertanyaannya
        # soal administrasi pengadilan, tetapi tidak menunjuk topik mana pun. Bila
        # modelnya juga tidak yakin, menyajikan satu topik berarti menebak — dan
        # tebakan yang salah pada layanan hukum lebih merugikan daripada
        # menawarkan pilihan topik. Jadi: tawarkan pilihan, jangan menebak.
        if not bukti.dari_kata_kunci and band is ConfidenceBand.LOW:
            return self._fallback(
                prediction,
                ConfidenceBand.LOW,
                limit_alternatives,
                alasan="bukti hanya kata umum administratif",
                pertanyaan=pertanyaan,
            )
        return None

    def _isi_jawaban(
        self,
        faq: FaqEntry,
        prediction: IntentPrediction,
        band: ConfidenceBand,
        limit_alternatives: int,
    ) -> tuple[str, tuple, ConfidenceBand]:
        """Teks jawaban + saran topik + pita keyakinan yang akhirnya dipakai.

        Dua gaya penyajian, dan bedanya bukan kosmetik:

          * Ragu (pita LOW tetapi bukti domain ada): jawaban TETAP diberikan,
            dengan pembuka yang menyatakan keraguan. Menolak di titik ini adalah
            bug yang membuat "saya ingin cerai, proses apa yang perlu saya
            lakukan?" dijawab dengan teks penolakan padahal jawabannya tersedia.
            Saat ragu, saran topik WAJIB ada — itulah jalan keluar bila tebakan
            topiknya salah.
          * Yakin: jawaban kurasi apa adanya, saran topik hanya bila kebijakan
            menganggap perlu.
        """
        if band is ConfidenceBand.LOW:
            teks = PEMBUKA_RAGU.format(topik=faq.topic) + "\n\n" + faq.answer
            alternatives = self._topik.alternatif(prediction, limit_alternatives)
            if len(alternatives) < limit_alternatives:
                alternatives = self._topik.teratas(limit_alternatives)
            return teks, alternatives, ConfidenceBand.TENTATIVE

        alternatives = (
            self._topik.alternatif(prediction, limit_alternatives)
            if self._policy.should_offer_alternatives(prediction)
            else ()
        )
        return faq.answer, alternatives, band

    def _fallback(
        self,
        prediction: IntentPrediction,
        band: ConfidenceBand,
        limit_alternatives: int,
        alasan: str = "",
        pertanyaan: str = "",
        di_luar_wilayah: bool = False,
    ) -> AnswerDto:
        """Penolakan jujur; perakitan teksnya didelegasikan ke `penolakan.py`.

        Fungsi ini tinggal menjaga SATU aturan yang harus berlaku sebelum
        penolakan disusun: pembuka tanpa isi ("saya mau tanya") bukan penolakan.
        Pemeriksaan dilakukan SEBELUM penyusunan — versi pertama mencatat dulu
        lalu memeriksa, sehingga pesan yang sebenarnya disambut tetap masuk
        antrean sebagai "ditolak". Antrean berisi kejadian palsu lebih buruk
        daripada antrean kosong: ia mengarahkan perbaikan ke tempat yang salah.

        Tinggal di sini, bukan di `penolakan.py`, karena modul itu sudah diimpor
        `balasan_non_faq` untuk teks pembuka. Memindahkannya menutup lingkaran
        impor: penolakan -> balasan_non_faq -> penolakan.
        """
        if hanya_pembuka(pertanyaan):
            return self._non_faq.ajak_pilih_topik(prediction, limit_alternatives)

        return self._penolakan.susun(
            PermintaanPenolakan(
                prediction=prediction,
                band=band,
                limit_alternatives=limit_alternatives,
                pertanyaan=pertanyaan,
                alasan=alasan,
                di_luar_wilayah=di_luar_wilayah,
            )
        )

