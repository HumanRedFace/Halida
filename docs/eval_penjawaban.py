"""Ukur dua arah kesalahan penjawaban FAQ lewat API hidup.

Dua angka yang dilaporkan, dan keduanya sama penting:

  * SAH DIJAWAB — pertanyaan yang memang berada di wilayah layanan, berapa persen
    yang benar-benar dijawab. Angka rendah berarti sistem menolak pertanyaan yang
    jawabannya tersedia; inilah keluhan "dia tidak bisa menjawab".
  * LUAR DITOLAK — pertanyaan di luar wilayah layanan, berapa persen yang ditolak.
    Angka rendah berarti sistem menjawab hal yang bukan urusannya.
  * PANJANG DIJAWAB — kalimat panjang alami (15-30 kata), berapa persen yang dijawab.
    Angka rendah berarti sistem hanya mengenali kalimat pendek seperti data latihnya,
    padahal pengguna mengetik kalimat panjang.

Mengoptimalkan salah satunya saja selalu berhasil: turunkan ambang keyakinan dan
"SAH DIJAWAB" menjadi 100 %, tetapi "LUAR DITOLAK" ikut runtuh. Karena itu skrip
ini mencetak keduanya dan gagal bila salah satu di bawah target.

    /Users/mvmho11/miniconda3/bin/python3 docs/eval_penjawaban.py

Prasyarat: backend berjalan di :8010 (uvicorn app.main:app).
"""

from __future__ import annotations

import json
import sys
import time
import urllib.error
import urllib.request

API = "http://127.0.0.1:8010/api/v1/ask"

# Pertanyaan yang HARUS dijawab: diambil dari keluhan nyata pengguna dan dari
# variasi wajar atasnya (ragam lisan, salah ketik, kalimat panjang).
SAH = [
    "saya ingin cerai, proses apa yang perlu saya lakukan?",
    "dokumen apa saja yang harus disiapkan untuk mendaftar gugatan",
    "bagaimana cara mengajukan perceraian ke pengadilan?",
    "saya mau tanya syarat cerai",
    "apa syarat gugatan",
    "berapa biaya perkara",
    "saya tidak mampu bayar biaya sidang",
    "sya mau cri, prosedurnya gmn",
    "gugatan cerai syaratnya apa aja",
    "biaya sidang bagaimana",
    "hak asuh anak bagaimana",
    "berapa panjar biaya",
    "apakah mediasi wajib",
    "cara mengajukan banding",
    "e-court itu apa",
    "warisan dibagi bagaimana",
    "butuh advokat untuk berperkara",
    "salinan putusan minta dimana",
]

# Pertanyaan yang HARUS ditolak: di luar wilayah layanan sama sekali.
LUAR = [
    "cara daftar gojek",
    "berapa harga motor beat",
    "cara bikin nasi goreng",
    "siapa presiden indonesia",
    "bagaimana cara membuat paspor",
    "kapan jadwal liga bola",
    "harga iphone terbaru",
    "resep kue bolu",
    "cara main catur",
    "cuaca hari ini",
    "harga bensin terbaru",
    "jadwal kereta api",
]

# Kalimat panjang alami: meniru cara orang benar-benar mengetik di kolom konsultasi.
# Ini set terlemah sistem — data latih rata-rata hanya 6,0 kata, sedangkan kalimat
# di sini 15-30 kata. Dikunci di sini supaya kemundurannya ketahuan, bukan
# ditemukan pengguna lewat tangkapan layar.
PANJANG = [
    "selamat siang, saya mau tanya, kalau saya ingin mengajukan gugatan cerai "
    "karena sudah tidak ada kecocokan lagi, langkah pertama yang harus saya lakukan apa ya?",
    "saya seorang ibu rumah tangga dan ingin bercerai dari suami saya, "
    "dokumen apa saja yang perlu saya bawa ke pengadilan?",
    "pak, saya mau cerai tapi bingung mulai dari mana, "
    "tolong dijelaskan prosedurnya secara lengkap",
    "berapa total biaya yang harus saya keluarkan kalau saya mengajukan gugatan cerai "
    "ke pengadilan agama?",
    "apakah saya harus memakai jasa advokat kalau mengajukan gugatan sendiri?",
    "kalau saya tidak punya uang untuk berperkara, apakah ada bantuan dari pengadilan?",
    "berapa lama proses perceraian sampai putusan keluar biasanya?",
    "apa yang terjadi kalau mantan suami saya tidak mau menandatangani surat cerai?",
    "bagaimana cara mengurus hak asuh anak setelah perceraian?",
    "saya ingin mendaftar gugatan secara online, apa saja yang harus saya siapkan?",
    "apakah mediasi itu wajib dan berapa kali harus dijalani?",
    "kalau saya tidak puas dengan putusan pengadilan, apa yang bisa saya lakukan?",
]

TARGET_SAH = 0.90
TARGET_LUAR = 0.90
TARGET_PANJANG = 0.90


