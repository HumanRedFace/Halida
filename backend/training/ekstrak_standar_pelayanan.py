"""Ekstrak Standar Pelayanan dari DATA.docx menjadi data terstruktur.

Kenapa berkas ini ada
---------------------
`data/DATA.docx` adalah dokumen resmi Pengadilan Negeri Balikpapan Kelas 1A.
Isinya 67 standar pelayanan, dan tiap standar berbentuk tabel dengan lima baris
yang sama: Persyaratan, Sistem/Mekanisme/Prosedur, Jangka Waktu Pelayanan,
Biaya/Tarif, Produk Layanan.

Lima baris itu kebetulan persis bentuk `sections` yang sudah didukung sistem
(judul + butir), jadi dokumen ini tidak perlu "dibaca" model bahasa untuk
diubah menjadi pengetahuan — cukup dipetakan.

Dokumen hanya DIBACA. Berkas ini tidak menulis apa pun ke dalam `data/`.

Keluaran
--------
`backend/data/standar_pelayanan.json` — 67 catatan, satu per standar, lengkap
dengan judul, uraian, lima bagian tabel, dan nomor urut asalnya di dokumen.

Cara pakai
----------
    cd backend
    ../.venv/bin/python -m training.ekstrak_standar_pelayanan
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

SUMBER = BACKEND_ROOT.parent / "data" / "DATA.docx"
KELUARAN = BACKEND_ROOT / "data" / "standar_pelayanan.json"

# Paragraf pendek yang BUKAN judul standar, melainkan penanda bagian dokumen.
# Tanpa daftar ini, "PERDATA" tepat setelah sebuah judul akan tersambung
# menjadi "STANDAR PELAYANAN ... PERDATA" — judul palsu yang tidak ada di
# dokumen.
PEMISAH_BAGIAN = frozenset(
    {"PERDATA", "PIDANA", "HUKUM", "ALAMAT", "JAM PELAYANAN", "PIAGAM PENGHARGAAN"}
)

# Awalan kata sambung yang menandakan sebuah baris adalah lanjutan judul yang
# terpotong dua baris. Contoh nyata di dokumen:
#   "STANDAR PELAYANAN PERPANJANGAN PENAHANAN OLEH PENYIDIK DAN PENUNTUT"
#   "UMUM PASAL 29 AYAT (2) (3) KUHAP"
AWALAN_SAMBUNGAN = ("PASAL", "UMUM", "MELALUI", "SECARA", "KUHAP")

PANJANG_JUDUL_MAKS = 130

# Batas panjang baris yang masih mungkin merupakan lanjutan judul. Judul di
# dokumen ini pecah pada ~70 karakter, sedangkan kalimat penjelas pertama
# selalu jauh lebih panjang. Dipakai bersama syarat "tidak diakhiri titik":
# kalimat penjelas selalu diakhiri titik, judul tidak pernah.
PANJANG_SAMBUNGAN_MAKS = 70

# Nama baris tabel sebagaimana tertulis di dokumen. "Pesyaratan" memang salah
# ketik di dokumen aslinya dan dipertahankan apa adanya — kalau dokumennya
# diperbaiki, kunci inilah yang perlu disesuaikan.
BARIS_PESYARATAN = ("Pesyaratan", "Persyaratan")
BARIS_MEKANISME = ("Sistem,\nMekanisme,\nDan Prosedur", "Sistem, Mekanisme, Dan Prosedur")
BARIS_WAKTU = ("Jangka Waktu\nPelayanan", "Jangka Waktu Pelayanan")
BARIS_BIAYA = ("Biaya/ Tarif", "Biaya/Tarif")
BARIS_PRODUK = ("Produk Layanan",)


@dataclass
class Standar:
    """Satu standar pelayanan sebagaimana tertulis di dokumen."""

    urutan: int
    judul: str
    # Judul persis seperti di dokumen. Berbeda dari `judul` hanya untuk standar
    # yang judulnya kepanjangan (lihat `_potong_judul_panjang`); dipakai sebagai
    # rujukan supaya kutipan pasal di judul asli tidak hilang.
    judul_penuh: str = ""
    uraian: list[str] = field(default_factory=list)
    persyaratan: str = ""
    mekanisme: str = ""
    jangka_waktu: str = ""
    biaya: str = ""
    produk: str = ""


def _iter_blok(dokumen: Document):
    """Telusuri isi dokumen sesuai urutan aslinya, paragraf dan tabel silih berganti.

    `Document.paragraphs` saja tidak cukup: ia melewati tabel, sehingga isi
    standar (yang seluruhnya berupa tabel) tidak akan pernah terbaca.
    """
    for anak in dokumen.element.body.iterchildren():
        if anak.tag.endswith("}p"):
            yield Paragraph(anak, dokumen)
        elif anak.tag.endswith("}tbl"):
            yield Table(anak, dokumen)


def _ambil(baris: dict[str, str], kunci_kemungkinan: tuple[str, ...]) -> str:
    """Ambil nilai baris tabel dengan beberapa kemungkinan nama kunci.

    Dokumen aslinya menulis "Pesyaratan" (kurang satu huruf). Membaca dua
    kemungkinan membuat ekstraksi tidak pecah bila dokumen diperbaiki kelak.
    """
    for kunci in kunci_kemungkinan:
        if kunci in baris:
            return baris[kunci].strip()
    return ""


def _baris_tabel(tabel: Table) -> dict[str, str]:
    return {baris.cells[0].text.strip(): baris.cells[1].text.strip() for baris in tabel.rows}


def _apakah_judul(teks: str) -> bool:
    return (
        teks.isupper()
        and 6 < len(teks) < PANJANG_JUDUL_MAKS
        and teks not in PEMISAH_BAGIAN
    )


def _apakah_sambungan_judul(teks: str) -> bool:
    """True bila paragraf ini lanjutan judul yang terpotong dua baris.

    Tiga syarat, semuanya diperlukan:
      1. bukan penanda bagian ("PERDATA") — kalau tidak, penanda yang berdiri
         sendiri setelah judul akan menempel dan membentuk judul palsu;
      2. pendek, tidak diakhiri titik — kalimat penjelas selalu diakhiri titik,
         judul tidak pernah;
      3. diawali kata sambung khas judul, ATAU memuat istilah judul seperti
         "E-Court"/"KUHAP".

    Syarat 3 dikembangkan setelah satu kasus nyata lolos: judul
    "...UPAYA HUKUM BANDING PERKARA PERDATA" dipecah menjadi baris kedua
    "SECARA ELEKTRONIK (E-Court) TK PERTAMA" yang TIDAK berhuruf besar semua
    karena ada "E-Court". Pemeriksaan huruf besar saja melewatkannya, sehingga
    potongan judul itu jatuh ke uraian dan judulnya kehilangan bagian penting.
    """
    if not teks or teks in PEMISAH_BAGIAN:
        return False
    if len(teks) > PANJANG_SAMBUNGAN_MAKS or teks.endswith("."):
        return False
    atas = teks.upper()
    return atas.startswith(AWALAN_SAMBUNGAN) or "E-COURT" in atas or "KUHAP" in atas


def _rapikan_judul(bagian: list[str]) -> str:
    gabung = re.sub(r"\s+", " ", " ".join(bagian)).strip()
    # Dokumen menulis "STANDAR PELAYANAN STANDAR PELAYANAN" pada satu tempat.
    while gabung.startswith("STANDAR PELAYANAN STANDAR PELAYANAN"):
        gabung = gabung[len("STANDAR PELAYANAN ") :]
    return gabung


def _potong_judul_panjang(judul: str) -> str:
    """Potong judul yang isinya sudah berupa penjelasan pasal.

    Satu standar di dokumen berjudul 296 karakter:

        "STANDAR PELAYANAN Permohonan Peninjauan Kembali (PK) Mahkamah Agung
         dengan alasan adanya bukti baru atau novum (noviter reperta) diatur
         dalam Pasal 67 huruf a Undang-Undang Nomor 14 Tahun 1985 ..."

    Itu bukan judul lagi, melainkan kalimat pengantar yang ikut berbaris besar.
    Nama layanannya berhenti di titik pertama ("...adanya bukti baru atau
    novum (noviter reperta)").

    Judul PENUH tetap disimpan di `Standar.judul` dan dipakai sebagai rujukan;
    yang dipotong hanya nama yang ditampilkan ke pengguna. Alasannya praktis:
    nama 296 karakter tidak bisa dipakai sebagai judul kartu di antarmuka, dan
    tidak muat sebagai kalimat pertanyaan.
    """
    if len(judul) <= PANJANG_JUDUL_MAKS:
        return judul
    # Kalimat pertama yang diakhiri titik, bila ada dan cukup panjang.
    kalimat = re.match(r"^(.{40,}?\.)(?:\s|$)", judul) or re.match(
        r"^(.{60,}?)(?:\s+diatur\s+|\s+sebagaimana\s+|\s+yang\s+diatur\s+)", judul
    )
    if kalimat:
        calon = kalimat.group(1).strip().rstrip(".")
        if 20 < len(calon) <= PANJANG_JUDUL_MAKS:
            return calon
    # Tidak ada titik: potong pada batas kata terakhir sebelum batas panjang.
    potong = judul[:PANJANG_JUDUL_MAKS].rsplit(" ", 1)[0]
    return potong


def ekstrak(path: Path = SUMBER) -> list[Standar]:
    """Baca dokumen dan kembalikan seluruh standar pelayanan yang ditemukan."""
    dokumen = Document(str(path))
    hasil: list[Standar] = []
    judul: list[str] = []
    uraian: list[str] = []
    mode_uraian = False

    for blok in _iter_blok(dokumen):
        if isinstance(blok, Paragraph):
            teks = blok.text.strip()
            if not teks:
                continue
            if teks.startswith("STANDAR PELAYANAN"):
                judul, uraian, mode_uraian = [teks], [], True
            elif mode_uraian and _apakah_sambungan_judul(teks):
                judul.append(teks)
            elif mode_uraian and teks in PEMISAH_BAGIAN:
                # Penanda bagian ("PERDATA", "PIDANA") bukan isi layanan. Dulu
                # baris ini jatuh ke `uraian` sehingga muncul sebagai butir
                # "Keterangan: PERDATA" — isi dokumen yang terbaca sebagai
                # keterangan padahal hanya judul bab.
                continue
            elif mode_uraian:
                uraian.append(teks)
        else:
            if not judul:
                continue
            baris = _baris_tabel(blok)
            judul_penuh = _rapikan_judul(judul)
            hasil.append(
                Standar(
                    urutan=len(hasil),
                    judul=_potong_judul_panjang(judul_penuh),
                    judul_penuh=judul_penuh,
                    # Paragraf pertama biasanya definisi singkat layanan; sisanya
                    # sering catatan teknis panjang. Semua disimpan agar tidak ada
                    # isi dokumen yang hilang tanpa jejak.
                    uraian=uraian,
                    persyaratan=_ambil(baris, BARIS_PESYARATAN),
                    mekanisme=_ambil(baris, BARIS_MEKANISME),
                    jangka_waktu=_ambil(baris, BARIS_WAKTU),
                    biaya=_ambil(baris, BARIS_BIAYA),
                    produk=_ambil(baris, BARIS_PRODUK),
                )
            )
            judul, uraian, mode_uraian = [], [], False

    return hasil


def main() -> int:
    if not SUMBER.exists():
        print(f"Sumber tidak ditemukan: {SUMBER}")
        return 1

    standar = ekstrak()
    KELUARAN.write_text(
        json.dumps(
            [
                {
                    **asdict(item),
                    "sumber": f"{SUMBER.name} — Pengadilan Negeri Balikpapan Kelas 1A",
                }
                for item in standar
            ],
            ensure_ascii=False,
            indent=1,
        ),
        encoding="utf-8",
    )

    kosong = [s for s in standar if not s.persyaratan or not s.mekanisme]
    tanpa_waktu = [s for s in standar if not s.jangka_waktu]
    print(f"standar terekstrak : {len(standar)}")
    print(f"tanpa persyaratan/mekanisme : {len(kosong)}")
    print(f"tanpa jangka waktu          : {len(tanpa_waktu)}")
    print(f"ditulis ke : {KELUARAN}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
