"""Audit tata letak PDF hasil build_docx.py + LibreOffice.

Dijalankan SETELAH PDF dibuat. Memeriksa hal-hal yang tidak terlihat dari .docx
tetapi merusak cetak: halaman kosong, teks melimpah ke margin, teks bertumpuk,
judul yang tertinggal sendiri di dasar halaman, dan kesinambungan nomor
gambar/tabel. Angka pada laporan diambil dari PDF yang benar-benar dirender,
bukan dari naskah sumber.

    /Users/mvmho11/miniconda3/bin/python3 docs/audit_pdf_layout.py
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path

import fitz

PDF = Path(__file__).resolve().parent / "Rekomendasi-Arsitektur-SIPERDATA.pdf"

# Margin halaman (cm) dari build_docx.py: kiri 3,0 kanan 2,5 atas 2,5 bawah 2,5.
MARGIN_KIRI = 3.0 / 2.54 * 72
MARGIN_KANAN = 2.5 / 2.54 * 72
TOLERANSI = 2.0  # poin

gagal: list[str] = []
lulus: list[str] = []


def cek(nama: str, benar: bool, detail: str = "") -> None:
    (lulus if benar else gagal).append(nama)
    print(f"{'OK   ' if benar else 'GAGAL'} {nama}" + (f" | {detail}" if detail else ""))


def main() -> int:
    if not PDF.exists():
        print(f"PDF tidak ada: {PDF}")
        return 2

    dok = fitz.open(PDF)
    jumlah = dok.page_count
    print(f"PDF {jumlah} halaman, {PDF.stat().st_size / 1048576:.1f} MB\n")

    # ---- 1. halaman kosong -------------------------------------------------
    kosong = []
    for i, halaman in enumerate(dok, start=1):
        teks = halaman.get_text().strip()
        gambar = halaman.get_images()
        if len(teks) < 40 and not gambar:
            kosong.append(i)
    cek("Tidak ada halaman kosong", not kosong, f"halaman {kosong}" if kosong else "")

    # ---- 2. limpahan ke margin (uji piksel) --------------------------------
    # Uji bbox teks memberi positif palsu pada teks rata kanan-kiri: spasi yang
    # diratakan mendorong huruf terakhir beberapa poin melewati kotak isi,
    # padahal tidak ada tinta yang keluar kertas. Yang menentukan adalah piksel.
    # Rasterisasi 150 dpi, lalu cari tinta gelap di luar batas margin.
    import numpy as np

    SKALA = 150 / 72.0
    melimpah = []
    for i, halaman in enumerate(dok, start=1):
        piksel = halaman.get_pixmap(dpi=150)
        larik = np.frombuffer(piksel.samples, np.uint8)
        larik = larik.reshape(piksel.height, piksel.width, piksel.n)
        tinta = larik[:, :, :3].mean(axis=2) < 200
        baris, kolom = np.nonzero(tinta)
        if len(kolom) == 0:
            continue
        # Pita kepala (nomor halaman) dan kaki halaman sengaja berada di luar
        # kotak isi, jadi dikeluarkan dari pemeriksaan.
        isi = (baris > 60 * SKALA / 2) & (baris < (halaman.rect.height - 45) * SKALA)
        kolom_isi = kolom[isi]
        if len(kolom_isi) == 0:
            continue
        kiri = kolom_isi.min() / SKALA
        kanan = kolom_isi.max() / SKALA
        if kiri < MARGIN_KIRI - TOLERANSI or kanan > halaman.rect.width - MARGIN_KANAN + TOLERANSI:
            melimpah.append(f"h{i} kiri={kiri:.1f} kanan={kanan:.1f}")
    cek("Tidak ada tinta melewati margin", not melimpah,
        "; ".join(melimpah[:3]) if melimpah else "")

    # ---- 3. teks bertumpuk ------------------------------------------------
    tumpuk = []
    for i, halaman in enumerate(dok, start=1):
        kotak = []
        for blok in halaman.get_text("dict")["blocks"]:
            for baris in blok.get("lines", []):
                teks = "".join(r["text"] for r in baris["spans"]).strip()
                if teks:
                    kotak.append((fitz.Rect(baris["bbox"]), teks))
        for a in range(len(kotak)):
            for b in range(a + 1, len(kotak)):
                ra, ta = kotak[a]
                rb, tb = kotak[b]
                iris = ra & rb
                if iris.is_empty:
                    continue
                luas = max(0, iris.width - 1.2) * max(0, iris.height - 1.2)
                kecil = min(ra.width * ra.height, rb.width * rb.height)
                if luas > 12 and luas > 0.30 * kecil:
                    tumpuk.append(f"h{i} {ta[:18]!r} x {tb[:18]!r}")
    cek("Tidak ada teks bertumpuk", not tumpuk, "; ".join(tumpuk[:3]) if tumpuk else "")

    # ---- 4. judul menggantung di dasar halaman ----------------------------
    menggantung = []
    for i, halaman in enumerate(dok, start=1):
        tinggi = halaman.rect.height
        for blok in halaman.get_text("dict")["blocks"]:
            for baris in blok.get("lines", []):
                for rentang in baris["spans"]:
                    teks = rentang["text"].strip()
                    if not teks or rentang["size"] < 13:
                        continue
                    if not re.match(r"^(\d+(\.\d+)*\.?\s|Lampiran\s|Daftar Isi)", teks):
                        continue
                    if rentang["bbox"][3] > tinggi - 90:
                        menggantung.append(f"h{i} {teks[:40]!r}")
    cek("Tidak ada judul menggantung di dasar halaman", not menggantung,
        "; ".join(menggantung[:3]) if menggantung else "")

    # ---- 5. kesinambungan nomor ------------------------------------------
    teks_semua = "\n".join(h.get_text() for h in dok)
    tabel = [int(n) for n in re.findall(r"Tabel\s+(\d+)\.", teks_semua)]
    angka = sorted(set(tabel))
    cek("Nomor tabel berurutan tanpa lompatan", angka == list(range(1, len(angka) + 1)),
        f"ditemukan {angka}")

    gambar = sorted({n for n in re.findall(r"Gambar\s+([A-Z]?\d+)\.", teks_semua)})
    print(f"     gambar bernomor: {len(gambar)} ({gambar[0]}..{gambar[-1]})")

    # ---- 6. konsistensi tanda desimal ------------------------------------
    # Skor dan persentase memakai koma; tahun dan nomor peraturan memakai titik.
    persen_titik = re.findall(r"\b\d+\.\d+\s*%", teks_semua)
    cek("Persentase memakai koma desimal", not persen_titik,
        f"contoh {persen_titik[:3]}")

    # ---- 7. angka basi yang sudah diperbaiki -----------------------------
    # KENAPA MEMAKAI BATAS KATA, BUKAN `in`
    #   Pemeriksaan lama memakai pencocokan substring biasa. Pola "13 lulus"
    #   ikut cocok di dalam "213 lulus", sehingga audit melaporkan angka basi
    #   padahal dokumen sudah benar. Positif palsu seperti ini berbahaya: ia
    #   melatih orang mengabaikan hasil audit. Pola di bawah dicocokkan dengan
    #   batas kata (tidak didahului/diikuti angka), jadi "13" tidak lagi cocok
    #   di "213" tetapi "13 tes lulus" yang benar-benar basi tetap tertangkap.
    basi = {
        "13 tes lulus": ("13 tes", "13 lulus"),
        "keyakinan 61,5": ("61,5 %",),
        "akurasi 72,2": ("72,2",),
        "159 kalimat": ("159 kalimat",),
        "Linear SVM unggul": ("Linear SVM unggul",),
    }
    ditemukan = [
        nama
        for nama, pola_list in basi.items()
        if any(re.search(rf"(?<![\d.,]){re.escape(pola)}(?![\d])", teks_semua) for pola in pola_list)
    ]
    cek("Tidak ada angka/klaim basi", not ditemukan, f"masih ada: {ditemukan}")

    # ---- 8. gambar benar-benar tertanam ---------------------------------
    # get_images() mengembalikan SELURUH sumber daya gambar halaman, bukan yang
    # tampil; pada dokumen ini ia melaporkan 924 untuk 21 gambar sungguhan.
    # Yang benar adalah jumlah xref unik (satu berkas = satu xref) ditambah
    # penghitungan gambar yang memang ditempatkan di halaman.
    unik = {im[0] for halaman in dok for im in halaman.get_images()}
    ditempatkan = sum(len(halaman.get_image_info()) for halaman in dok)
    cek("Gambar tertanam lengkap dan ditempatkan", len(unik) == 21 and ditempatkan == 21,
        f"{len(unik)} gambar unik, {ditempatkan} penempatan")

    # ---- 9. daftar isi memuat bagian baru -------------------------------
    cek("Bagian 11.2 (pesan sosial) ada di dokumen", "11.2 Pesan Sosial" in teks_semua)
    cek("Persona Sofie tercantum", "Sofie" in teks_semua)

    print(f"\n{len(lulus)} lulus, {len(gagal)} gagal")
    if gagal:
        print("GAGAL:", gagal)
    dok.close()
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