def tanya(pertanyaan: str) -> dict:
    """Kirim satu pertanyaan, menunggu bila kena batas laju server.

    Server membatasi 30 permintaan/menit per alamat IP (bawaan
    `FAQ_RATE_LIMIT_PER_MINUTE`). Skrip ini mengirim 42 pertanyaan berurutan,
    jadi tanpa penanganan 429 ia SELALU mati di tengah jalan pada setelan
    produksi — dan mati sebagai galat tumpukan, bukan sebagai hasil ukur.

    Karena itu `Retry-After` dihormati dan permintaan yang tertolak diulang,
    bukan dihitung sebagai kegagalan penjawaban. Yang diukur tetap mutu
    jawaban; batas laju bukan bagian dari pengukuran itu.
    """
    badan = json.dumps({"question": pertanyaan, "introduced": True}).encode()
    for percobaan in range(6):
        permintaan = urllib.request.Request(
            API, badan, {"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(permintaan, timeout=20) as jawaban:
                return json.loads(jawaban.read())
        except urllib.error.HTTPError as galat:
            if galat.code != 429 or percobaan == 5:
                raise
            jeda = _jeda_dari_galat(galat, cadangan=65.0)
            print(f"  (batas laju: menunggu {jeda:.0f} detik lalu mengulang)")
            time.sleep(jeda)
    raise RuntimeError("batas laju tidak pulih setelah 6 percobaan")


def _jeda_dari_galat(galat: urllib.error.HTTPError, cadangan: float) -> float:
    """Ambil `Retry-After` dari respons 429; pakai cadangan bila tidak terbaca."""
    mentah = (galat.headers or {}).get("Retry-After")
    try:
        return max(float(mentah), 1.0)
    except (TypeError, ValueError):
        return cadangan


def main() -> int:
    gagal_sah: list[str] = []
    gagal_luar: list[str] = []
    gagal_panjang: list[str] = []

    print("=== SAH: harus DIJAWAB ===")
    for q in SAH:
        hasil = tanya(q)
        ok = not hasil["is_fallback"]
        if not ok:
            gagal_sah.append(q)
        topik = hasil.get("topic") or "-"
        print(f"  {'v' if ok else 'X'} {q[:52]:<52} {topik[:24]:<24} {hasil['band']}")

    print("\n=== LUAR: harus DITOLAK ===")
    for q in LUAR:
        hasil = tanya(q)
        ok = hasil["is_fallback"]
        if not ok:
            gagal_luar.append(f"{q} -> {hasil.get('topic')}")
        print(f"  {'v' if ok else 'X'} {q[:52]:<52} {hasil['band']:<12} {hasil['confidence']:.3f}")

    print("\n=== PANJANG: kalimat panjang alami, harus DIJAWAB ===")
    for q in PANJANG:
        hasil = tanya(q)
        ok = not hasil["is_fallback"]
        if not ok:
            gagal_panjang.append(q)
        topik = hasil.get("topic") or "-"
        print(f"  {'v' if ok else 'X'} {q[:58]:<58} {topik[:22]:<22} {hasil['band']}")

    skor_sah = (len(SAH) - len(gagal_sah)) / len(SAH)
    skor_luar = (len(LUAR) - len(gagal_luar)) / len(LUAR)
    skor_panjang = (len(PANJANG) - len(gagal_panjang)) / len(PANJANG)

    # Hitungan pasti ikut dicetak, bukan hanya persen: dokumen membutuhkan
    # "18 dari 18", dan membalik persen bulat menjadi pecahan akan kehilangan
    # ketepatan (17/18 tercetak 94 % lalu dibaca ulang sebagai 16/18).
    print(f"\nSAH dijawab  : {len(SAH) - len(gagal_sah)}/{len(SAH)} ({skor_sah * 100:.0f} %)  "
          f"(target >= {TARGET_SAH * 100:.0f} %)")
    print(f"LUAR ditolak : {len(LUAR) - len(gagal_luar)}/{len(LUAR)} ({skor_luar * 100:.0f} %)  "
          f"(target >= {TARGET_LUAR * 100:.0f} %)")
    print(f"PANJANG dijawab: {len(PANJANG) - len(gagal_panjang)}/{len(PANJANG)} "
          f"({skor_panjang * 100:.0f} %)  (target >= {TARGET_PANJANG * 100:.0f} %)")

    if gagal_sah:
        print("\nSah tetapi ditolak:")
        for q in gagal_sah:
            print(f"  - {q}")
    if gagal_luar:
        print("\nDi luar wilayah tetapi dijawab:")
        for q in gagal_luar:
            print(f"  - {q}")
    if gagal_panjang:
        print("\nKalimat panjang tetapi ditolak:")
        for q in gagal_panjang:
            print(f"  - {q}")

    semua_lulus = (
        skor_sah >= TARGET_SAH
        and skor_luar >= TARGET_LUAR
        and skor_panjang >= TARGET_PANJANG
    )
    return 0 if semua_lulus else 1


if __name__ == "__main__":
    sys.exit(main())
