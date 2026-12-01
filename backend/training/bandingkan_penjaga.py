"""Bandingkan kebocoran penjaga bukti domain: 19 topik lama vs 86 topik usulan.

Kenapa pembanding ini penting
-----------------------------
Menambah topik bisa membocorkan penjaga bukti domain, tetapi tidak semua
kebocoran itu kesalahan penambahan. Sebagian sudah ada sebelumnya pada 19 topik
lama. Tanpa memisahkan keduanya, laporan bisa menyalahkan topik baru atas cacat
yang sudah lama ada — atau sebaliknya, mengklaim aman padahal ada kebocoran baru.

Skrip ini mencetak tiga angka:
  * bocor pada 19 topik lama   (keadaan sebelum perubahan)
  * bocor pada 86 topik usulan (keadaan sesudah)
  * kebocoran BARU             (selisihnya)

Yang harus nol adalah kebocoran baru.

    cd backend
    ../.venv/bin/python -m training.bandingkan_penjaga
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

from app.domain.services.domain_evidence import periksa_dengan_koreksi  # noqa: E402
from training.sync_standar_ke_faq import bangun_entri_dari_dokumen  # noqa: E402

DATA = BACKEND_ROOT / "data"

NGAWUR = [
    # diambil dari tes yang sudah ada
    "berapa harga motor beat",
    "cara bikin nasi goreng",
    "siapa presiden indonesia",
    "bagaimana cara membuat paspor",
    "kapan jadwal liga bola",
    "harga iphone terbaru",
    "resep kue bolu",
    "cara main catur",
    "cara daftar gojek",
    "jadwal kereta api",
    # bentuk baru yang menyentuh kata dari judul 67 standar
    "cara bikin surat lamaran kerja",
    "buat laporan keuangan bulanan excel",
    "cara arsip dokumen di google drive",
    "kirim surat delegasi ke kantor pajak",
    "cara isi survei kepuasan pelanggan online",
    "cara mencabut izin usaha di oss",
    "buat surat keterangan domisili di kelurahan",
    "cara melakukan pengaduan ke bank",
    "berapa lama pengiriman paket lewat jne",
    "cara mengurus izin keluar negeri",
    "cara pinjam pakai mobil kantor",
    "data survei harga beras terbaru",
    "prosedur ganti nama di rekening bank",
    "biaya masuk kolam renang",
    "cara daftar kartu prakerja",
    "surat izin tidak masuk sekolah",
]


def _bocor(kunci: frozenset[str]) -> set[str]:
    return {
        teks
        for teks in NGAWUR
        if periksa_dengan_koreksi(teks, teks, kunci).dari_kata_kunci
    }


def main() -> int:
    lama = json.loads((DATA / "faq_entries.json").read_text(encoding="utf-8"))["entries"]
    standar = json.loads((DATA / "standar_pelayanan.json").read_text(encoding="utf-8"))
    baru = bangun_entri_dari_dokumen(standar)

    kunci_lama = frozenset({k.lower() for e in lama for k in e["keywords"]})
    kunci_baru = frozenset({k.lower() for e in lama + baru for k in e["keywords"]})

    print(f"kata kunci 19 topik lama   : {len(kunci_lama)}")
    print(f"kata kunci 86 topik usulan : {len(kunci_baru)}")
    print(f"pertanyaan ngawur diuji    : {len(NGAWUR)}")
    print()

    bocor_lama = _bocor(kunci_lama)
    bocor_baru = _bocor(kunci_baru)
    tambahan = bocor_baru - bocor_lama

    print(f"bocor SEBELUM (19 topik)   : {len(bocor_lama)}")
    for t in sorted(bocor_lama):
        print(f"    (sudah ada) {t}")
    print(f"bocor SESUDAH (86 topik)   : {len(bocor_baru)}")
    for t in sorted(bocor_baru):
        tanda = "  <== BARU" if t in tambahan else ""
        print(f"    {t}{tanda}")
    print()
    print(f"kebocoran BARU             : {len(tambahan)}")
    if not tambahan:
        print("Tidak ada pertanyaan ngawur yang baru ikut lolos karena topik dokumen.")
    return 1 if tambahan else 0


if __name__ == "__main__":
    raise SystemExit(main())
