"""Uji penjaga bukti domain terhadap 67 topik dokumen, sebelum data ditulis.

Kenapa harus diuji lebih dulu
-----------------------------
Penjaga bukti domain memakai gabungan `keywords` seluruh topik. Dengan 19 topik,
daftar itu ~124 kata. Menambah 67 topik membuatnya jauh lebih besar, dan setiap
kata kunci baru adalah satu pintu masuk baru bagi pertanyaan di luar wilayah
layanan.

Risikonya konkret: kalau "surat" atau "laporan" atau "data" menjadi kata kunci,
maka "cara bikin surat lamaran kerja" akan lolos penjaga dan dijawab dengan
Topik layanan pengadilan — persis kegagalan yang pernah terjadi pada proyek ini
dan dikunci oleh `test_pertanyaan_ngawur_tetap_ditolak_dengan_kata_kunci_sungguhan`.

    cd backend
    ../.venv/bin/python -m training.uji_penjaga_topik_baru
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

# Pertanyaan yang TIDAK boleh dijawab. Isinya diambil dari tes yang sudah ada
# ditambah bentuk baru yang berbahaya khusus untuk topik dokumen: kata-kata
# seperti "surat", "laporan", "pengaduan", "arsip", "data", "laporan" muncul di
# judul 67 standar, padahal juga dipakai sehari-hari di luar pengadilan.
NGAWUR = [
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


def main() -> int:
    lama = json.loads((DATA / "faq_entries.json").read_text(encoding="utf-8"))["entries"]
    standar = json.loads((DATA / "standar_pelayanan.json").read_text(encoding="utf-8"))
    baru = bangun_entri_dari_dokumen(standar)

    kunci_lama = {k.lower() for e in lama for k in e["keywords"]}
    kunci_baru = {k.lower() for e in baru for k in e["keywords"]}
    gabungan = frozenset(kunci_lama | kunci_baru)

    print(f"kata kunci 19 topik lama : {len(kunci_lama)}")
    print(f"kata kunci 67 topik baru : {len(kunci_baru)}")
    print(f"gabungan (dipakai penjaga): {len(gabungan)}")
    tambahan = sorted(kunci_baru - kunci_lama)
    print(f"kata kunci yang benar-benar BARU: {len(tambahan)}")
    print(f"  contoh: {tambahan[:14]}")
    print()

    lolos = []
    for teks in NGAWUR:
        bukti = periksa_dengan_koreksi(teks, teks, gabungan)
        if bukti.ada:
            lolos.append((teks, bukti.kata_cocok))
    print(f"pertanyaan ngawur diuji : {len(NGAWUR)}")
    print(f"lolos penjaga (BURUK)   : {len(lolos)}")
    for teks, cocok in lolos:
        print(f"  '{teks}'  -> cocok {cocok}")

    if not lolos:
        print("\nSEMUA pertanyaan di luar wilayah layanan tetap ditolak.")
    return 1 if lolos else 0


if __name__ == "__main__":
    raise SystemExit(main())
