"""Application layer — use case: menyajikan metrik model ke antarmuka.

Kenapa metrik dibaca dari berkas, bukan ditulis di komponen?
    Versi sebelumnya menulis angka akurasi sebagai teks di komponen React:
    "97,2%" untuk model yang, menurut `artifacts/metrics.json`, sebenarnya
    92,1%. Selama angkanya cocok tidak ada yang menyadarinya; begitu model
    dilatih ulang, halaman tetap menampilkan angka lama dan laporan dianggap
    tidak dapat dipercaya.

    Dengan membaca berkas metrik saat diminta, melatih ulang model lalu
    me-restart layanan sudah cukup untuk memperbarui seluruh angka yang tampil.
    Tidak ada satu pun angka yang perlu disunting tangan.
"""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from pathlib import Path

LOGGER = logging.getLogger(__name__)

# Kunci benchmark utama di metrics.json. Model yang dilaporkan adalah model yang
# benar-benar dipakai sistem; pembanding lain tetap tersedia di berkas.
BENCHMARK_UTAMA = "TF-IDF + Random Forest"


@dataclass(frozen=True, slots=True)
class SelangKepercayaan:
    """Selang kepercayaan 95 % untuk akurasi, memakai pendekatan Wilson.

    Kenapa perlu dilaporkan?
        Data uji held-out hanya berisi 38 kalimat. Akurasi 92,1 % atas 38
        kalimat berarti 35 benar dari 38 — satu kalimat saja menggeser angka
        2,6 poin. Melaporkan "92,1 %" tanpa selang membuat pembaca (dan penguji)
        menyimpulkan ketelitian yang tidak dimiliki sampel sekecil itu.

    Pendekatan Wilson dipakai, bukan normal, karena sampelnya kecil dan akurasi
    mendekati 1 — pada kondisi itu pendekatan normal menghasilkan selang yang
    terlalu sempit dan bisa melewati batas 100 %.
    """

    bawah: float
    atas: float


def selang_wilson(akurasi: float, jumlah: int, z: float = 1.96) -> SelangKepercayaan | None:
    """Selang kepercayaan Wilson untuk satu proporsi."""
    if jumlah <= 0:
        return None
    penyebut = 1 + z * z / jumlah
    pusat = (akurasi + z * z / (2 * jumlah)) / penyebut
    lebar = z / penyebut * ((akurasi * (1 - akurasi) / jumlah + z * z / (4 * jumlah * jumlah)) ** 0.5)
    return SelangKepercayaan(bawah=max(0.0, pusat - lebar), atas=min(1.0, pusat + lebar))


@dataclass(frozen=True, slots=True)
class MetrikModelDto:
    """Ringkasan metrik yang siap dikirim ke antarmuka."""

    skenario: str
    akurasi: float
    macro_f1: float
    cv_macro_f1_mean: float
    cv_macro_f1_std: float
    jumlah_uji: int
    selang: SelangKepercayaan | None = None
    pembanding: dict[str, float] = field(default_factory=dict)
    jumlah_topik: int = 0
    jumlah_kalimat_kurasi: int = 0
    jumlah_baris_latih: int = 0
    sumber: str = ""


class BacaMetrikUseCase:
    """Baca `artifacts/metrics.json` dan ringkas angkanya.

    Sengaja tidak menyimpan cache: berkas ini hanya dibaca saat panel Metrik
    dibuka, dan menyimpan cache berarti menampilkan angka lama setelah model
    dilatih ulang — persis masalah yang hendak diperbaiki.
    """

    def __init__(self, metrics_path: Path, data_path: Path) -> None:
        self._metrics_path = Path(metrics_path)
        self._data_path = Path(data_path)

    def execute(self) -> MetrikModelDto | None:
        mentah = self._baca_metrics()
        if mentah is None:
            return None

        skenario = mentah.get("scenario_primary") or {}
        benchmark = skenario.get("benchmark") or {}
        utama = benchmark.get(BENCHMARK_UTAMA)
        if not utama:
            LOGGER.warning("Benchmark %r tidak ada di %s", BENCHMARK_UTAMA, self._metrics_path)
            return None

        jumlah_uji = int(utama.get("test_size", 0))
        akurasi = float(utama.get("accuracy", 0.0))

        return MetrikModelDto(
            skenario=str(skenario.get("name", "")),
            akurasi=akurasi,
            macro_f1=float(utama.get("macro_f1", 0.0)),
            cv_macro_f1_mean=float(utama.get("cv_macro_f1_mean", 0.0)),
            cv_macro_f1_std=float(utama.get("cv_macro_f1_std", 0.0)),
            jumlah_uji=jumlah_uji,
            selang=selang_wilson(akurasi, jumlah_uji),
            # Pembanding dilaporkan apa adanya, termasuk yang mengalahkan model
            # terpilih. Menyembunyikannya akan membuat laporan mudah dipatahkan.
            pembanding={
                nama: float(nilai.get("accuracy", 0.0))
                for nama, nilai in benchmark.items()
                if nama != BENCHMARK_UTAMA
            },
            jumlah_topik=int((mentah.get("dataset") or {}).get("intent_count", 0)),
            jumlah_kalimat_kurasi=int((mentah.get("dataset") or {}).get("total_utterances", 0)),
            jumlah_baris_latih=self._jumlah_baris_latih(),
            sumber=str(self._metrics_path.name),
        )

    def _baca_metrics(self) -> dict | None:
        if not self._metrics_path.exists():
            LOGGER.warning("Berkas metrik tidak ada: %s", self._metrics_path)
            return None
        try:
            return json.loads(self._metrics_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as galat:
            LOGGER.warning("Berkas metrik tidak terbaca (%s): %s", self._metrics_path, galat)
            return None

    def _jumlah_baris_latih(self) -> int:
        """Ambil jumlah baris dataset dari manifest, bukan dari daftar berkas.

        Menghitung 119.985 baris CSV setiap permintaan akan memakan waktu tanpa
        manfaat: manifest sudah mencatatnya, dan manifest dibangkitkan oleh
        skrip yang sama dengan CSV-nya.
        """
        manifest = self._data_path.parent / "faq_synthetic_manifest.json"
        if not manifest.exists():
            return 0
        try:
            isi = json.loads(manifest.read_text(encoding="utf-8"))
            return int(isi.get("rows_actual", 0))
        except (OSError, ValueError):
            return 0
