"""Domain layer — kalimat arahan datang ke kantor + deteksi pertanyaan lokasi.

Kenapa dipisah dari `answer_faq.py`
-----------------------------------
Kalimat yang dikirim ke warga adalah bagian dari janji layanan, bukan detail
teknis. Ia perlu dibaca, ditinjau, dan diubah oleh orang yang peduli pada nada
bahasa — dan itu jauh lebih mudah bila tidak bercampur dengan logika pemilihan
jawaban, pencatatan antrean, dan penyusunan saran topik.

Modul ini murni: tanpa I/O, tanpa model, tanpa framework. Semua masukannya
adalah teks pertanyaan dan data kantor yang sudah tersedia.
"""

from __future__ import annotations

import re
from enum import Enum

from app.domain.office import ArahanKantor, Kantor

# Kata yang menandakan warga menanyakan LOKASI atau KEDATANGAN, bukan isi hukum.
# Sengaja sempit: "pengadilan" saja tidak cukup (hampir semua pertanyaan memuat
# kata itu), dan "alamat" pada "alamat tergugat" berarti alamat pihak berperkara,
# bukan alamat kantor. Karena itu hanya gabungan yang jelas.
_KATA_LOKASI: frozenset[str] = frozenset(
    {
        "alamat", "lokasi", "dimana", "di mana", "mana", "kemana", "ke mana",
        "maps", "map", "peta", "rute", "arah", "jarak", "navigasi",
        "datang", "kesana", "ke sana", "sana", "berkunjung", "kunjungi",
        "kantor", "gedung", "bangunan",
    }
)

# Kata yang menanyakan WAKTU LAYANAN. Dipisah karena jawabannya sering berbeda:
# sistem belum menyimpan jam layanan terverifikasi, jadi yang dikirim bukan
# tebakan jam, melainkan arahan untuk mengonfirmasi.
_KATA_WAKTU: frozenset[str] = frozenset(
    {"jam", "buka", "tutup", "layanan", "pelayanan", "operasional", "hari", "kerja"}
)

# Kata yang menandakan konteks pengadilan. Diperlukan agar "alamat" pada
# "alamat email" atau "alamat rumah" tidak dianggap permintaan lokasi kantor.
_KONTEKS_PENGADILAN: frozenset[str] = frozenset(
    {
        "pengadilan", "pengadlaan", "pengadilan negeri", "pn", "pa",
        "kantor", "gedung", "sidang", "perkara", "kepaniteraan", "ptsp",
    }
)

# Pemotong kata: sama seperti domain_evidence, hanya huruf dan angka.
_PEMOTONG = re.compile(r"[^\w]+", re.UNICODE)

# Frasa yang menandakan permintaan lokasi tanpa perlu kata "pengadilan",
# karena konteksnya sudah jelas dari kalimatnya sendiri.
_FRASA_LOKASI_KUAT: tuple[str, ...] = (
    "dimana kantornya",
    "di mana kantornya",
    "alamat kantor",
    "lokasi kantor",
    "cara ke kantor",
    "jalan ke kantor",
    "datang langsung",
    "mau datang",
    "ingin datang",
    "harus datang",
    "saya datang",
    "bertemu siapa",
    "ke pengadilan mana",
    "pengadilan terdekat",
    "kantor pengadilan",
)

# Frasa yang menanyakan JAM layanan. Diperiksa LEBIH DULU daripada frasa lokasi
# karena "jam kerja kantor pengadilan" memuat "kantor pengadilan" — frasa lokasi
# — padahal jelas pertanyaan jam. Tanpa prioritas ini, warga yang bertanya jam
# malah dikirimi peta.
_FRASA_JAM_KUAT: tuple[str, ...] = (
    "jam buka",
    "jam tutup",
    "jam kerja",
    "jam layanan",
    "jam pelayanan",
    "jam operasional",
    "buka jam",
    "tutup jam",
    "sampai jam berapa",
    "buka sampai",
    "jam berapa",
    "hari apa buka",
)

