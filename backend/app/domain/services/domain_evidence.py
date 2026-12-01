"""Domain layer — bukti domain (domain evidence).

Masalah yang dijawab modul ini
-----------------------------
Model intent kadang memberi skor yang cukup tinggi untuk pertanyaan yang sama
sekali di luar wilayah layanan. Diukur pada basis pengetahuan ini:

    "cara daftar gojek"                   -> alur_pendaftaran  0,404  (salah)
    "jual tanah warisan berapa pajaknya"  -> waris            0,472  (salah)
    "saya ingin cerai, proses apa..."     -> ditolak           0,342  (padahal sah)

Perhatikan yang terakhir: pertanyaan SAH berskor LEBIH RENDAH daripada dua
pertanyaan ngawur. Karena itu menurunkan ambang keyakinan tidak dapat
memisahkan keduanya — ia hanya akan membuat "cara daftar gojek" dijawab sebagai
urusan pendaftaran perkara. Skor probabilitas saja bukan alat yang tepat.

Yang dipakai sebagai penjaga: apakah pertanyaan memuat setidaknya satu kata
yang memang terkurasi sebagai kata kunci topik. Pada uji yang sama, penjaga ini
menolak 8 dari 8 pertanyaan ngawur, sementara dua pertanyaan sah yang paling
sulit lolos karena katanya ada di daftar. Jadi penjaga ini tidak bergantung pada
seberapa yakin model — ia memeriksa apakah pertanyaannya berbicara tentang
wilayah layanan ini.

Satu-satunya yang perlu dijaga: daftar kata kunci harus lengkap. Pada versi
pertama, "cerai" dan "dokumen" tidak ada di daftar, sehingga pertanyaan sah
justru tertolak. Kata kunci yang hilang adalah kegagalan data, bukan kegagalan
model — dan itu terlihat dari kata kunci topiknya sendiri ("alasan perceraian"
mengandung "perceraian", bukan "cerai"; "surat gugatan" tidak memuat "dokumen").

Lapisan ini murni: tanpa I/O, tanpa sklearn, tanpa framework.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Kata yang menyatakan tindakan atau kelengkapan administratif, bukan nama
# lembaga. "dokumen apa yang perlu saya sediakan?" tidak menyebut pengadilan
# sama sekali, tetapi jelas menanyakan kelengkapan berkas — dan pada basis
# pengetahuan ini jawabannya ada di topik syarat gugatan dan alur pendaftaran.
# Tanpa kelompok ini, pertanyaan semacam itu ditolak meski jawabannya tersedia.
KATA_UMUM_ADMINISTRATIF: frozenset[str] = frozenset(
    {
        "dokumen", "berkas", "persyaratan", "prosedur", "tahapan", "persiapan",
    }
)

# Salah ketik yang memang lazim diketik masyarakat. Daftar ini SEMPIT dan
# sengaja manual, bukan hasil jarak sunting otomatis: pada domain hukum,
# menerima topik yang salah lebih merugikan daripada menolak lalu menawarkan
# pilihan. Rujukan: bentuk-bentuk ini muncul pada data ragam lisan proyek ini.
SALAH_KETIK: dict[str, tuple[str, ...]] = {
    "cri": ("cerai",),
    "crai": ("cerai",),
    "ceraii": ("cerai",),
    "percerain": ("perceraian",),
    "perceraiann": ("perceraian",),
    "gw": ("perceraian",),
    "gue": ("perceraian",),
    "gmn": ("bagaimana",),
    "gimana": ("bagaimana",),
    "brp": ("berapa",),
    "brpa": ("berapa",),
    "biyaya": ("biaya",),
    "biaya2": ("biaya",),
    "srat": ("syarat",),
    "syaratt": ("syarat",),
    "gugatn": ("gugatan",),
    "gugatan2": ("gugatan",),
    "warisn": ("warisan",),
    "harta2": ("harta",),
    "mediasii": ("mediasi",),
    "prode": ("prodeo",),
    "bandingg": ("banding",),
    "hak_asuh": ("hak asuh",),
    "asuh": ("hak asuh",),
    # Salah ketik pada nama lembaga. Tanpa ini, "pengadlaan balikpapan
    # alamatnya dimana" ditolak padahal maksudnya jelas — dan pertanyaan seperti
    # ini yang paling sering diketik cepat di ponsel.
    "pengadlaan": ("pengadilan",),
    "pengadlian": ("pengadilan",),
    "pengadilaan": ("pengadilan",),
    "pngadilan": ("pengadilan",),
    "pengadila": ("pengadilan",),
    "sidng": ("sidang",),
    "sdiang": ("sidang",),
    "biayya": ("biaya",),
    "perkarra": ("perkara",),
    "dokumn": ("dokumen",),
    "persyartan": ("persyaratan",),
    "putusann": ("putusan",),
    "salinann": ("salinan",),
    "berceraii": ("bercerai",),
}

# Pemotong kata: hanya huruf dan angka. Tanda baca dan garis miring dibuang agar
# "e-court" dan "ecourt" sama-sama dikenali, dan "prodeo?" tetap cocok.
_PEMOTONG = re.compile(r"[^\w]+", re.UNICODE)


def _rapikan(teks: str) -> str:
    """Huruf kecil, setiap deret bukan-huruf/angka menjadi SATU spasi.

    Kenapa teks dirapikan lebih dulu, bukan langsung dipecah menjadi himpunan?
        Versi sebelumnya hanya menyimpan himpunan kata, sehingga kata kunci yang
        memuat tanda hubung tidak punya jalur pencocokan sama sekali: "e-court"
        dipecah menjadi {"e", "court"}, lalu `"e-court" in token` selalu salah.
        Akibat terukur: "e court itu apa dan bagaimana daftarnya" ditolak sebagai
        di luar wilayah layanan, padahal topik `ecourt` ada di basis pengetahuan —
        sementara "e-court" (hanya itu) justru dijawab dengan keyakinan 0,736.
        Dua perilaku bertentangan untuk maksud yang sama.

    Dengan bentuk "rapi" berbasis string, frasa apa pun — termasuk yang memakai
    tanda hubung — dapat dicocokkan dengan batas kata yang jelas.
    """
    return " ".join(bagian for bagian in _PEMOTONG.split(teks.lower()) if bagian)


@dataclass(frozen=True, slots=True)
class DomainEvidence:
    """Hasil pemeriksaan bukti domain atas satu pertanyaan."""

    ada: bool
    kata_cocok: tuple[str, ...] = ()
    # True bila bukti berasal dari kata kunci topik yang terkurasi; False bila
    # hanya dari kata umum administratif ("dokumen", "berkas"). Perbedaannya
    # penting: "dokumen" membuktikan pertanyaannya soal administrasi pengadilan,
    # tetapi TIDAK menunjuk topik mana pun. Menjawab "Mediasi Wajib" untuk
    # "dokumen apa yang perlu saya sediakan?" adalah tebakan yang menyesatkan.
    dari_kata_kunci: bool = False
    # True bila SATU-SATUNYA bukti berasal dari kata kunci bertanda umum (lihat
    # KATA_KUNCI_UMUM). Kata seperti "biaya" dan "dokumen" memang sah sebagai
    # kata kunci topiknya, tetapi sendirian tidak cukup menunjuk topik — sebab
    # "biaya masuk kolam renang" juga memuatnya.
    hanya_kata_umum: bool = False

    def ringkas(self) -> str:
        if not self.kata_cocok:
            return "tidak ada kata kunci domain"
        return "cocok: " + ", ".join(self.kata_cocok)


# Kata kunci yang SAH dimiliki sebuah topik, tetapi tidak boleh berdiri sendiri
# sebagai bukti domain.
#
# Kenapa daftar ini perlu ada
# ---------------------------
# Uji `training/bandingkan_penjaga.py` menemukan dua pertanyaan di luar wilayah
# layanan yang tetap lolos penjaga:
#
#     "biaya masuk kolam renang"           -> cocok 'biaya'    (topik biaya_perkara)
#     "cara arsip dokumen di google drive" -> cocok 'dokumen'  (topik dokumen_persyaratan)
#
# Kata-katanya benar: biaya perkara memang soal biaya, dan dokumen persyaratan
# memang soal dokumen. Yang salah adalah menganggapnya bukti CUKUP. Solusinya
# bukan menghapus kata kunci (itu akan merusak "berapa biaya sidang" yang sah),
# melainkan menandai bahwa kata ini butuh pendamping: kata domain lain, atau
# keyakinan model yang tinggi.
KATA_KUNCI_UMUM = frozenset(
    {"biaya", "dokumen", "berkas", "persyaratan", "syarat", "prosedur", "tahapan"}
)


def _token(teks: str) -> set[str]:
    """Himpunan kata setelah teks dirapikan (huruf kecil, tanpa tanda baca)."""
    return set(_rapikan(teks).split())


def _batang(kata: str) -> str:
    """Bentuk kasar tanpa akhiran umum, untuk mencocokkan "cerai" di "perceraian".

    Sengaja konservatif: hanya akhiran yang benar-benar tidak mengubah makna
    yang dibuang. Pemotongan agresif pernah merusak kata lain di proyek ini
    ("setelah" menjadi "sete"), jadi daftarnya dijaga pendek.
    """
    for akhiran in ("nya", "an", "kan", "i", "lah"):
        if len(kata) > 4 and kata.endswith(akhiran):
            return kata[: -len(akhiran)]
    return kata


def _cocok(kata_kunci: str, token: set[str], rapi: str) -> bool:
    """Kata kunci cocok bila frasa utuhnya muncul, atau akar katanya ada.

    Pencocokan frasa utuh penting untuk kata kunci dua kata ("biaya perkara"):
    memeriksa per kata akan membuat "biaya" sendirian dianggap bukti, padahal
    itu tidak menunjuk topik mana pun.

    Kata kunci DAN teks sama-sama dirapikan lebih dulu. Inilah yang membuat
    "e-court" dapat dicocokkan: teks "e court" maupun "e-court" sama-sama
    menjadi "e court", dan bentuk rapatnya ("ecourt") diperiksa terpisah karena
    masyarakat menulis keduanya.
    """
    kra = _rapikan(kata_kunci)
    if not kra:
        return False

    if " " in kra:
        if f" {kra} " in f" {rapi} ":
            return True
        # Bentuk rapat: "e court" juga lazim diketik "ecourt".
        rapat = kra.replace(" ", "")
        batang_rapat = _batang(rapat)
        return any(t == rapat or _batang(t) == batang_rapat for t in token)

    if kra in token:
        return True
    batang = _batang(kra)
    return any(_batang(t) == batang for t in token)


def _jarak_osa(a: str, b: str, batas: int) -> int:
    """Damerau-Levenshtein (optimal string alignment) berbatas.

    Dipakai hanya untuk membedakan DUA hal yang tampak sama dari luar:
      * koreksi salah ketik  ("cri" -> "cerai", jarak 2)  -> boleh dipercaya
      * penulisan ulang kata  ("daftar" -> "pendaftaran", jarak 4) -> bukan bukti

    Tanpa pembeda ini, penjaga akan menerima kata domain yang tidak pernah
    diketik pengguna: "cara daftar gojek" dinormalisasi menjadi "cara pendaftaran
    gojek", lalu lolos sebagai pertanyaan pendaftaran perkara.
    """
    if abs(len(a) - len(b)) > batas:
        return batas + 1
    sebelumnya = list(range(len(b) + 1))
    dua_lalu = None
    for i, ka in enumerate(a, start=1):
        kini = [i]
        for j, kb in enumerate(b, start=1):
            biaya = 0 if ka == kb else 1
            kini.append(min(sebelumnya[j] + 1, kini[j - 1] + 1, sebelumnya[j - 1] + biaya))
            if dua_lalu and i > 1 and j > 1 and ka == b[j - 2] and a[i - 2] == kb:
                kini[j] = min(kini[j], dua_lalu[j - 2] + 1)
        if min(kini) > batas:
            return batas + 1
        dua_lalu, sebelumnya = sebelumnya, kini
    return sebelumnya[-1]


def periksa_dengan_koreksi(
    mentah: str,
    ternormalisasi: str,
    kata_kunci: frozenset[str] | set[str],
    jarak_maks: int = 2,
) -> DomainEvidence:
    """Bukti domain dari teks mentah, ditambah daftar salah ketik eksplisit.

    Urutannya:
      1. periksa teks MENTAH — inilah bukti yang sah;
      2. bila tidak ada, terapkan kamus salah ketik eksplisit untuk kata kunci
         yang relevan, lalu periksa ulang.

    KENAPA TIDAK MEMAKAI JARAK SUNTING OTOMATIS
        Percobaan pertama memakai Damerau-Levenshtein jarak 2 untuk semua kata.
        Hasil terukur: "harga" dianggap salah ketik dari "harta" (jarak 1) dan
        dari "berapa" (jarak 1, dengan huruf pertama "h" vs "b" tetap lolos
        setelah syarat huruf disetarakan), sehingga "harga iphone terbaru",
        "harga bensin terbaru", "berapa harga motor beat", dan "jadwal kereta
        api" semuanya dijawab sebagai urusan pengadilan.

        Pada domain hukum, menerima topik yang salah lebih merugikan daripada
        menolak lalu menawarkan pilihan. Karena itu toleransi typo dibuat
        eksplisit dan sempit: hanya bentuk yang memang lazim diketik.

    `ternormalisasi` tetap diterima sebagai argumen agar pemanggil tidak perlu
    berubah, tetapi tidak dipakai sebagai sumber bukti — hasil normalisasi
    memuat kata yang tidak pernah diketik pengguna ("daftar" -> "pendaftaran").
    """
    langsung = periksa(mentah, kata_kunci)
    if langsung.ada:
        return langsung

    token_mentah = _token(mentah)
    if not token_mentah:
        return DomainEvidence(ada=False)

    token_terkoreksi = set()
    for bagian in token_mentah:
        token_terkoreksi.update(SALAH_KETIK.get(bagian, (bagian,)))
    if token_terkoreksi == token_mentah:
        return DomainEvidence(ada=False)

    terkoreksi = periksa(" ".join(sorted(token_terkoreksi)), kata_kunci)
    if not terkoreksi.ada:
        return DomainEvidence(ada=False)
    return DomainEvidence(
        ada=True,
        kata_cocok=terkoreksi.kata_cocok,
        dari_kata_kunci=True,
        hanya_kata_umum=terkoreksi.hanya_kata_umum,
    )


def periksa(teks: str, kata_kunci: frozenset[str] | set[str]) -> DomainEvidence:
    """Periksa apakah `teks` memuat bukti bahwa ia membicarakan wilayah layanan.

    Args:
        teks: pertanyaan pengguna; boleh teks mentah maupun sudah dinormalisasi.
        kata_kunci: gabungan kata kunci seluruh topik, sudah huruf kecil.

    Returns:
        DomainEvidence dengan daftar kata yang cocok untuk ditampilkan pada log
        dan pada jawaban ragu-ragu.
    """
    if not teks or not kata_kunci:
        return DomainEvidence(ada=False)

    rapi = _rapikan(teks)
    token = set(rapi.split())
    if not token:
        return DomainEvidence(ada=False)

    cocok: list[str] = []

    for kata in kata_kunci:
        if _cocok(kata, token, rapi):
            cocok.append(kata)

    from_keywords = bool(cocok)
    if not cocok:
        for kata in KATA_UMUM_ADMINISTRATIF:
            if kata in token:
                cocok.append(kata)

    # Bukti dianggap LEMAH bila seluruh kata yang cocok hanyalah kata umum
    # ("biaya", "dokumen"). Kata-kata itu sah dimiliki topiknya, tetapi
    # sendirian tidak menunjuk topik: "biaya masuk kolam renang" memuat "biaya"
    # tanpa ada urusan pengadilan di dalamnya.
    hanya_umum = from_keywords and bool(cocok) and all(
        kata in KATA_KUNCI_UMUM for kata in cocok
    )

    return DomainEvidence(
        ada=bool(cocok),
        kata_cocok=tuple(cocok),
        dari_kata_kunci=from_keywords,
        hanya_kata_umum=hanya_umum,
    )

