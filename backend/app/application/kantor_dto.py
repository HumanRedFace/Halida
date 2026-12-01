"""
Kontrak data kantor — SATU definisi, dua pemakai.

Kenapa berkas ini ada
---------------------
Sebelumnya bentuk kantor ditulis dua kali: sebagai `KantorDto` di
`application/dto.py` dan lagi sebagai `KantorResponse` di
`interface/http/schemas.py`, dengan bidang yang sama persis. Setiap bidang baru
harus diubah di dua tempat — dan cepat atau lambat salah satunya tertinggal,
sehingga respons HTTP diam-diam kehilangan bidang.

Sekarang definisinya hanya di sini. Lapisan interface mengimpornya dengan nama
`KantorResponse`/`ArahanKantorResponse` supaya nama di kontrak OpenAPI tetap
terbaca sebagai bentuk respons, sementara lapisan application memakai nama
`KantorDto`/`ArahanKantorDto`.

Kenapa Pydantic, bukan dataclass
--------------------------------
Lapisan interface butuh model Pydantic untuk menghasilkan skema OpenAPI. Kalau
di sini dipakai dataclass lalu dikonversi ulang di interface, kita kembali ke
dua definisi — persis yang sedang dihindari. Pydantic juga ringan dipakai di
lapisan application: ia hanya mendeklarasikan bentuk data, tanpa perilaku HTTP.

Kenapa arahnya application ← interface (bukan sebaliknya)
---------------------------------------------------------
Berkas ini tinggal di dalam `application/`, jadi application TIDAK mengimpor
interface. `schemas.py` yang mengimpor ke sini. Arah ketergantungan tetap
searah: interface → application.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class KantorDto(BaseModel):
    """Data kantor untuk kartu arahan datang langsung.

    Tautan peta/rute datang dari domain dalam bentuk jadi, bukan disusun klien.
    Alasannya: klien web, Android, dan bot pesan harus mengarahkan ke gedung yang
    sama; menyusun URL di masing-masing klien menjamin suatu hari ada yang beda.
    """

    # `frozen` karena data ini dibaca berulang oleh banyak permintaan; menjadikan
    # objeknya tak berubah menghapus seluruh kelas bug "satu permintaan mengubah
    # data kantor untuk permintaan lain".
    model_config = ConfigDict(frozen=True)

    id: str
    nama: str
    jenis: str
    alamat: str
    alamat_singkat: str
    kota: str
    provinsi: str
    koordinat: str
    tautan_rute: str
    tautan_peta: str
    foto: str | None = None
    foto_alt: str | None = None
    kode_pos: str | None = None
    jam_layanan: str | None = None
    telepon: str | None = None
    tautan_telepon: str | None = None
    catatan_jam: str | None = None
    catatan_kunjungan: str | None = None


class ArahanKantorDto(BaseModel):
    """Arahan datang ke kantor yang menyertai jawaban atau penolakan."""

    model_config = ConfigDict(frozen=True)

    # "lokasi" | "jam" (warga menanyakan kantor) atau
    # "di luar wilayah" | "topik belum ada" (pertanyaan tidak terpetakan).
    alasan: str
    pesan: str
    kantor: KantorDto


__all__ = ["ArahanKantorDto", "KantorDto"]
