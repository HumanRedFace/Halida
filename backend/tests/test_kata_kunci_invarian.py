"""Uji invarian kata kunci terhadap basis pengetahuan SUNGGUHAN.

Kenapa berkas ini ada
---------------------
Bug yang ditemukan pada pengujian manual:

    "e court itu apa dan bagaimana daftarnya"  -> ditolak (fallback)
    "e-court"                                   -> dijawab, keyakinan 0,736

Dua perilaku bertentangan untuk maksud yang sama. Penyebabnya bukan model,
melainkan penjaga bukti domain: teks dipecah menjadi himpunan kata sehingga
kata kunci bertanda hubung ("e-court") menjadi {"e", "court"} dan tidak pernah
dapat dicocokkan (`"e-court" in token` selalu salah). Dari 124 kata kunci,
tepat satu — satu-satunya yang memuat tanda hubung — tidak pernah bisa cocok.

Tes sebelumnya tidak menangkapnya karena memakai daftar kata kunci kecil yang
ditulis tangan, tanpa satu pun bentuk berstrip. Tes di sini membaca
`data/faq_entries.json` yang sesungguhnya, jadi setiap kata kunci baru otomatis
ikut diperiksa. Inilah tes termurah dengan hasil tertinggi di repositori ini:
menambah kata kunci bertanda hubung atau berspasi baru langsung ketahuan bila
pencocokannya rusak.

Aturan yang ditegakkan
    Setiap kata kunci yang terkurasi HARUS dikenali sebagai bukti domain bila
    pengguna mengetiknya apa adanya. Bila gagal, kata kunci itu hanya dekorasi —
    ia tidak pernah menyelamatkan satu pun pertanyaan dari penolakan.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.domain.services.domain_evidence import periksa, periksa_dengan_koreksi

BACKEND = Path(__file__).resolve().parents[1]
FAQ_PATH = BACKEND / "data" / "faq_entries.json"


def _semua_kata_kunci() -> list[str]:
    """Gabungan kata kunci seluruh entri, huruf kecil, tanpa duplikat."""
    data = json.loads(FAQ_PATH.read_text(encoding="utf-8"))
    return sorted({kata.lower() for entri in data["entries"] for kata in entri["keywords"]})


KATA_KUNCI_TERKURASI = _semua_kata_kunci()


def test_basis_pengetahuan_punya_kata_kunci() -> None:
    assert KATA_KUNCI_TERKURASI, "Tidak ada kata kunci terbaca dari faq_entries.json."


@pytest.mark.parametrize("kata_kunci", KATA_KUNCI_TERKURASI)
def test_kata_kunci_mengenali_dirinya_sendiri(kata_kunci: str) -> None:
    """Invarian utama: kata kunci yang diketik apa adanya harus lolos.

    Kegagalan di sini berarti kata kunci itu mustahil cocok dengan pertanyaan
    mana pun. Bug "e-court" adalah contohnya, dan ia lolos berbulan-bulan
    karena tidak ada tes yang membandingkan daftar kata kunci dengan mesin
    pencocoknya.
    """
    bukti = periksa(kata_kunci, frozenset({kata_kunci}))
    assert bukti.ada, f"Kata kunci {kata_kunci!r} tidak mengenali dirinya sendiri."
    assert bukti.dari_kata_kunci, (
        f"Kata kunci {kata_kunci!r} hanya lolos lewat kata umum administratif, "
        "bukan sebagai kata kunci topik."
    )


@pytest.mark.parametrize(
    "ejaan",
    ["e-court", "e court", "ecourt", "E Court", "e-Court", "ECOURT"],
)
def test_varian_ejaan_ecourt_dikenali(ejaan: str) -> None:
    """Masyarakat menulis e-court dengan setidaknya tiga cara. Semuanya harus jalan.

    Bug nyata: "e court itu apa dan bagaimana daftarnya" ditolak, sementara
    "e-court" dijawab dengan keyakinan tinggi — persis perilaku yang membuat
    pengguna menyimpulkan sistemnya tidak membaca pertanyaan.
    """
    bukti = periksa(ejaan, frozenset({"e-court"}))
    assert bukti.ada, f"Ejaan {ejaan!r} tidak dikenali sebagai bukti domain."


def test_kata_kunci_berstrip_tidak_membuat_kata_umum_lolos() -> None:
    """Perbaikan pencocokan frasa tidak boleh melonggarkan penjaga.

    Kata kunci "e-court" dirapikan menjadi "e court" — dua kata. Pencocokan
    frasa longgar yang naif akan menganggap "court" atau "e" sendirian sebagai
    bukti. Dua kata itu terlalu umum: "e" muncul di mana-mana.
    """
    assert not periksa("saya suka main basket di court", frozenset({"e-court"})).ada
    assert not periksa("e rapor anak saya jelek", frozenset({"e-court"})).ada


@pytest.mark.parametrize(
    "teks",
    [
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
    ],
)
def test_pertanyaan_ngawur_tetap_ditolak_dengan_kata_kunci_sungguhan(teks: str) -> None:
    """Dijalankan terhadap 124 kata kunci sungguhan, bukan daftar kecil.

    Daftar kecil buatan tangan mudah lolos; yang berbahaya justru kecocokan
    tak sengaja dengan kata kunci spesifik domain ("biaya", "alur", "anak").
    """
    assert not periksa_dengan_koreksi(teks, teks, frozenset(KATA_KUNCI_TERKURASI)).ada, teks


def test_setiap_kata_kunci_berstrip_atau_berspasi_punya_jalur_cocok() -> None:
    """Frasa (mengandung spasi setelah dirapikan) harus punya jalur pencocokan.

    Versi lama hanya memeriksa `in` pada himpunan kata untuk kata kunci satu
    kata, dan `in` pada string mentah untuk frasa. Kata kunci seperti "e-court"
    jatuh di antara keduanya: bukan satu kata utuh, tetapi juga tidak pernah ada
    sebagai substring teks mentah pengguna.
    """
    majemuk = [k for k in KATA_KUNCI_TERKURASI if " " in k or "-" in k]
    assert majemuk, "Tidak ada kata kunci majemuk — tes ini tidak menguji apa pun."

    for kata_kunci in majemuk:
        rapi = kata_kunci.replace("-", " ")
        ada_bukti = periksa(rapi, frozenset({kata_kunci})).ada
        assert ada_bukti, f"Kata kunci majemuk {kata_kunci!r} tidak punya jalur cocok."