# Kata yang menandakan pertanyaannya soal HUKUM, bukan soal lokasi.
#
# Kenapa perlu: "Saya mau mengajukan gugatan cerai, ke pengadilan mana?" memuat
# "ke pengadilan mana" — frasa lokasi — padahal jawabannya ada di topik
# perceraian (pengadilan agama untuk yang beragama Islam, negeri untuk yang
# lain), bukan di peta. Mengirim peta untuk pertanyaan seperti ini adalah salah
# topik, bukan sekadar kurang tepat.
#
# Daftar ini TIDAK dipakai untuk menolak, hanya untuk mengalahkan sinyal lokasi
# yang lemah. Frasa lokasi kuat ("datang langsung", "alamat kantor") tetap menang,
# karena "saya mau datang langsung untuk mengurus gugatan cerai" memang
# pertanyaan lokasi.
_KATA_HUKUM: frozenset[str] = frozenset(
    {
        "gugatan", "gugat", "cerai", "perceraian", "talak", "waris", "warisan",
        "asuh", "nafkah", "prodeo", "banding", "kasasi", "mediasi", "mediator",
        "biaya", "panjar", "putusan", "salinan", "sidang", "perkara", "dakwaan",
        "advokat", "kuasa", "posbakum", "ecourt", "sengketa", "hukum",
    }
)


class JenisPertanyaanKantor(str, Enum):
    """Hasil pengenalan pertanyaan tentang kantor.

    `LOKASI` dan `KEDATANGAN` diperlakukan sama oleh pemanggil: keduanya
    dijawab dengan kartu kantor. `JAM` dibedakan karena jawabannya harus
    menyebut bahwa jam layanan belum terverifikasi — menyodorkan jam karangan
    membuat warga datang ke kantor yang sudah tutup.
    """

    LOKASI = "lokasi"
    JAM = "jam"
    BUKAN = "bukan"


def _kata(teks: str) -> set[str]:
    return {bagian for bagian in _PEMOTONG.split(teks.lower()) if bagian}


def kenali(pertanyaan: str) -> JenisPertanyaanKantor:
    """Tentukan apakah pertanyaan menanyakan lokasi atau jam layanan kantor.

    Aturan yang dipakai, berurutan:
      1. Frasa jam kuat ("jam kerja", "buka sampai jam berapa") → JAM.
         Diperiksa lebih dulu karena "jam kerja kantor pengadilan" juga memuat
         frasa lokasi "kantor pengadilan".
      2. Frasa lokasi kuat ("alamat kantor", "mau datang") → LOKASI, kecuali
         kalimat itu memuat kata hukum DAN tidak memakai frasa lokasi yang benar-
         benar tegas. "Gugatan cerai, ke pengadilan mana?" adalah pertanyaan
         hukum; "mau datang langsung ke pengadilan" adalah pertanyaan lokasi.
      3. Ada kata lokasi DAN konteks pengadilan → LOKASI.
      4. Ada kata waktu DAN konteks pengadilan → JAM.
    """
    rendah = " ".join(pertanyaan.lower().split())
    if not rendah:
        return JenisPertanyaanKantor.BUKAN

    if any(frasa in rendah for frasa in _FRASA_JAM_KUAT):
        return JenisPertanyaanKantor.JAM

    kata = _kata(pertanyaan)
    ada_hukum = bool(kata & _KATA_HUKUM)

    # Frasa lokasi yang benar-benar tegas: menyebut kantor/alamat secara eksplisit
    # atau menyatakan niat datang. Ini mengalahkan kata hukum, karena
    # "saya mau datang langsung mengurus gugatan" memang bertanya lokasi.
    tegas = (
        "alamat kantor",
        "lokasi kantor",
        "alamat pengadilan",
        "alamat gedung",
        "dimana kantornya",
        "di mana kantornya",
        "cara ke kantor",
        "jalan ke kantor",
        "datang langsung",
        "mau datang",
        "ingin datang",
        "harus datang",
        "bertemu siapa",
    )
    if any(frasa in rendah for frasa in tegas):
        return JenisPertanyaanKantor.LOKASI

    # Kalimat yang menyebut pokok perkara adalah pertanyaan HUKUM, apa pun kata
    # lokasi yang ikut di dalamnya. "Gugatan cerai, ke pengadilan mana?" bertanya
    # pengadilan AGAMA atau NEGERI — bukan alamat. Jalur FAQ yang menjawabnya;
    # bila model ragu, penolakan tetap membawa kartu kantor, jadi tidak ada yang
    # hilang. Sebaliknya, mengirim peta untuk pertanyaan hukum adalah salah topik.
    if ada_hukum:
        return JenisPertanyaanKantor.BUKAN

    # Frasa lokasi lemah ("pengadilan terdekat", "kantor pengadilan").
    if any(frasa in rendah for frasa in _FRASA_LOKASI_KUAT):
        return JenisPertanyaanKantor.LOKASI

    ada_konteks = bool(kata.intersection(_KONTEKS_PENGADILAN))
    ada_lokasi = bool(kata.intersection(_KATA_LOKASI))
    ada_waktu = bool(kata.intersection(_KATA_WAKTU))

    if ada_konteks and ada_lokasi:
        return JenisPertanyaanKantor.LOKASI
    if ada_konteks and ada_waktu:
        return JenisPertanyaanKantor.JAM
    return JenisPertanyaanKantor.BUKAN


