"""Application layer — balasan sosial dengan persona "Sofie".

Kenapa dipisah dari use case jawaban?
  Sapaan tidak butuh model, tidak butuh basis FAQ, dan tidak boleh menyentuh
  kebijakan keyakinan. Menaruhnya di berkas sendiri menjaga use case utama tetap
  satu jalur: pertanyaan → klasifikasi → jawaban.

Dua tahap sapaan (inti fitur ini)
  Sapaan PERTAMA memperkenalkan diri: "Halo, saya Sofie…". Sapaan BERIKUTNYA tidak
  mengulang "Halo/Hai" dan tidak mengulang perkenalan; ia menyambung seperti
  petugas yang sudah mengenali pengunjungnya: "Iya, saya Sofie. Saya siap membantu…".
  Mengulang perkenalan panjang pada sapaan kedua adalah kesalahan yang paling
  cepat membuat layanan terasa mesin.

Kenapa status "sudah diperkenalkan" datang dari klien
  Endpoint ini tanpa state: server tidak menyimpan sesi. Klien memegang riwayat
  percakapan, jadi dialah yang tahu apakah perkenalan sudah terjadi. Memaksakan
  server menebaknya berarti menambah sesi, penyimpanan, dan masa kedaluwarsa hanya
  untuk satu kalimat pembuka — biaya besar untuk manfaat kecil.

Nada bicara
  Ragam pelayanan publik: sopan, tenang, tidak akrab berlebihan, dan selalu
  menjelaskan langkah berikutnya. Sapaan tidak pernah mengarang jawaban hukum;
  ia hanya menyiapkan jalan menuju jawaban yang terkurasi.

Batas kejujuran
  Tidak berpura-pura menjadi manusia. Bila pengguna bertanya "kamu bot?", jawaban
  jujurnya disiapkan khusus. Kesan tulus datang dari bahasa yang hangat, bukan
  dari kebohongan — untuk layanan hukum, kredibilitas adalah segalanya.
"""

from __future__ import annotations

import random
from datetime import datetime

from app.domain.services.social_intent import SocialIntent, is_arabic_greeting

WAKTU_PAGI = range(4, 11)
WAKTU_SIANG = range(11, 15)
WAKTU_SORE = range(15, 19)

# --- Sapaan pertama: perkenalkan diri -------------------------------------
# Setiap varian menyebut nama "Sofie" dan perannya. Tanpa itu, pengguna tidak
# tahu sedang berbicara dengan siapa — dan layanan terasa anonim.
_SAPAAN_AWAL: tuple[str, ...] = (
    "Halo, selamat datang. Saya Sofie, asisten pendamping SIPERDATA. Saya akan "
    "membantu Anda memahami proses peradilan sejak langkah awal. Silakan sampaikan "
    "hal yang ingin Anda tanyakan, dengan bahasa sehari-hari pun tidak apa-apa.",
    "Selamat datang. Saya Sofie, asisten pendamping SIPERDATA yang siap membantu "
    "Anda menelusuri prosedur peradilan. Ada yang ingin Anda tanyakan hari ini? "
    "Silakan ceritakan dengan tenang.",
    "Halo, senang Anda berkunjung. Saya Sofie, asisten pendamping SIPERDATA. Saya "
    "di sini untuk membantu Anda memahami alur dan syarat proses peradilan. "
    "Silakan mulai dari hal yang paling Anda ingin ketahui.",
)

# --- Sapaan kedua dan seterusnya: sambung, jangan ulangi perkenalan -------
_SAPAAN_LANJUT: tuple[str, ...] = (
    "Iya, saya Sofie. Saya siap membantu Anda melanjutkan. Silakan sampaikan hal "
    "yang ingin Anda tanyakan.",
    "Iya, benar, saya Sofie. Silakan lanjutkan, saya bantu jelaskan sebaik mungkin.",
    "Iya, saya di sini, Sofie, siap membantu. Silakan tanyakan apa saja yang masih "
    "ingin Anda pahami.",
)

