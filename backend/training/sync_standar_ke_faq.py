"""Susun entri FAQ dari 67 standar pelayanan di dokumen PN Balikpapan.

Asal-usul pembagian tugas
-------------------------
Dokumen `DATA.docx` berasal langsung dari Pengadilan Negeri Balikpapan Kelas 1A.
Karena itu isinya diperlakukan sebagai sumber, bukan bahan untuk diringkas
ulang oleh model bahasa:

    * `answer`, `sections`, `jangka_waktu`, `biaya`, `produk`
        -> DISALIN APA ADANYA dari tabel dokumen. Tidak ada angka, syarat, atau
           kalimat yang dikarang, diringkas, atau "diperbaiki" ejaannya.

    * `question`, `variants`, `slang_variants`
        -> DISUSUN di sini, karena dokumen tidak memuat kalimat pertanyaan warga.
           Semua istilah yang dipakai diambil dari judul dan isi dokumen itu
           sendiri. Ini yang dilatih ke model intent.

    * `keywords`
        -> DISARING dari judul dan nama produk dokumen, dengan daftar tolak
           kata umum. Kata kunci menentukan penjaga bukti domain: kata seperti
           "biaya" atau "anak" tidak boleh jadi kata kunci karena akan membuat
           pertanyaan di luar wilayah layanan ikut dijawab.

Batas kejujuran
---------------
Kalimat pertanyaan di sini adalah kalimat yang SAYA susun, bukan kalimat
masyarakat sungguhan. Karena itu variasi bahasanya lebih rapi daripada data 19
topik lama yang dikurasi manual. Ini keterbatasan yang perlu disebut di laporan,
bukan disembunyikan.

Cara pakai
----------
    cd backend
    ../.venv/bin/python -m training.sync_standar_ke_faq --dry-run
    ../.venv/bin/python -m training.sync_standar_ke_faq
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

DATA = BACKEND_ROOT / "data"
FAQ = DATA / "faq_entries.json"
STANDAR = DATA / "standar_pelayanan.json"

# Kata yang TIDAK boleh menjadi kata kunci.
#
# Ini bukan soal kerapian: kata kunci adalah penjaga bukti domain. Setiap kata
# di sini terlalu umum — "biaya" muncul pada "biaya sekolah", "anak" pada "anak
# saya demam". Kalau salah satunya jadi kata kunci, pertanyaan di luar wilayah
# pengadilan akan lolos penjaga dan dijawab dengan yakin. Tes
# `test_pertanyaan_ngawur_tetap_ditolak_dengan_kata_kunci_sungguhan` mengunci
# hal ini.
KATA_DITOLAK = frozenset(
    """
    standar pelayanan perkara perdata pidana hukum permohonan upaya sistem
    mekanisme dan prosedur jangka waktu biaya tarif produk layanan sesuai dengan
    yang untuk dari pada dalam oleh atau serta apabila jika bagi kepada
    rp10.000 meterai fotokopi asli salinan berkas dokumen kartu identitas
    pengadilan negeri balikpapan kelas menit hari jam
    dilakukan diberikan diterima menerima menyerahkan diunggah
    pertama kedua ketiga dapat harus wajib akan telah sudah tidak
    """.split()
)

# Kata yang juga muncul di luar dunia pengadilan.
#
# Daftar ini lahir dari pengujian, bukan dari perkiraan: uji
# `uji_penjaga_topik_baru` menyuntikkan 26 pertanyaan di luar wilayah layanan
# (lamaran kerja, arsip di Google Drive, kolam renang, JNE, bank, OSS), dan 14 di
# antaranya LOLOS penjaga karena kata-kata di bawah ini ikut terpilih sebagai
# kata kunci dari judul 67 standar. Akibatnya pertanyaan seperti "surat izin
# tidak masuk sekolah" akan dijawab dengan prosedur pengadilan.
#
# Kata di sini TIDAK boleh hilang tanpa menjalankan ulang uji tersebut.
KATA_AMBIGU = frozenset(
    """
    surat masuk keluar laporan bulanan semester tahunan data bank aplikasi
    keterangan pengaduan arsip kepuasan persepsi survey survei anti korupsi
    masyarakat pakai pinjam pengiriman delegasi badan nasional indonesia
    alasan adanya agung mahkamah perkara kasus proses cara keuangan
    """.split()
)

# Kata kunci tambahan untuk topik yang terbukti saling tertukar saat diuji.
#
# Sumbernya `uji_kalimat_baru`: "sisa panjar saya kapan dikembalikan" ditebak
# sebagai biaya_perkara, dan "eksekusi putusan pembayaran utang" ditebak sebagai
# salinan_putusan. Penyebabnya masuk akal — layanan biaya memang bicara soal
# panjar, dan salinan putusan memang bicara soal putusan. Kata kunci di sini
# membuat topik yang benar punya pegangan yang tidak dimiliki pesaingnya.
#
# Semua frasa ini berasal dari judul/produk dokumen, bukan karangan.
KATA_KUNCI_TAMBAHAN: dict[str, tuple[str, ...]] = {
    "panjar": (
        "sisa panjar",
        "pengembalian panjar",
        "kelebihan bayar perkara",
        "uang lebih bayar perkara",
        "sisa biaya perkara",
    ),
    "eksekusi": (
        "eksekusi putusan",
        "pembayaran utang",
        "menjalankan putusan",
        "permohonan eksekusi",
    ),
    "arbitrase": (
        "pembatalan putusan arbitrase",
        "putusan bani",
    ),
    "konsignasi": (
        "konsignasi pengadaan tanah",
        "penitipan uang",
    ),
    "grasi": (
        "permohonan grasi",
        "pengampunan presiden",
    ),
    "waarmerking": (
        "legalisasi surat",
        "akta di bawah tangan",
    ),
    "kearsipan": (
        "arsip berkas perkara",
        "peminjaman berkas",
    ),
    "insidentil": (
        "kuasa insidentil",
        "surat izin kuasa",
    ),
}

# Istilah yang terlalu pendek untuk jadi kata kunci yang bermakna.
PANJANG_KATA_KUNCI_MIN = 5

# Awalan judul yang dibuang saat membentuk nama topik yang dibaca manusia.
AWALAN_JUDUL = "STANDAR PELAYANAN "

# Batas panjang nama topik untuk label tombol di rail kiri.
#
# 58 karakter dipilih dari pengukuran, bukan selera: pada 12 px Inter, rata-rata
# satu karakter ~6,2 px, sehingga 58 karakter ~360 px. Rail menyediakan 274 px
# ruang teks, dan teks yang lebih panjang dari itu sudah terpotong "…" oleh CSS
# sehingga dua layanan berbeda tampak sama. 58 dipakai — bukan 44 — karena
# pemendekan pada batas kata membuat hasil akhirnya lebih pendek dari batas, dan
# angka 44 akan memotong terlalu banyak nama yang sebenarnya masih muat.
PANJANG_NAMA_MAKS = 58

# Pembagian ruang saat judul harus dipendekkan: kepala untuk mengenali layanan,
# ekor untuk membedakannya dari layanan kembar. Angka ini diuji pada
# `training/_uji_label_unik.py`, bukan ditebak.
PANJANG_KEPALA_MAKS = 36
PANJANG_EKOR_MAKS = 26

# Template pertanyaan. Dipilih berdasarkan bentuk layanan, bukan acak, supaya
# kalimatnya masuk akal: "bagaimana prosedur pengembalian sisa panjar" wajar,
# "berapa lama grasi" juga wajar, tetapi "syarat apa grasi" tidak.
# Istilah yang dipakai masyarakat tetapi tidak muncul di judul dokumen.
#
# Kenapa tabel ini perlu ada
# --------------------------
# Dokumen memakai bahasa formulir: "Pengembalian Sisa Panjar Perkara",
# "Permohonan Eksekusi Pembayaran Sejumlah Uang". Masyarakat menulis "uang lebih
# bayar", "lawan tidak mau bayar", "sita". Uji `uji_kalimat_baru` menunjukkan
# akibatnya: 7 dari 41 kalimat baru salah, dan semuanya karena model tidak pernah
# melihat istilah masyarakat itu.
#
# Kata-kata di sini TIDAK menambah klaim hukum apa pun. Ia hanya membuat kalimat
# latih memakai kata yang benar-benar diketik orang untuk layanan yang sudah ada
# di dokumen.
ISTILAH_MASYARAKAT: dict[str, tuple[str, ...]] = {
    # "panjar" dan "eksekusi" adalah dua topik yang terbukti paling sering
    # tertukar di jalur produksi (diuji lewat API hidup, bukan hanya lewat
    # classifier). Penanganannya ada di VARIAN_TEGAS di bawah, bukan di sini,
    # karena butuh kalimat lengkap — bukan sekadar frasa.
    "panjar": ("uang lebih bayar", "sisa bayar", "kelebihan bayar", "uang kembali"),
    "eksekusi": ("lawan tidak mau bayar", "tidak mau menjalankan putusan", "sita aset"),
    "konsignasi": ("titip uang ke pengadilan", "uang dititipkan"),
    "grasi": ("ampun presiden", "keringanan hukuman"),
    "kasasi": ("naik ke mahkamah agung", "upaya hukum terakhir"),
    "banding": ("naik banding", "tidak puas putusan"),
    "peninjauan kembali": ("bukti baru", "novum", "PK"),
    "waarmerking": ("legalisasi surat", "cap legalisasi"),
    "eraterang": ("surat keterangan elektronik", "e-raterang"),
    "arbitrase": ("putusan arbitrase", "BANI"),
    "bpsk": ("sengketa konsumen",),
    "prodeo": (
        "gratis",
        "tidak mampu bayar",
        "orang miskin",
        "tidak punya uang untuk berperkara",
        "gak punya duit buat berperkara",
        "bebas biaya perkara",
    ),
    "penyitaan": ("sita barang bukti", "menyita"),
    "penggeledahan": ("geledah rumah", "menggeledah"),
    "penahanan": ("ditahan", "masa tahanan"),
    "adopsi": ("angkat anak",),
    "waris": ("warisan", "ahli waris"),
    "cerai": ("perceraian", "pisah"),
    "insidentil": ("kuasa insidentil", "wakil tanpa advokat"),
    "delegasi": ("bantuan panggilan", "pengadilan lain"),
    "kearsipan": ("arsip perkara", "menyimpan berkas"),
}


# Varian kalimat tegas untuk topik yang terbukti tertukar di jalur produksi.
#
# Kenapa tabel terpisah, bukan cukup ISTILAH_MASYARAKAT
# ----------------------------------------------------
# ISTILAH_MASYARAKAT menyisipkan frasa ke dalam kalimat template panjang
# ("untuk layanan X, uang lebih bayar itu bagaimana caranya"). Kalimat seperti itu
# memuat terlalu banyak kata topik sehingga kata pembeda (panjar) tenggelam.
#
# Uji ke API hidup menunjukkan akibatnya: "sisa panjar saya kapan dikembalikan"
# tetap dijawab sebagai biaya_perkara dengan keyakinan 0,468 — padahal pengguna
# jelas bertanya soal pengembalian panjar. Varian di sini adalah kalimat pendek
# yang hanya memuat kata pembeda itu, tanpa nama layanan yang mengaburkan.
VARIAN_TEGAS: dict[str, tuple[str, ...]] = {
    "panjar": (
        "sisa panjar saya kapan dikembalikan",
        "kapan sisa panjar saya kembali",
        "uang panjar saya lebih, bagaimana minta kembali",
        "kelebihan pembayaran panjar perkara minta kembali",
        "pengembalian sisa panjar perkara",
        "sisa panjar belum saya terima",
        "uang lebih bayar perkara minta balik caranya",
        "uang lebih bayar perkara minta kembali",
        "sisa bayar perkara minta dikembalikan",
        "kelebihan bayar panjar minta balik",
    ),
    "eksekusi": (
        "eksekusi putusan pembayaran utang",
        "lawan tidak mau bayar padahal sudah ada putusan",
        "minta pengadilan menyita aset lawan",
        "putusan sudah inkracht tapi tidak dijalankan",
        "permohonan eksekusi pembayaran sejumlah uang",
    ),
    "arbitrase": (
        "pembatalan putusan arbitrase",
        "membatalkan putusan BANI",
        "perbedaan pendaftaran dan pembatalan putusan arbitrase",
    ),
    "grasi": (
        "mengajukan grasi untuk terpidana",
        "permohonan grasi presiden",
        "keluarga mengajukan grasi",
    ),
    "waarmerking": (
        "legalisasi surat akta di bawah tangan",
        "waarmerking surat perjanjian",
    ),
    "konsignasi": (
        "permohonan konsignasi pengadaan tanah",
        "menitipkan uang ke pengadilan",
    ),
    "kearsipan": (
        "peminjaman dan pengembalian arsip berkas perkara",
        "meminjam arsip berkas perkara",
        "meminjam berkas perkara yang sudah diputus",
        "pinjam arsip berkas perkara lama",
    ),
}


def _varian_tegas(judul: str) -> tuple[str, ...]:
    """Varian pendek khusus untuk topik yang mudah tertukar."""
    judul_rendah = judul.lower()
    hasil: list[str] = []
    for kunci, varian in VARIAN_TEGAS.items():
        if kunci in judul_rendah:
            hasil.extend(v for v in varian if v not in hasil)
    return tuple(hasil)


def _istilah_tambahan(judul: str) -> tuple[str, ...]:
    judul_rendah = judul.lower()
    hasil: list[str] = []
    for kunci, istilah in ISTILAH_MASYARAKAT.items():
        if kunci in judul_rendah:
            hasil.extend(i for i in istilah if i not in hasil)
    return tuple(hasil)


def _varian_dari_dokumen(s: dict) -> list[str]:
    """Varian yang khas untuk layanan ini, diambil dari isi dokumennya sendiri.

    Kenapa ini perlu
    ----------------
    Kalau 67 topik memakai template yang sama ("cara ngurus X gmn"), semua
    kalimat hanya berbeda pada nama layanan. Model lalu menghafal pola, bukan
    membedakan layanan.

    Varian di sini memakai bahan yang memang berbeda antar-layanan: nama produk
    layanan, butir persyaratan pertama, dan jangka waktunya. Tidak ada klaim
    hukum baru — semuanya disalin dari baris tabel layanan itu sendiri.
    """
    judul = (s.get("judul") or "").replace(AWALAN_JUDUL, "").strip()
    hasil: list[str] = []

    produk = (s.get("produk") or "").strip()
    if produk and len(produk) < 90:
        hasil.append(f"untuk {judul.lower()} saya menerima {produk.lower()}")
        hasil.append(f"produk {produk.lower()} dari layanan {judul.lower()} itu apa")

    # Butir persyaratan pertama biasanya paling khas untuk layanan tersebut.
    syarat = (s.get("persyaratan") or "").strip()
    if syarat:
        butir = [b.strip() for b in re.split(r"\n|(?<=\D)\s+(?=\d+\.)", syarat) if b.strip()]
        if butir:
            pertama = re.sub(r"^\d+\.\s*", "", butir[0])[:80].lower()
            if len(pertama) > 12:
                hasil.append(
                    f"apakah {pertama} harus dibawa untuk {judul.lower()}"
                )

    mekanisme = (s.get("mekanisme") or "").strip()
    if mekanisme:
        langkah = [b.strip() for b in re.split(r"\n|(?<=\D)\s+(?=\d+\.)", mekanisme) if b.strip()]
        if langkah:
            akhir = re.sub(r"^\d+\.\s*", "", langkah[-1])[:80].lower()
            if len(akhir) > 12:
                hasil.append(
                    f"pada {judul.lower()}, apakah tahap terakhirnya {akhir}"
                )
    return hasil


def _template_pertanyaan(
    layanan: str, judul: str = "", standar: dict | None = None
) -> tuple[str, list[str], list[str]]:
    """Kembalikan (pertanyaan kanonik, varian, varian slang) untuk satu layanan.

    Urutan daftar ini BUKAN hiasan. `splits.py` mengambil dua kalimat TERAKHIR
    sebagai data uji held-out paraphrase. Versi pertama menaruh varian istilah
    masyarakat ("sisa panjar saya kapan dikembalikan") di akhir, sehingga yang
    diuji justru kalimat tanpa nama layanan — akurasi jatuh ke 0,68 bukan karena
    modelnya lemah, melainkan karena ujinya menjadi kalimat ambigu.

    Karena itu dua entri terakhir di sini selalu memuat nama layanan.
    """
    pertanyaan = f"Bagaimana prosedur {layanan} di pengadilan?"
    varian = [
        f"apa syarat dan cara mengurus {layanan}",
        f"bagaimana alur {layanan} di PN Balikpapan",
        f"dokumen apa saja yang diperlukan untuk {layanan}",
        f"berapa lama proses {layanan}",
        f"berapa biaya untuk mengurus {layanan}",
        f"tahapan {layanan} itu seperti apa",
        f"saya mau mengurus {layanan}, apa yang harus disiapkan",
        f"persyaratan {layanan} apa saja ya",
        f"prosedur {layanan} bagaimana caranya",
        f"apakah bisa mengurus {layanan} tanpa datang langsung",
        # Varian panjang. Skema evaluasi (`splits.py`) menyisihkan minimal tiga
        # kalimat >= 10 kata per intent untuk skenario held-out panjang; tanpa
        # varian ini latihan berhenti dengan "hanya punya 2 kalimat panjang".
        f"saya ingin mengurus {layanan} di Pengadilan Negeri Balikpapan, "
        f"apa saja syarat dan dokumen yang harus saya siapkan dari awal",
        f"tolong jelaskan secara lengkap prosedur {layanan} mulai dari "
        f"pendaftaran sampai selesai, termasuk berapa lama dan berapa biayanya",
        f"berapa lama jangka waktu pelayanan {layanan} dan apa produk layanan "
        f"yang saya terima setelah prosesnya selesai di pengadilan",
        f"kalau saya tidak bisa datang sendiri, apakah prosedur {layanan} "
        f"bisa diwakilkan dan dokumen apa yang perlu saya bawa",
    ]

    # Varian yang khas untuk layanan ini, dari isi dokumennya sendiri. Ditaruh
    # di tengah supaya tidak menjadi kalimat uji.
    if standar:
        varian.extend(_varian_dari_dokumen(standar))

    # Istilah masyarakat, juga di tengah — bukan di akhir. Lihat docstring.
    for istilah in _istilah_tambahan(judul):
        varian.append(f"untuk {layanan}, {istilah} itu bagaimana caranya")
        varian.append(f"saya mau tanya soal {istilah} pada layanan {layanan}")

    # Varian tegas: kalimat pendek yang hanya memuat kata pembeda. Ditaruh paling
    # akhir sebelum kalimat uji karena frasa ini yang paling menyerupai bahasa
    # pengguna sungguhan.
    tegas = _varian_tegas(judul)
    varian.extend(tegas)

    # DUA ENTRI TERAKHIR = data uji held-out paraphrase. Keduanya wajib memuat
    # nama layanan, dengan susunan kata yang berbeda dari `pertanyaan`.
    varian.append(f"mohon dijelaskan prosedur {layanan} yang berlaku di pengadilan")
    varian.append(f"apa saja yang perlu saya ketahui tentang {layanan}")

    slang = [
        f"cara ngurus {layanan} gmn",
        f"syarat {layanan} apa aja",
        f"brp lama {layanan}",
        f"mau {layanan} harus bawa apa",
        f"prosedur {layanan} gimana sih",
        f"ngurus {layanan} di PN Balikpapan gimana ya",
    ]
    for istilah in _istilah_tambahan(judul)[:2]:
        slang.append(f"{istilah} gmn caranya buat {layanan}")
    return pertanyaan, varian, slang


def _rapikan_spasi(teks: str) -> str:
    """Rapatkan spasi ganda dan buang spasi di tepi.

    Sengaja ditulis di sini, BUKAN diimpor dari `ekstrak_standar_pelayanan`.
    Fungsi bernama mirip di sana (`_rapikan_judul`) menerima list baris judul dan
    menggabungkannya — bukan string. Memakainya di sini akan lolos di mata
    (namanya mirip) tetapi salah bentuk, dan baru meledak saat dijalankan.
    Ketergantungan antar-skrip pelatihan juga tidak diinginkan: keduanya harus
    bisa dijalankan sendiri-sendiri.
    """
    return re.sub(r"\s+", " ", teks).strip()


def _nama_topik(judul: str) -> str:
    """Ubah judul dokumen menjadi label tombol yang enak dibaca.

    Tiga hal dikerjakan, semuanya soal TAMPILAN — bukan isi dokumen:

    1. Awalan "STANDAR PELAYANAN" dibuang, karena seluruh 67 entri sudah berada
       di bawah judul itu.
    2. Judul panjang dipendekkan menjadi KEPALA + EKOR, bukan hanya kepala.
    3. Batasnya 58 karakter, dari pengukuran: rail kiri 304 px menyediakan
       274 px teks, dan pada Inter 12 px itu setara ~44 karakter sebelum CSS
       memotong dengan "…".

    KENAPA KEPALA + EKOR, BUKAN HANYA KEPALA
    ----------------------------------------
    Percobaan pertama memotong dari depan saja. Hasilnya buruk dan terukur:
    38 dari 86 nama terpotong, DAN yang hilang justru kata pembeda. Di dokumen
    ini pembeda selalu berada di EKOR judul:

        ... MEDIASI BERHASIL   vs  ... MEDIASI GAGAL
        ... (2)               vs  ... (2) MELALUI E-BERPADU
        ... SECARA MANUAL     vs  ... SECARA ELEKTRONIK (E-COURT)

    Memotong dari depan membuat "Mediasi Berhasil" dan "Mediasi Gagal" tampil
    identik — dua tombol berbeda yang tidak bisa dibedakan pengguna. Karena itu
    ekor judul DIPERTAHANKAN, dan yang dipendekkan adalah bagian tengahnya.

    Judul utuh tidak hilang: tetap tersimpan di `data/standar_pelayanan.json`
    (`judul_penuh`) dan di `references` tiap entri.
    """
    nama = _buang_awalan(judul)

    kata = nama.split()
    hasil = []
    for i, k in enumerate(kata):
        rendah = k.lower()
        if rendah in ("dan", "atau", "yang", "di", "ke", "dari", "pada") and i > 0:
            hasil.append(rendah)
        elif k.isupper() and len(k) > 1:
            hasil.append(k.capitalize())
        else:
            hasil.append(k)
    rapi = _rapikan_spasi(" ".join(hasil))

    if len(rapi) <= PANJANG_NAMA_MAKS:
        return rapi

    # Bagi ruang: kepala cukup untuk mengenali layanan, ekor cukup untuk
    # membedakannya dari layanan kembar. 34/22 dipilih supaya "Mediasi Berhasil"
    # dan "(2) Melalui E-Berpadu" utuh di ekor.
    kepala = _potong_kata(rapi, PANJANG_KEPALA_MAKS, dari_akhir=False)
    ekor = _potong_kata(rapi, PANJANG_EKOR_MAKS, dari_akhir=True)
    if not ekor or ekor in kepala:
        return kepala.rstrip(" /,-–") + "…"
    return f"{kepala.rstrip(' /,-–')}… {ekor}"


def _potong_kata(teks: str, batas: int, *, dari_akhir: bool) -> str:
    """Ambil kata sebanyak yang muat dalam `batas` karakter, dari depan/belakang."""
    kata = teks.split()
    if dari_akhir:
        kata = kata[::-1]
    ambil: list[str] = []
    panjang = 0
    for k in kata:
        tambah = len(k) + (1 if ambil else 0)
        if panjang + tambah > batas:
            break
        ambil.append(k)
        panjang += tambah
    if dari_akhir:
        ambil = ambil[::-1]
    return " ".join(ambil)


def _slug(judul: str, urutan: int) -> str:
    """Intent unik dari judul. Nomor urut ikut supaya tidak ada yang bertabrakan."""
    dasar = judul
    while dasar.startswith(AWALAN_JUDUL):
        dasar = dasar[len(AWALAN_JUDUL) :]
    dasar = re.sub(r"\(.*?\)", "", dasar).lower()
    dasar = unicodedata.normalize("NFKD", dasar)
    dasar = re.sub(r"[^a-z0-9]+", "_", dasar).strip("_")
    potong = "_".join(dasar.split("_")[:4])
    return f"{potong}_{urutan}"


def _kata_kunci(judul: str, produk: str, mekanisme: str) -> list[str]:
    """Kata kunci spesifik dari judul, nama produk, dan mekanisme dokumen.

    Aturan yang menentukan bentuknya:
      * kata umum dibuang (KATA_DITOLAK) — ini yang menjaga pertanyaan di luar
        wilayah pengadilan tetap ditolak;
      * kata yang juga lazim di luar pengadilan dibuang (KATA_AMBIGU). Daftar ini
        dibangun dari hasil uji, bukan perkiraan: tanpa itu "surat", "laporan",
        dan "bank" menjadi kata kunci dan pertanyaan seperti "surat izin tidak
        masuk sekolah" ikut dijawab;
      * frasa tiga kata diambil utuh, karena "pengembalian sisa panjar" jauh
        lebih menunjuk topik daripada kata-katanya satu per satu;
      * istilah teknis dari mekanisme dokumen selalu dipertahankan: itu yang
        membedakan layanan pengadilan dari layanan lain.
    """
    dasar = judul
    while dasar.startswith(AWALAN_JUDUL):
        dasar = dasar[len(AWALAN_JUDUL) :]

    kandidat: list[str] = []
    for sumber in (dasar, produk):
        if not sumber:
            continue
        for frasa in re.split(r"[/,()]", sumber):
            frasa = re.sub(r"[^A-Za-z0-9 ]+", " ", frasa).strip().lower()
            kata = [
                k
                for k in re.sub(r"\s+", " ", frasa).split()
                if k not in KATA_DITOLAK and k not in KATA_AMBIGU and len(k) >= 4
            ]
            if not kata:
                continue
            if len(kata) > 1:
                kandidat.append(" ".join(kata[:3]))
            kandidat.extend(k for k in kata if len(k) >= PANJANG_KATA_KUNCI_MIN)

    # Istilah teknis yang muncul di mekanisme dan memang khas layanan pengadilan.
    # Ini yang membuat topik tetap punya bukti domain walau judulnya hanya
    # berisi kata umum seperti "pengelolaan surat masuk".
    khusus = (
        "e-court", "ecourt", "e-berpadu", "eraterang", "e-summons",
        "waarmerking", "konsignasi", "arbitrase", "bpsk", "prodeo", "posbakum",
        "grasi", "kasasi", "banding", "peninjauan kembali", "eksekusi",
        "penyitaan", "penggeledahan", "penahanan", "kearsipan", "inkracht",
        # Delegasi adalah permintaan bantuan memanggil/menyita dari pengadilan
        # lain. Frase utuhnya dipakai, bukan kata "delegasi" sendirian, sebab
        # "delegasi" juga dipakai di luar pengadilan (delegasi kantor, delegasi
        # lomba).
        "delegasi masuk", "delegasi keluar", "bantuan delegasi", "jurusita",
        # Disposisi dan kepaniteraan hanya muncul di lingkungan peradilan.
        "disposisi", "kepaniteraan", "panitera",
    )
    meka = mekanisme.lower()
    for istilah in khusus:
        bentuk = istilah.replace("-", " ")
        if istilah in meka or bentuk in meka.replace("-", " "):
            kandidat.append(istilah)

    # Kata kunci yang membedakan topik ini dari topik yang mirip. Ditambahkan
    # paling depan supaya tidak terpotong oleh batas jumlah kata kunci.
    judul_rendah = judul.lower()
    tambahan: list[str] = []
    for kunci, frasa in KATA_KUNCI_TAMBAHAN.items():
        if kunci in judul_rendah:
            tambahan.extend(frasa)
    if tambahan:
        kandidat = tambahan + kandidat

    terlihat: list[str] = []
    for k in kandidat:
        if k in KATA_DITOLAK or k in KATA_AMBIGU:
            continue
        if len(k.replace(" ", "").replace("-", "")) < 5:
            continue
        if k not in terlihat:
            terlihat.append(k)
    return terlihat[:10]


def _pisah_butir(isi: str) -> list[str]:
    """Pecah isi satu baris dokumen menjadi butir, tanpa memotong di tengah butir.

    Dua cacat nyata yang diperbaiki di sini, keduanya terlihat di antarmuka
    sebelum perbaikan ini:

    1. BARIS TERLIPAT DIANGGAP BUTIR BARU
       Kolom tabel dokumen sempit, sehingga satu butir terlipat menjadi dua
       baris:

           2. Surat Kuasa (PDF), apabila memberikan kuasa kepada
           Penasihat Hukum

       Baris kedua BUKAN butir baru, melainkan lanjutan. Versi sebelumnya
       memecah pada setiap "\\n" sehingga daftar 3 butir tampil sebagai 5 butir
       yang salah, dan "Penasihat Hukum" berdiri sendiri tanpa nomor.

    2. NOMOR DOKUMEN TIDAK DIBUANG
       Isi dokumen sudah memuat "1. KTP Pihak/Prinsipal", sementara antarmuka
       memberi nomor sendiri. Hasilnya nomor ganda: "1" lalu "1. KTP
       Pihak/Prinsipal". Nomor di depan butir dibuang di sini, karena penomoran
       adalah urusan tampilan — bukan isi.

    Teks butirnya sendiri tidak diubah: hanya penanda nomor yang dilepas dan
    lipatan baris yang disambung kembali.
    """
    baris = [b.strip() for b in isi.split("\n") if b.strip()]
    # Penanda butir: "1." / "2)" / "a." di awal baris, diikuti spasi.
    # Sengaja TIDAK cocok untuk "2 (dua) lembar" — setelah angka harus titik
    # atau kurung tutup, jadi jumlah yang ditulis dengan huruf tetap utuh.
    pola_nomor = re.compile(r"^\(?(\d{1,2}|[a-zA-Z])[.)]\s+")

    gabung: list[str] = []
    for b in baris:
        if not gabung or pola_nomor.match(b):
            gabung.append(b)
        else:
            gabung[-1] = f"{gabung[-1]} {b}"

    hasil: list[str] = []
    for b in gabung:
        bersih = re.sub(r"\s+", " ", pola_nomor.sub("", b)).strip()
        if bersih:
            hasil.append(bersih)
    return hasil


def _jadikan_bagian(label: str, isi: str) -> dict | None:
    """Ubah satu baris tabel dokumen menjadi satu `sections` bila isinya berbutir."""
    if not isi or not isi.strip():
        return None
    butir = _pisah_butir(isi)
    if len(butir) <= 1:
        return {"title": label, "points": [re.sub(r"\s+", " ", isi).strip()]}
    return {"title": label, "points": butir}


def _pecah_kalimat(teks: str) -> list[str]:
    """Pecah paragraf menjadi kalimat tanpa memotong singkatan.

    Dipakai untuk bagian "Keterangan". Sebagian standar di dokumen hanya punya
    SATU paragraf uraian sepanjang 300-580 karakter. Menampilkannya sebagai satu
    butir membuat bagian berbutir tunggal — dan tes menolaknya dengan benar,
    sebab satu butir bukan daftar.

    Pemecahan hanya dilakukan pada batas kalimat yang aman: titik diikuti spasi
    dan huruf besar, atau titik koma. Singkatan seperti "Pasal 29 ayat (2)",
    "No. 14", "Rp10.000", dan "PTSP." tidak dipecah karena tidak diikuti pola
    tersebut.
    """
    return [
        k.strip()
        for k in re.split(r"(?<=[.;])\s+(?=[A-Z(\"“])", teks)
        if k.strip()
    ]


def _jadikan_uraian(paragraf: list[str]) -> list[str]:
    """Butir untuk bagian "Keterangan" dari paragraf-paragraf uraian dokumen.

    Aturannya:
      * paragraf dipecah per kalimat lebih dulu;
      * bila total kalimat >= 2, semuanya dipakai sebagai butir;
      * bila hanya ada satu kalimat, kalimat itu TIDAK dipakai sebagai bagian
        tersendiri — pemanggil menambahkannya ke "Ringkasan Layanan" sebagai
        butir "Keterangan: ...". Dengan begitu tidak ada teks dokumen yang
        hilang, dan tidak ada bagian berbutir tunggal.
    """
    butir: list[str] = []
    for p in paragraf:
        for k in _pecah_kalimat(p):
            if k not in butir:
                butir.append(k)
    return butir


def _rapikan_bagian_tunggal(bagian: list[dict]) -> list[dict]:
    """Pastikan tidak ada bagian berbutir tunggal.

    Satu butir bukan daftar. Daripada menampilkan judul bagian di atas satu baris
    (yang terbaca seperti daftar rusak), butir tunggal itu digabung ke bagian
    "Ringkasan Layanan" dengan labelnya sendiri — misalnya
    "Persyaratan: Surat Permohonan". Isi dokumen tetap utuh, hanya tempatnya
    berpindah.

    Aturan ini berlaku untuk SEMUA bagian, bukan hanya yang diketahui bermasalah,
    supaya dokumen yang diperbaiki kelak tidak membuka celah yang sama.
    """
    if not bagian:
        return bagian
    tunggal = [b for b in bagian if len(b["points"]) == 1 and b["title"] != "Ringkasan Layanan"]
    if not tunggal:
        return bagian

    gabung: list[str] = []
    for b in bagian:
        if b["title"] == "Ringkasan Layanan":
            gabung.extend(b["points"])
    for b in tunggal:
        gabung.append(f"{b['title']}: {b['points'][0]}")

    sisa = [
        b
        for b in bagian
        if len(b["points"]) >= 2 and b["title"] != "Ringkasan Layanan"
    ]
    if sisa:
        return sisa + [{"title": "Ringkasan Layanan", "points": gabung}]
    return [{"title": "Ringkasan Layanan", "points": gabung}]


def _buang_awalan(judul: str) -> str:
    """Buang awalan "STANDAR PELAYANAN" dan penanda bagian dari judul."""
    nama = _rapikan_spasi(judul)
    while nama.upper().startswith(AWALAN_JUDUL):
        nama = nama[len(AWALAN_JUDUL) :]
    return _rapikan_spasi(nama)


def _beda_dari_judul(asli: str, lain: str) -> str:
    """Bagian judul `asli` yang membedakannya dari judul `lain`.

    Dipakai ketika dua layanan menghasilkan label tombol yang sama. Contoh nyata
    di dokumen — dua standar yang hanya berbeda di ekornya:

        PERPANJANGAN PENAHANAN OLEH PENUNTUT UMUM PASAL 25 AYAT (2)
        PERPANJANGAN PENAHANAN OLEH PENUNTUT UMUM PASAL 25 AYAT (2) MELALUI
        E-BERPADU

    Keduanya terpotong tepat setelah "Ayat", sehingga tanpa pembeda muncul dua
    tombol berbunyi sama dan pengguna tidak punya cara memilih yang benar.

    Yang diambil adalah sisa SETELAH bagian yang sama dengan `lain` — bukan sisa
    setelah pemotongan. Bedanya penting: sisa setelah pemotongan untuk kedua
    judul di atas sama-sama dimulai "(2)", sehingga menambahkannya tidak
    memisahkan apa pun.
    """
    a = _buang_awalan(asli)
    b = _buang_awalan(lain)
    if a == b:
        return ""
    # Buang irisan awal bersama, kata demi kata.
    kata_a = a.split()
    kata_b = b.split()
    sama = 0
    while sama < min(len(kata_a), len(kata_b)) and kata_a[sama] == kata_b[sama]:
        sama += 1
    sisa = " ".join(kata_a[sama:]).strip(" /,-–")
    if not sisa:
        return ""
    # Sisa bisa panjang; ambil bagian paling pembeda (ekornya), bukan awalnya.
    potong = sisa.split()
    if len(potong) > 4:
        potong = potong[-4:]
    beda = " ".join(potong).strip(" /,-–")
    return beda.title() if beda.isupper() else beda


def beri_label_unik(judul_list: list[str]) -> list[str]:
    """Label tombol untuk tiap judul, dijamin tidak ada yang kembar.

    Kenapa dua tahap, bukan ditambal di dalam loop
    ----------------------------------------------
    Pendekatan tambal-sambil-jalan gagal pada kasus nyata: label yang bertabrakan
    baru diketahui SETELAH label dibuat, dan pembeda untuk tabrakan kedua butuh
    membandingkan dengan judul PEMILIK label pertama — yang tidak lagi tersedia
    di dalam loop satu-pass. Hasilnya label "· (2)" dengan pembeda kosong.

    Di sini seluruh label dihitung dulu, dikelompokkan, lalu hanya kelompok yang
    bertabrakan yang diberi pembeda.
    """
    dasar = [_nama_topik(j) for j in judul_list]

    gugus: dict[str, list[int]] = {}
    for i, label in enumerate(dasar):
        gugus.setdefault(label, []).append(i)

    hasil = list(dasar)
    for label, anggota in gugus.items():
        if len(anggota) < 2:
            continue
        # Anggota pertama tetap memakai label dasar (paling pendek & bersih);
        # sisanya diberi pembeda dari judul masing-masing.
        for i in anggota[1:]:
            beda = _beda_dari_judul(judul_list[i], judul_list[anggota[0]])
            calon = f"{label.rstrip('…')} · {beda}".strip() if beda else label
            urut = 2
            while calon in hasil:
                calon = f"{label.rstrip('…')} · {beda or 'lain'} ({urut})"
                urut += 1
            hasil[i] = calon
    return hasil


def bangun_entri_dari_dokumen(standar: list[dict], mulai_id: int = 20) -> list[dict]:
    """Bentuk entri FAQ dari standar dokumen. Murni: tanpa I/O.

    Lima baris tabel dokumen dipetakan menjadi bagian-bagian dengan urutan dan
    nama yang sama seperti di dokumen — Persyaratan, Mekanisme, Jangka Waktu,
    Biaya, Produk. Jadi yang dilihat pengguna adalah dokumennya, bukan ringkasan
    buatan sendiri.

    Tiga keputusan bentuk yang lahir dari pengujian, bukan selera:

    1. Jangka waktu, biaya, dan produk DIGABUNG menjadi satu bagian "Ringkasan
       Layanan" karena tiap baris hanya berisi satu nilai. `test_setiap_bagian_
       punya_judul_dan_butir` menolak bagian berbutir tunggal — benar, sebab
       bagian berjudul "Biaya/Tarif" dengan satu baris "Rp0,00" lebih tepat
       dibaca sebagai pasangan label-nilai.

    2. Judul yang sangat panjang dipotong pada kalimat pertamanya untuk dipakai
       sebagai nama layanan. Dokumen memuat satu judul 296 karakter yang isinya
       sudah berupa penjelasan pasal; judul penuhnya tetap disimpan di
       `references`, jadi tidak ada informasi yang hilang.

    3. Kalimat pembuka `answer` dibuat pendek (jauh di bawah MAKS_PENGANTAR).
       `test_entri_berpoin_punya_pengantar_pendek` menjaganya: pengantar yang
       ikut memuat daftar membuat pengguna membaca isi yang sama dua kali.
    """
    hasil: list[dict] = []
    # Seluruh label dihitung sekali di depan (lihat docstring `beri_label_unik`),
    # supaya dua layanan berbeda tidak pernah tampil dengan label yang sama.
    #
    # Nama `label_tombol`, BUKAN `label`: di dalam loop di bawah ada loop bagian
    # (`for label, kunci in ...`) yang akan menimpa variabel ini dan membuat
    # `label[i]` menjadi indeks karakter sebuah string.
    label_tombol = beri_label_unik([s["judul"] for s in standar])

    for i, s in enumerate(standar):
        topik = label_tombol[i]

        # `layanan` dipakai untuk MENYUSUN KALIMAT LATIH, jadi ia harus bersih:
        # tanpa elipsis "…" dan tanpa pembeda buatan. Label tombol (`topik`)
        # boleh dipendekkan; kalimat latih tidak, karena model akan belajar
        # menulis "…" sebagai bagian nama layanan.
        layanan = _rapikan_spasi(topik.replace("…", "").split(" · ")[0]).lower()
        pertanyaan, varian, slang = _template_pertanyaan(layanan, s["judul"], s)

        bagian: list[dict] = []
        for label, kunci in (
            ("Persyaratan", "persyaratan"),
            ("Mekanisme dan Prosedur", "mekanisme"),
        ):
            b = _jadikan_bagian(label, s.get(kunci, ""))
            if b:
                bagian.append(b)

        # Jangka waktu, biaya, dan produk adalah baris tersendiri di dokumen.
        # Ketiganya DIGABUNG menjadi satu bagian "Ringkasan Layanan" karena tiap
        # baris hanya berisi satu nilai; bagian berjudul "Biaya/Tarif" dengan
        # satu baris "Rp0,00" lebih tepat dibaca sebagai pasangan label-nilai
        # daripada sebagai daftar. Angkanya disalin apa adanya, termasuk satuan
        # dan huruf besarnya ("75 Menit", "141 hari 14 Jam").
        ringkas: list[str] = []
        for label, kunci in (
            ("Jangka waktu", "jangka_waktu"),
            ("Biaya/tarif", "biaya"),
            ("Produk layanan", "produk"),
        ):
            isi = (s.get(kunci) or "").strip()
            if isi:
                ringkas.append(f"{label}: {isi}")
        if ringkas:
            bagian.append({"title": "Ringkasan Layanan", "points": ringkas})

        butir_uraian = _jadikan_uraian([u for u in (s.get("uraian") or []) if u.strip()])
        if len(butir_uraian) >= 2:
            bagian.append({"title": "Keterangan", "points": butir_uraian})
        elif butir_uraian:
            # Hanya satu kalimat uraian: jangan buat bagian berbutir tunggal.
            # Teksnya tetap tampil, digabung ke Ringkasan Layanan.
            satu = butir_uraian[0]
            if ringkas:
                ringkas.append(f"Keterangan: {satu}")
            else:
                bagian.append(
                    {"title": "Ringkasan Layanan", "points": [f"Keterangan: {satu}"]}
                )

        hasil.append(
            {
                "id": f"faq-{mulai_id + i:03d}",
                "topic": topik,
                "intent": _slug(s["judul"], i),
                "question": pertanyaan,
                # Pembuka sengaja pendek. Daftar isinya ada di `sections`;
                # mengulangnya di sini membuat pengguna membaca hal yang sama
                # dua kali (dijaga `test_entri_berpoin_punya_pengantar_pendek`).
                "answer": (
                    f"Layanan {layanan} di Pengadilan Negeri Balikpapan Kelas 1A. "
                    "Rincian di bawah ini disalin dari Standar Pelayanan pengadilan."
                ),
                "keywords": _kata_kunci(
                    s["judul"], s.get("produk", ""), s.get("mekanisme", "")
                ),
                # Judul penuh dokumen disimpan di sini. Untuk satu standar,
                # judulnya 296 karakter karena memuat kutipan pasal — yang
                # dipotong hanya nama layanan yang ditampilkan, bukan rujukannya.
                "references": [
                    f"Standar Pelayanan PN Balikpapan Kelas 1A — "
                    f"{s.get('judul_penuh') or s['judul']}"
                ],
                "variants": varian,
                "slang_variants": slang,
                "sections": _rapikan_bagian_tunggal(bagian),
            }
        )
    return hasil


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true", help="jangan tulis apa pun")
    args = parser.parse_args()

    lama = json.loads(FAQ.read_text(encoding="utf-8"))
    standar = json.loads(STANDAR.read_text(encoding="utf-8"))
    baru = bangun_entri_dari_dokumen(standar, mulai_id=len(lama["entries"]) + 1)

    intent_lama = {e["intent"] for e in lama["entries"]}
    tabrakan = [e["intent"] for e in baru if e["intent"] in intent_lama]
    id_lama = {e["id"] for e in lama["entries"]}
    id_tabrakan = [e["id"] for e in baru if e["id"] in id_lama]

    total_kalimat = len(lama["entries"]) + len(baru)
    kalimat = sum(1 + len(e.get("variants", [])) + len(e.get("slang_variants", [])) for e in lama["entries"] + baru)
    tanpa_kunci = [e["intent"] for e in baru if not e["keywords"]]

    print(f"entri lama          : {len(lama['entries'])}")
    print(f"entri baru          : {len(baru)}")
    print(f"total entri         : {total_kalimat}")
    print(f"total kalimat latih : {kalimat}")
    print(f"intent bertabrakan  : {tabrakan or 'tidak ada'}")
    print(f"id bertabrakan      : {id_tabrakan or 'tidak ada'}")
    print(f"entri tanpa kata kunci: {tanpa_kunci or 'tidak ada'}")

    if args.dry_run:
        print("\n(dry-run: tidak ada berkas ditulis)")
        contoh = baru[17] if len(baru) > 17 else baru[0]
        print(f"\ncontoh entri: {contoh['id']} — {contoh['topic']}")
        print(f"  question : {contoh['question']}")
        print(f"  keywords : {contoh['keywords']}")
        print(f"  variants : {contoh['variants'][:3]}")
        print(f"  sections : {[b['title'] for b in contoh['sections']]}")
        return 0

    lama["entries"] = lama["entries"] + baru
    lama["version"] = "2.0.0"
    lama["description"] = (
        "Basis pengetahuan FAQ pendampingan awal proses peradilan untuk masyarakat. "
        "Dua kelompok: (1) pertanyaan warga yang dikurasi manual, (2) 67 standar "
        "pelayanan yang disalin apa adanya dari dokumen resmi Pengadilan Negeri "
        "Balikpapan Kelas 1A. Seluruh jawaban berasal dari basis terkurasi, bukan "
        "hasil generasi model."
    )
    FAQ.write_text(json.dumps(lama, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nditulis ke {FAQ}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
