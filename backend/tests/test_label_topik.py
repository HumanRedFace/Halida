"""Kunci bentuk label topik dan butir jawaban.

Ketiga hal di bawah pernah rusak NYATA di antarmuka, dan masing-masing hanya
ketahuan karena dibaca mata — bukan oleh tes yang ada saat itu. Karena itu
sekarang dikunci di sini:

1. Dua layanan berbeda tidak boleh tampil dengan label tombol yang sama.
   Pernah terjadi: "Mediasi Berhasil" dan "Mediasi Gagal" sama-sama tampil
   sebagai "Perkara Perdata Gugatan/ Bantahan/ Perlawanan Mediasi…" karena
   pemendekan hanya menyisakan kepala judul.

2. Elipsis "…" tidak boleh bocor ke kalimat latih. Kalau bocor, model belajar
   menulis "…" sebagai bagian nama layanan.

3. Butir jawaban tidak boleh membawa nomor sendiri ("1. KTP"). Antarmuka sudah
   memberi nomor; akibatnya pengguna melihat nomor ganda "1" lalu "1. KTP".
   Butir juga tidak boleh terpecah karena baris terlipat di sel tabel dokumen.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
ENTRI = json.loads(
    (BACKEND_ROOT / "data" / "faq_entries.json").read_text(encoding="utf-8")
)["entries"]

# Label tombol harus muat di rail 304 px dalam dua baris (~88 karakter).
BATAS_LABEL = 88


def _dari_dokumen() -> list[dict]:
    """Entri yang berasal dari Standar Pelayanan (id >= 20)."""
    return [e for e in ENTRI if int(str(e["id"]).split("-")[-1]) >= 20]


def test_label_topik_unik() -> None:
    """Tidak ada dua topik dengan label sama.

    Label kembar bukan cacat kosmetik: pengguna yang ingin bertanya soal
    "Mediasi Gagal" bisa menekan tombol "Mediasi Berhasil" karena keduanya
    terbaca identik, lalu menerima jawaban yang salah tanpa menyadarinya.
    """
    nama = [e["topic"] for e in ENTRI]
    kembar = {n: c for n, c in Counter(nama).items() if c > 1}
    assert not kembar, f"label topik kembar: {kembar}"


def test_label_topik_muat_di_rail() -> None:
    """Label tidak lebih panjang dari yang muat di rail dua baris."""
    panjang = [(len(e["topic"]), e["topic"]) for e in ENTRI]
    lebih = [p for p in panjang if p[0] > BATAS_LABEL]
    assert not lebih, f"label melebihi {BATAS_LABEL} karakter: {lebih}"


def test_elipsis_tidak_bocor_ke_kalimat_latih() -> None:
    """Elipsis hanya boleh ada di label tombol, tidak di kalimat latih."""
    bocor = []
    for e in ENTRI:
        kalimat = [e["question"], *e.get("variants", []), *e.get("slang_variants", [])]
        if any("…" in k for k in kalimat):
            bocor.append(e["intent"])
    assert not bocor, f"elipsis bocor ke kalimat latih: {bocor}"


def test_tidak_ada_butir_terpecah() -> None:
    """Butir tidak terpecah karena baris terlipat di sel tabel dokumen.

    Diuji langsung pada parser-nya, memakai teks mentah SEBENARNYA dari
    `DATA.docx` (standar Pengembalian Sisa Panjar), bukan contoh karangan.

    Upaya pertama memakai heuristik "butir <= 3 kata" pada data hasil sync.
    Itu gagal total: 216 butir sah seperti "Berkas permohonan" dan "Produk
    layanan: SKUM" ikut dituduh terpecah. Heuristik pada KELUARAN tidak bisa
    memisahkan lanjutan baris dari butir pendek yang memang sah — jadi tes
    dipindah ke MASUKAN, tempat jawabannya pasti.
    """
    from training.sync_standar_ke_faq import _pisah_butir

    mentah = (
        "1. KTP Pihak/Prinsipal\n"
        "2. Surat Kuasa (PDF), apabila memberikan kuasa kepada\n"
        "Penasihat Hukum\n"
        "3. Kartu Tanda Anggota Advokat dan Berita Acara Sumpah (PDF),\n"
        "apabila memberikan kuasa kepada Penasihat Hukum"
    )
    butir = _pisah_butir(mentah)

    assert len(butir) == 3, f"baris terlipat jadi butir palsu: {butir}"
    assert butir[0] == "KTP Pihak/Prinsipal", butir[0]
    # Baris lanjutan harus tersambung kembali, bukan berdiri sendiri.
    assert butir[1].endswith("kepada Penasihat Hukum"), butir[1]
    assert butir[2].endswith("kepada Penasihat Hukum"), butir[2]
    # Nomor dokumen dibuang supaya antarmuka tidak menomori dua kali.
    assert not any(re.match(r"^\d+[.)]", b) for b in butir), butir
    # Tidak ada teks dokumen yang hilang.
    for kata in ("KTP", "Surat Kuasa", "Kartu Tanda Anggota", "Berita Acara Sumpah"):
        assert any(kata in b for b in butir), f"teks hilang: {kata}"


def test_isi_data_sudah_bersih_dari_nomor_ganda() -> None:
    """Data hasil sync tidak memuat butir bernomor (penomoran urusan UI)."""
    bernomor = []
    for e in ENTRI:
        for bagian in e.get("sections", []):
            for butir in bagian["points"]:
                if re.match(r"^\(?\d{1,2}[.)]\s", butir):
                    bernomor.append((e["intent"], butir[:50]))
    assert not bernomor, f"butir masih bernomor sendiri: {bernomor[:3]}"


@pytest.mark.parametrize("entri", _dari_dokumen(), ids=lambda e: e["intent"])
def test_setiap_entri_dokumen_punya_lima_jenis_bagian(entri: dict) -> None:
    """Isi dokumen tetap utuh: persyaratan, mekanisme, dan ringkasan layanan.

    Bukan berarti setiap standar WAJIB punya kelimanya — dokumen memang ada yang
    tidak memuat jangka waktu. Yang dijaga: setidaknya ada dua bagian, dan
    Ringkasan Layanan ada (isinya jangka waktu/biaya/produk apa adanya).
    """
    judul = [b["title"] for b in entri.get("sections", [])]
    assert len(judul) >= 2, f"bagian terlalu sedikit: {judul}"
    assert "Ringkasan Layanan" in judul, f"Ringkasan Layanan tidak ada: {judul}"
