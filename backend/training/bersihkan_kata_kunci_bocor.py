"""Buang kata kunci yang membocorkan penjaga bukti domain pada 19 topik lama.

Kenapa berkas ini ada
---------------------
`training/bandingkan_penjaga.py` melaporkan 5 pertanyaan di luar wilayah layanan
tetap lolos penjaga. Setelah ditelusuri, penyebabnya bukan 67 topik dokumen —
kelimanya berasal dari kata kunci di 19 topik LAMA:

    pertanyaan                          cocok pada        kata kunci
    biaya masuk kolam renang            biaya             'biaya'
    cara arsip dokumen di google drive  dokumen           'dokumen'
    cara melakukan pengaduan ke bank    bank              'bank'
    prosedur ganti nama di rekening bank bank             'bank'
    buat surat keterangan domisili ...  domisili          'domisili'

Dua di antaranya jelas salah tempel: kata "bank" dan "domisili" sama sekali tidak
menunjuk topik biaya perkara maupun kuasa hukum. Keduanya dibuang di sini.

Dua lainnya ("biaya", "dokumen") TIDAK dibuang, karena sah untuk topiknya:
"berapa biaya sidang" memang topik biaya perkara, dan "dokumen apa saja" memang
topik dokumen persyaratan. Membuangnya akan merusak pertanyaan yang benar. Untuk
dua kata itu, penjaganya diperkuat di tempat lain — bukan dengan menghapus kata
kunci yang sah.

Cara pakai (aman diulang):

    cd backend
    ../.venv/bin/python -m training.bersihkan_kata_kunci_bocor
"""

from __future__ import annotations

import json
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
FAQ = BACKEND_ROOT / "data" / "faq_entries.json"

# Kata kunci yang dibuang, beserta alasannya. Kunci = intent, nilai = kata yang
# dibuang. Hanya kata yang TERBUKTI salah, bukan sekadar lemah.
BUANG: dict[str, tuple[str, ...]] = {
    # "bank" masuk ke sini karena mekanisme pembayaran panjar menyebut "bank yang
    # ditunjuk". Itu keterangan pembayaran, bukan topik. Akibatnya "prosedur ganti
    # nama di rekening bank" dijawab sebagai biaya perkara.
    "biaya_perkara": ("bank",),
    # "domisili" muncul dari syarat surat kuasa. Akibatnya "buat surat keterangan
    # domisili di kelurahan" dijawab sebagai topik kuasa hukum.
    "kuasa_hukum": ("domisili",),
}


def main() -> int:
    data = json.loads(FAQ.read_text(encoding="utf-8"))
    berubah: list[str] = []

    for entri in data["entries"]:
        buang = BUANG.get(entri["intent"])
        if not buang:
            continue
        sebelum = list(entri["keywords"])
        entri["keywords"] = [
            k for k in sebelum if k.lower() not in {b.lower() for b in buang}
        ]
        dibuang = [k for k in sebelum if k not in entri["keywords"]]
        if dibuang:
            berubah.append(f"{entri['intent']}: buang {dibuang}")

    if not berubah:
        print("Tidak ada yang perlu diubah — kata kunci sudah bersih.")
        return 0

    FAQ.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    for b in berubah:
        print(f"  {b}")
    print(f"\nditulis ke {FAQ}")
    print("Latih ulang model, lalu jalankan training.bandingkan_penjaga.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
