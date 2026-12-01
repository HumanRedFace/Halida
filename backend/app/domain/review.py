"""Domain layer — antrean tinjauan (review queue).

Masalah yang dijawab modul ini
-----------------------------
Sistem ini menjawab dari 19 topik terkurasi. Setiap pertanyaan yang jatuh ke
jalur penolakan (fallback) adalah bukti bahwa ada kebutuhan nyata yang belum
terlayani — entah kata kuncinya kurang, entah topiknya belum ada. Sebelum
modul ini, informasi itu hilang: log uvicorn hanya mencatat status HTTP, dan
tidak ada satu pun cara mengetahui pertanyaan apa yang gagal dijawab.

Padahal daftar itu adalah aset terbesar produk ini. Menambah kata kunci dan
topik tanpa data pertanyaan nyata berarti menebak; dengan data itu, prioritas
kerja jadi jelas dan dapat dipertanggungjawabkan.

Kenapa di domain, bukan di router?
    "Apa yang dianggap perlu ditinjau" adalah aturan produk, bukan aturan HTTP.
    Menempatkannya di domain membuat aturan ini dapat diuji tanpa server, dan
    menjaga lapisan antarmuka tetap tipis.

Kenapa TIDAK menyimpan teks pertanyaan secara default?
    Pertanyaan warga memuat data pribadi (nama, alamat, sengketa keluarga).
    Untuk pertanyaan yang belum dikenali, sistem tidak dapat memastikan isinya
    benar-benar bebas data pribadi. Karena itu teks mentah disimpan hanya bila
    penyimpanan diaktifkan secara sadar lewat konfigurasi; yang selalu disimpan
    adalah sidik (hash) pertanyaan — cukup untuk menghitung frekuensi dan
    mendeteksi pertanyaan berulang, tanpa dapat dibaca kembali menjadi kalimat.

    Ini pilihan yang sengaja mengorbankan sedikit kemudahan demi menjaga
    pemilik data. Bila teks disimpan, berkasnya wajib diperlakukan sebagai data
    pribadi: dibatasi aksesnya dan dihapus sesuai kebijakan retensi.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Sequence

# Panjang sidik pertanyaan. Cukup untuk membedakan pertanyaan nyata satu sama
# lain, cukup pendek untuk dibaca manusia saat meninjau berkas.
SIDIK_PANJANG = 12

# Pemisah kata untuk sidik: hanya huruf dan angka. Tanda baca dibuang supaya
# "berapa biaya?" dan "berapa biaya" menghasilkan sidik yang sama.
_PEMISAH = re.compile(r"[^\w]+", re.UNICODE)


class AlasanTinjauan(str, Enum):
    """Mengapa sebuah pertanyaan masuk antrean tinjauan.

    Dipisahkan karena tindak lanjutnya berbeda: penolakan menandakan wilayah
    layanan yang belum tercakup, sedangkan jawaban ragu menandakan kata kunci
    atau data latih yang perlu diperkuat.
    """

    # Tidak ada bukti domain sama sekali: di luar wilayah layanan, atau kata
    # kuncinya belum terkurasi.
    DITOLAK_TANPA_BUKTI = "ditolak_tanpa_bukti"
    # Ada bukti domain tetapi modelnya tidak yakin: data latih / kata kunci lemah.
    KEYAKINAN_RENDAH = "keyakinan_rendah"
    # Dijawab tetapi pengguna menandai jawabannya tidak membantu.
    DINILAI_TIDAK_MEMBANTU = "dinilai_tidak_membantu"
    # Pengguna menyatakan jawabannya membantu. Bukan bahan perbaikan, tetapi
    # inilah satu-satunya angka yang mengukur manfaat dari sisi pengguna —
    # akurasi klasifikasi tidak sama dengan "jawaban ini berguna bagiku".
    DINILAI_MEMBANTU = "dinilai_membantu"


def sidik_pertanyaan(teks: str) -> str:
    """Sidik pendek pertanyaan yang sudah dirapikan.

    Dua hal dibuang sebelum di-hash: perbedaan kapitalisasi/spasi DAN tanda
    baca. Tanpa pembuangan tanda baca, "berapa biaya?" dan "berapa biaya"
    menghasilkan sidik berbeda padahal keduanya pertanyaan yang sama — rekap
    "pertanyaan berulang" jadi pecah dan angka frekuensinya turun tanpa alasan.
    """
    kata = [bagian for bagian in _PEMISAH.split(teks.lower()) if bagian]
    rapi = " ".join(kata)
    return hashlib.sha256(rapi.encode("utf-8")).hexdigest()[:SIDIK_PANJANG]


@dataclass(frozen=True, slots=True)
class CatatanTinjauan:
    """Satu kejadian yang layak ditinjau manusia.

    `teks` boleh kosong (None) bila penyimpanan teks tidak diaktifkan; `sidik`
    selalu ada sehingga frekuensi pertanyaan yang sama tetap terhitung.
    """

    waktu: datetime
    alasan: AlasanTinjauan
    sidik: str
    intent: str | None = None
    topik: str | None = None
    keyakinan: float = 0.0
    pita: str = ""
    teks: str | None = None

    def __post_init__(self) -> None:
        if not self.sidik:
            raise ValueError("CatatanTinjauan wajib punya sidik pertanyaan")
        if not 0.0 <= self.keyakinan <= 1.0:
            raise ValueError("keyakinan harus berada di rentang 0..1")

    @staticmethod
    def sekarang(
        alasan: AlasanTinjauan,
        pertanyaan: str,
        *,
        intent: str | None = None,
        topik: str | None = None,
        keyakinan: float = 0.0,
        pita: str = "",
        simpan_teks: bool = False,
    ) -> "CatatanTinjauan":
        """Buat catatan dengan waktu sekarang (UTC), tanpa perlu jam disuntik."""
        return CatatanTinjauan(
            waktu=datetime.now(timezone.utc),
            alasan=alasan,
            sidik=sidik_pertanyaan(pertanyaan),
            intent=intent,
            topik=topik,
            keyakinan=keyakinan,
            pita=pita,
            teks=pertanyaan if simpan_teks else None,
        )


@dataclass(frozen=True, slots=True)
class RingkasanTinjauan:
    """Rekap antrean untuk ditampilkan pada endpoint diagnostik.

    `pertanyaan_berulang` memuat sidik beserta jumlah kemunculannya, terurut
    dari yang paling sering. Inilah daftar kerja: pertanyaan yang paling sering
    ditolak adalah kandidat topik atau kata kunci berikutnya.
    """

    total: int
    per_alasan: dict[str, int] = field(default_factory=dict)
    pertanyaan_berulang: Sequence[tuple[str, int]] = ()
