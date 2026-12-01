"""Infrastructure layer — antrean tinjauan berbasis berkas JSONL.

Kenapa JSONL, bukan SQLite/Postgres?
    Volume tulisnya kecil (hanya pertanyaan yang gagal dijawab), isinya dibaca
    manusia saat meninjau, dan berkasnya bisa disalin ke mana saja tanpa alat
    khusus. Satu baris = satu kejadian, sehingga penulisan cukup append dan
    berkas tidak pernah perlu ditulis ulang dari awal. Bila kelak butuh kueri
    kompleks, port `ReviewQueuePort` sudah memisahkan bentuk penyimpanan.

Kenapa penulisan tidak boleh melempar galat?
    Mencatat antrean adalah efek samping, bukan tujuan permintaan. Pengguna
    bertanya dan berhak mendapat jawaban, termasuk ketika disk penuh. Kegagalan
    menulis dicatat ke log dan dihitung, lalu permintaan tetap selesai.
"""

from __future__ import annotations

import json
import logging
import threading
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from app.domain.ports import ReviewQueuePort
from app.domain.review import AlasanTinjauan, CatatanTinjauan, RingkasanTinjauan

LOGGER = logging.getLogger(__name__)


class JsonlReviewQueue(ReviewQueuePort):
    """Antrean tinjauan append-only dengan rekap dibaca ulang dari berkas.

    `ringkas()` membaca berkas setiap kali dipanggil, sengaja tanpa cache:
    rekap dipakai pada halaman diagnostik yang jarang dibuka, dan berkas hasil
    tinjauan bisa saja disunting atau diarsipkan manusia di luar aplikasi.
    Menyimpan cache berarti menampilkan angka yang tidak lagi sesuai kenyataan.
    """

    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        # Satu kunci untuk seluruh proses: uvicorn dapat melayani beberapa
        # permintaan sekaligus, dan penulisan baris JSON harus utuh.
        self._kunci = threading.Lock()
        self._gagal_tulis = 0

    # ------------------------------------------------------------------ tulis
    def catat(self, catatan: CatatanTinjauan) -> None:
        baris = json.dumps(self._ke_kamus(catatan), ensure_ascii=False)
        try:
            with self._kunci:
                self._path.parent.mkdir(parents=True, exist_ok=True)
                with self._path.open("a", encoding="utf-8") as berkas:
                    berkas.write(baris + "\n")
        except OSError as galat:
            self._gagal_tulis += 1
            LOGGER.warning(
                "Gagal menulis antrean tinjauan ke %s: %s (kejadian gagal: %d)",
                self._path,
                galat,
                self._gagal_tulis,
            )

    # ------------------------------------------------------------------ baca
    def ringkas(self, batas_berulang: int = 10) -> RingkasanTinjauan:
        if not self._path.exists():
            return RingkasanTinjauan(total=0)

        per_alasan: Counter[str] = Counter()
        per_sidik: Counter[str] = Counter()
        total = 0

        for catatan in self._iter():
            total += 1
            per_alasan[catatan.alasan.value] += 1
            per_sidik[catatan.sidik] += 1

        return RingkasanTinjauan(
            total=total,
            per_alasan=dict(per_alasan),
            pertanyaan_berulang=per_sidik.most_common(max(1, batas_berulang)),
        )

    def _iter(self):
        """Baca berkas baris demi baris, melewati baris rusak tanpa berhenti.

        Berkas ini dapat disunting manusia; satu baris terpotong (mis. karena
        proses dimatikan saat menulis) tidak boleh membuat seluruh rekap gagal.
        """
        try:
            with self._path.open(encoding="utf-8") as berkas:
                for nomor, baris in enumerate(berkas, start=1):
                    baris = baris.strip()
                    if not baris:
                        continue
                    catatan = self._dari_baris(baris, nomor)
                    if catatan is not None:
                        yield catatan
        except OSError as galat:
            LOGGER.warning("Gagal membaca antrean tinjauan %s: %s", self._path, galat)

    def _dari_baris(self, baris: str, nomor: int) -> CatatanTinjauan | None:
        try:
            data = json.loads(baris)
            return CatatanTinjauan(
                waktu=_waktu(data.get("waktu")),
                alasan=AlasanTinjauan(data["alasan"]),
                sidik=str(data["sidik"]),
                intent=data.get("intent"),
                topik=data.get("topik"),
                keyakinan=float(data.get("keyakinan", 0.0)),
                pita=str(data.get("pita", "")),
                teks=data.get("teks"),
            )
        except (ValueError, KeyError, TypeError) as galat:
            LOGGER.warning("Baris %d antrean tinjauan dilewati: %s", nomor, galat)
            return None

    # ------------------------------------------------------------------ util
    @staticmethod
    def _ke_kamus(catatan: CatatanTinjauan) -> dict:
        return {
            "waktu": catatan.waktu.isoformat(),
            "alasan": catatan.alasan.value,
            "sidik": catatan.sidik,
            "intent": catatan.intent,
            "topik": catatan.topik,
            "keyakinan": round(catatan.keyakinan, 4),
            "pita": catatan.pita,
            # Hanya terisi bila FAQ_SIMPAN_TEKS_TINJAUAN diaktifkan. Lihat
            # catatan privasi di app/domain/review.py.
            "teks": catatan.teks,
        }


def _waktu(nilai) -> datetime:
    """Kembalikan waktu dari ISO-8601; jatuh ke waktu sekarang bila tidak terbaca."""
    if isinstance(nilai, str):
        try:
            return datetime.fromisoformat(nilai)
        except ValueError:
            pass
    return datetime.now(timezone.utc)