def pesan_lokasi(kantor: Kantor) -> str:
    """Kalimat untuk pertanyaan yang memang menanyakan lokasi kantor."""
    return (
        f"Kantor {kantor.nama} berada di {kantor.alamat}. "
        "Petugas kepaniteraan di kantor tersebut dapat membantu langsung. "
        "Tekan tombol rute di bawah untuk membuka navigasi ke gedungnya."
    )


def pesan_jam(kantor: Kantor) -> str:
    """Kalimat untuk pertanyaan jam layanan — tanpa mengarang jam.

    Bila kelak kolom `jam_layanan` diisi dari sumber resmi, kalimat ini otomatis
    memakainya. Selama masih kosong, warga diberi tahu terus terang bahwa jam
    belum terverifikasi, bukan diberi angka yang tampak resmi tetapi karangan.
    """
    if kantor.jam_layanan:
        return (
            f"Jam layanan {kantor.nama} adalah {kantor.jam_layanan}. "
            "Sebaiknya konfirmasi ulang sebelum berangkat, karena jam dapat "
            "berubah pada hari libur atau akhir tahun."
        )
    return (
        f"Jam layanan {kantor.nama} belum tercatat pada sistem ini, jadi saya "
        "tidak akan menebaknya. Silakan konfirmasi ke kantor sebelum berangkat. "
        "Alamat dan rutenya tersedia di bawah ini."
    )


def pesan_penolakan(kantor: Kantor, alasan: str) -> str:
    """Kalimat pengantar saat pertanyaan tidak dapat dipetakan.

    Dua nada berbeda, karena dua sebab yang berbeda:
      * "di luar wilayah"  — pertanyaannya bukan urusan pengadilan. Warga tetap
        diarahkan ke kantor, tetapi tanpa janji bahwa kantor akan menjawabnya;
        untuk urusan seperti harga motor, kantor pun tidak dapat membantu.
      * "topik belum ada"  — urusannya memang pengadilan, hanya belum tercatat
        di sistem. Di sini arahan ke kantor adalah jawaban yang benar-benar
        berguna.
    """
    if alasan == "di luar wilayah":
        return (
            "Pertanyaan itu tampaknya di luar urusan peradilan, sehingga tidak "
            "dapat saya jawab di sini. Bila sebenarnya berkaitan dengan perkara, "
            f"silakan datang langsung ke {kantor.nama} di {kantor.alamat}."
        )
    return (
        "Saya belum menemukan jawaban yang tepat untuk pertanyaan itu di dalam "
        "basis pengetahuan saya, dan menebak pada urusan hukum berisiko "
        f"menyesatkan. Pertanyaan ini bisa ditanyakan langsung ke petugas "
        f"{kantor.nama} di {kantor.alamat}."
    )


def bangun(kantor: Kantor, alasan: str, pesan: str) -> ArahanKantor:
    """Rakit entity arahan siap kirim."""
    return ArahanKantor(kantor=kantor, alasan=alasan, pesan=pesan)