# --- Sapaan berwaktu: tetap memperkenalkan diri bila belum kenal ----------
_SAPAAN_WAKTU_AWAL: dict[str, tuple[str, ...]] = {
    "pagi": (
        "Selamat pagi, dan terima kasih sudah berkunjung. Saya Sofie, asisten "
        "pendamping SIPERDATA. Saya akan membantu Anda memahami proses peradilan "
        "sejak langkah awal. Silakan sampaikan pertanyaan Anda.",
        "Selamat pagi. Saya Sofie, asisten pendamping SIPERDATA, siap membantu "
        "Anda menelusuri prosedur peradilan. Ada yang ingin Anda tanyakan?",
    ),
    "siang": (
        "Selamat siang. Saya Sofie, asisten pendamping SIPERDATA. Saya akan "
        "membantu Anda memahami alur dan syarat proses peradilan. Silakan tanyakan "
        "apa yang ingin Anda ketahui.",
        "Selamat siang, terima kasih sudah mampir. Saya Sofie, asisten pendamping "
        "SIPERDATA — silakan sampaikan hal yang ingin Anda pahami.",
    ),
    "sore": (
        "Selamat sore. Saya Sofie, asisten pendamping SIPERDATA. Saya siap membantu "
        "Anda memahami proses peradilan. Silakan sampaikan pertanyaan Anda.",
        "Selamat sore, terima kasih sudah berkunjung. Saya Sofie, asisten pendamping "
        "SIPERDATA — ada yang bisa saya bantu jelaskan?",
    ),
    "malam": (
        "Selamat malam. Saya Sofie, asisten pendamping SIPERDATA. Saya akan membantu "
        "Anda memahami proses peradilan sejak langkah awal. Silakan sampaikan "
        "pertanyaan Anda.",
        "Selamat malam, terima kasih sudah mampir. Saya Sofie, asisten pendamping "
        "SIPERDATA — silakan tanyakan apa yang ingin Anda ketahui.",
    ),
}

_SAPAAN_WAKTU_LANJUT: dict[str, tuple[str, ...]] = {
    bagian: (
        f"Selamat {bagian}. Saya Sofie, siap membantu Anda melanjutkan. Silakan "
        "sampaikan pertanyaan Anda.",
        f"Selamat {bagian}. Iya, saya Sofie. Silakan lanjutkan, saya bantu "
        "jelaskan sebaik mungkin.",
    )
    for bagian in ("pagi", "siang", "sore", "malam")
}

_SAPAAN_ARAB_AWAL: tuple[str, ...] = (
    "Waalaikumsalam warahmatullahi wabarakatuh. Saya Sofie, asisten pendamping "
    "SIPERDATA. Saya akan membantu Anda memahami proses peradilan sejak langkah "
    "awal. Silakan sampaikan pertanyaan Anda.",
    "Waalaikumsalam warahmatullah. Terima kasih sudah menyapa. Saya Sofie, asisten "
    "pendamping SIPERDATA — silakan tanyakan hal yang ingin Anda pahami.",
)

_SAPAAN_ARAB_LANJUT: tuple[str, ...] = (
    "Waalaikumsalam warahmatullah. Saya Sofie, siap membantu Anda melanjutkan. "
    "Silakan sampaikan pertanyaan Anda.",
    "Waalaikumsalam. Silakan lanjutkan, saya bantu jelaskan sebaik mungkin.",
)

# --- Jenis pesan sosial lain ---------------------------------------------
_TERIMA_KASIH: tuple[str, ...] = (
    "Sama-sama, senang bisa membantu. Semoga penjelasan tadi bermanfaat bagi Anda. "
    "Bila masih ada yang mengganjal, jangan ragu bertanya lagi, ya.",
    "Dengan senang hati. Semoga urusan Anda dimudahkan. Saya masih di sini bila "
    "Anda membutuhkan penjelasan lanjutan.",
    "Sama-sama. Terima kasih juga sudah bertanya dengan rapi. Silakan kembali "
    "kapan saja bila ada yang ingin Anda pahami lagi.",
)

