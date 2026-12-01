"""Infrastructure layer — konfigurasi aplikasi dari environment."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Semua angka ajaib & path dikumpulkan di sini."""

    model_config = SettingsConfigDict(
        env_prefix="FAQ_",
        env_file=BACKEND_ROOT / ".env",
        extra="ignore",
    )

    app_name: str = "FAQ Interaktif Peradilan"
    app_version: str = "1.0.0"

    data_path: Path = BACKEND_ROOT / "data" / "faq_entries.json"
    artifact_path: Path = BACKEND_ROOT / "artifacts" / "faq_model.joblib"

    # Data kantor (alamat, koordinat, foto) untuk arahan datang langsung.
    # Berkas ini boleh tidak ada: tanpa berkas, penolakan tetap berjalan, hanya
    # tanpa kartu alamat. Lihat app/infrastructure/persistence/json_office_directory.py.
    office_path: Path = BACKEND_ROOT / "data" / "kantor.json"

    # Antrean tinjauan: pertanyaan yang ditolak atau dijawab dengan ragu.
    # Ditulis sebagai JSONL append-only; lihat app/domain/review.py untuk
    # pertimbangan privasinya.
    review_queue_path: Path = BACKEND_ROOT / "artifacts" / "review_queue.jsonl"

    # Menyimpan teks pertanyaan mentah ke antrean tinjauan berarti menyimpan
    # data pribadi warga ke disk. Default MATI. Nyalakan hanya bila ada dasar
    # pemrosesan yang jelas, akses berkas dibatasi, dan jadwal penghapusan sudah
    # ditetapkan. Saat mati, yang disimpan hanya sidik (hash) pertanyaan —
    # cukup untuk menghitung frekuensi tanpa dapat dibaca kembali.
    simpan_teks_tinjauan: bool = False

    # Endpoint rekap antrean (/api/v1/review/summary) berguna untuk panitia,
    # tetapi membuka informasi tentang pertanyaan warga. Default MATI agar
    # deployment publik tidak tanpa sengaja mempublikasikannya.
    review_endpoint_aktif: bool = False

    confidence_high: float = 0.65
    confidence_medium: float = 0.35

    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )

    # --- Batas laju -------------------------------------------------------
    # Kuota per alamat IP per menit, dipisah karena biayanya jauh berbeda:
    # /ask menjalankan model (mahal), /feedback hanya menulis satu baris.
    # Angka ini dipilih dari perilaku warga sungguhan: orang mengetik pertanyaan
    # satu per satu, jadi 30/menit sudah jauh di atas pemakaian wajar — tetapi
    # tetap memotong skrip yang mengirim ratusan permintaan.
    rate_limit_per_minute: int = 30
    rate_limit_feedback_per_minute: int = 10

    # --- Batas ukuran badan permintaan ------------------------------------
    # Pertanyaan dibatasi 500 karakter di skema. 16 KiB memberi ruang lebih dari
    # cukup untuk JSON yang sah, tetapi menolak kiriman borongan sebelum sempat
    # diurai menjadi objek Python.
    max_request_bytes: int = 16 * 1024

    log_level: str = "INFO"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
