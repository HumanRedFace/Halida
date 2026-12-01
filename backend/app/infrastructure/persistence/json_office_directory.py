"""Infrastructure layer — direktori kantor dari berkas JSON.

Kenapa berkas JSON, bukan tabel basis data
------------------------------------------
Isinya satu kantor, berubah kira-kira sekali setahun, dan justru perlu dibaca
serta disunting manusia (petugas) tanpa alat khusus. JSON di repositori lebih
jujur daripada migrasi basis data untuk data sekecil ini.

Kenapa galat berkas TIDAK dilempar ke atas
------------------------------------------
Bila `data/kantor.json` rusak atau hilang, aplikasi harus tetap menjawab
pertanyaan hukum. Yang hilang hanyalah arahan datang langsung — sayang, tetapi
bukan alasan menggagalkan seluruh layanan. Karena itu kegagalan dicatat ke log
dan `kantor_utama()` mengembalikan None, bukan melempar pengecualian.

Berkas dibaca sekali saat pertama dibutuhkan, lalu disimpan di memori. Data
kantor tidak berubah selama proses hidup; membacanya pada setiap penolakan
hanya menambah latensi tanpa manfaat.
"""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any

from app.domain.office import Kantor
from app.domain.ports import OfficeDirectoryPort

logger = logging.getLogger(__name__)


class JsonOfficeDirectory(OfficeDirectoryPort):
    """Adapter `OfficeDirectoryPort` yang membaca `kantor.json`."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._kantor: Kantor | None = None
        self._sudah_dibaca = False

    def kantor_utama(self) -> Kantor | None:
        if not self._sudah_dibaca:
            self._kantor = self._baca()
            self._sudah_dibaca = True
        return self._kantor

    def _baca(self) -> Kantor | None:
        if not self._path.exists():
            logger.warning(
                "Data kantor tidak ditemukan di %s — arahan datang langsung dimatikan.",
                self._path,
            )
            return None
        try:
            mentah: Any = json.loads(self._path.read_text(encoding="utf-8"))
            data = mentah["kantor"]
            return Kantor(
                id=data["id"],
                nama=data["nama"],
                jenis=data["jenis"],
                alamat=data["alamat"],
                alamat_singkat=data["alamat_singkat"],
                kota=data["kota"],
                provinsi=data["provinsi"],
                lintang=float(data["lintang"]),
                bujur=float(data["bujur"]),
                foto=data.get("foto"),
                foto_alt=data.get("foto_alt"),
                kode_pos=data.get("kode_pos"),
                jam_layanan=data.get("jam_layanan"),
                telepon=data.get("telepon"),
                catatan_jam=data.get("catatan_jam"),
                catatan_kunjungan=data.get("catatan_kunjungan"),
            )
        except (json.JSONDecodeError, KeyError, TypeError, ValueError) as galat:
            # Sengaja menangkap semua bentuk kerusakan data, bukan hanya
            # FileNotFoundError: JSON yang sah tetapi kehilangan satu kolom
            # wajib juga harus berakhir sebagai "tidak ada arahan", bukan
            # sebagai layanan yang mati total.
            logger.error("Data kantor tidak dapat dibaca (%s): %s", self._path, galat)
            return None