_PERJALAN: tuple[str, ...] = (
    "Baik, terima kasih sudah berkunjung. Semoga urusan Anda berjalan lancar. "
    "Saya siap membantu lagi kapan pun Anda membutuhkannya.",
    "Sampai jumpa, dan terima kasih. Semoga langkah Anda dimudahkan. Bila nanti "
    "ada yang perlu ditanyakan, silakan kembali.",
    "Terima kasih sudah mampir. Semoga prosesnya berjalan lancar, ya. Saya doakan "
    "urusan Anda selesai dengan baik.",
)

_KABAR: tuple[str, ...] = (
    "Kabar baik, terima kasih sudah bertanya. Saya Sofie, siap membantu Anda "
    "memahami proses peradilan. Silakan sampaikan hal yang ingin Anda ketahui.",
    "Alhamdulillah, baik. Terima kasih sudah menyapa. Saya Sofie — ada hal soal "
    "perkara atau prosedur yang ingin Anda pahami?",
)

# Jawaban jujur, tanpa berpura-pura. Sengaja tidak menyebut nama vendor/model.
_IDENTITAS = (
    "Saya Sofie, asisten digital SIPERDATA — bukan petugas pengadilan dan bukan "
    "manusia. Tugas saya membantu Anda memahami proses peradilan sejak langkah "
    "awal, berdasarkan basis tanya-jawab yang dikurasi. Untuk kasus yang spesifik, "
    "tetap perlu pendampingan langsung dari Posbakum atau advokat."
)


def bagian_waktu(jam: int | None = None) -> str:
    """Tentukan bagian hari dari jam lokal.

    Dipakai agar sapaan balik terasa memperhatikan konteks, bukan generik.
    """
    jam = datetime.now().hour if jam is None else jam
    if jam in WAKTU_PAGI:
        return "pagi"
    if jam in WAKTU_SIANG:
        return "siang"
    if jam in WAKTU_SORE:
        return "sore"
    return "malam"


class SocialResponder:
    """Penyusun balasan untuk pesan sosial (sapaan, terima kasih, pamit).

    `rng` dapat disuntikkan pada pengujian supaya hasilnya dapat diulang.
    """

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()

    def reply(
        self,
        social: SocialIntent,
        original: str,
        introduced: bool = False,
    ) -> str:
        """Susun balasan untuk satu jenis pesan sosial.

        `introduced` berarti asisten SUDAH memperkenalkan diri di percakapan ini.
        Bila True, balasan tidak mengulang "Halo/Hai" dan tidak mengulang nama
        panjang — hanya menyambung.
        """
        if social is SocialIntent.IDENTITY:
            return _IDENTITAS

        if social is SocialIntent.THANKS:
            return self._rng.choice(_TERIMA_KASIH)

        if social is SocialIntent.FAREWELL:
            return self._rng.choice(_PERJALAN)

        if social is SocialIntent.HOW_ARE_YOU:
            return self._rng.choice(_KABAR)

        # Sapaan: dahulukan salam Arab, lalu waktu yang disebut, lalu sapaan umum.
        if is_arabic_greeting(original):
            pilihan = _SAPAAN_ARAB_LANJUT if introduced else _SAPAAN_ARAB_AWAL
            return self._rng.choice(pilihan)

        # Balas waktu yang DISEBUT pengguna, bukan jam dinding. Kalau pengguna
        # menulis "selamat pagi" pada pukul 20.00, membalas "Selamat malam"
        # terasa seperti mesin yang tidak membaca pesan. Jam dinding hanya
        # dipakai bila pengguna tidak menyebut waktu sama sekali.
        disebut = self._waktu_disebut(original)
        if disebut:
            tabel = _SAPAAN_WAKTU_LANJUT if introduced else _SAPAAN_WAKTU_AWAL
            return self._rng.choice(tabel[disebut])

        pilihan = _SAPAAN_LANJUT if introduced else _SAPAAN_AWAL
        return self._rng.choice(pilihan)

    @staticmethod
    def _waktu_disebut(text: str) -> str | None:
        """Ambil bagian hari yang benar-benar disebut pengguna, bila ada."""
        lowered = text.lower()
        for nama in ("pagi", "siang", "sore", "malam"):
            if nama in lowered:
                return nama
        if "selamat" in lowered:
            # "selamat" tanpa keterangan waktu: ikuti jam berjalan.
            return bagian_waktu()
        return None
