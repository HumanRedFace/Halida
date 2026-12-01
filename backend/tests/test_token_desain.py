"""Uji presentasi — kelas CSS yang dipakai harus benar-benar ada di tema.

Kenapa uji ini ada
-----------------
Tombol "Rute ke kantor" pada versi pertama memakai `bg-accent` dan `size-3.5`.
Keduanya TIDAK ada di tema proyek ini (Tailwind v4 dengan token di globals.css:
`--color-brand-500`, bukan `--color-accent`). Akibatnya:

  * Tailwind tidak menghasilkan aturan apa pun untuk kelas itu;
  * tombol utama dirender tanpa latar — tampak seperti teks biasa;
  * `tsc` tetap hijau, `eslint` tetap hijau, dan uji backend tetap hijau.

Bug ini hanya tertangkap karena warnanya diperiksa lewat browser sungguhan.
Uji ini memindahkan pemeriksaan itu ke suite, supaya tidak perlu manusia melihat
screenshot setiap kali.

Batas uji ini
-------------
Yang diperiksa adalah KELAS WARNA saja, bukan seluruh utilitas Tailwind. Kelas
seperti `border-t`, `shadow-lg`, `text-sm`, atau `ring-inset` bukan warna dan
sengaja dilewati. Utilitas ukuran tidak diperiksa di sini karena daftar baku
Tailwind panjang dan mudah berubah; kekeliruan `size-3.5` ditangkap oleh uji
khusus `test_kartu_kantor_memakai_token_yang_ada`.
"""

from __future__ import annotations

import re
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
FRONTEND = BACKEND_ROOT.parent / "frontend"
GLOBALS = FRONTEND / "src" / "app" / "globals.css"
KOMPONEN = FRONTEND / "src" / "presentation" / "components"

# Prefiks utilitas yang benar-benar mewarnai sesuatu.
_PREFIKS_WARNA = ("bg", "text", "border", "outline", "from", "to", "via", "fill", "stroke")

# Akhiran yang menandakan kelas itu BUKAN warna melainkan sisi/ukuran/gaya.
_BUKAN_WARNA = {
    # sisi border
    "t", "b", "l", "r", "x", "y", "s", "e", "tl", "tr", "bl", "br", "ss", "se",
    # ukuran teks
    "xs", "sm", "base", "lg", "xl", "2xl", "3xl", "4xl", "5xl", "6xl", "7xl",
    "8xl", "9xl",
    # bayangan & efek (shadow-color tidak dipakai proyek ini)
    "none", "sm", "md", "lg", "xl", "2xl", "inner",
    # mode ring
    "inset", "offset", "width", "color", "spacing",
    # posisi & perataan
    "center", "left", "right", "start", "end", "justify", "top", "bottom",
    "baseline", "middle",
    # lain-lain
    "auto", "full", "hidden", "visible", "transparent", "current", "inherit",
    "clip", "ellipsis", "wrap", "nowrap", "balance", "pretty", "collapse",
    "separate", "solid", "dashed", "dotted", "double", "reverse",
}

# Kelas warna yang memakai skala angka baku Tailwind (bukan token tema):
# `bg-black/70`, `text-white`, `from-black/60`. Diperiksa lewat daftar warna
# bawaan, bukan lewat angka.
_WARNA_BAKU = {"white", "black"}

# Sisi border yang boleh mendahului warna: `border-t-brand-ink` (spinner) sah.
_SISI_BORDER = {"t", "b", "l", "r", "x", "y", "s", "e"}

_POLA_KOMENTAR = (
    re.compile(r"/\*.*?\*/", re.DOTALL),
    re.compile(r"//[^\n]*"),
)


def _tanpa_komentar(isi: str) -> str:
    """Buang komentar sebelum memindai.

    Tanpa langkah ini, tes membaca komentar yang MENJELASKAN token dan
    melaporkannya sebagai kelas yang dipakai — kegagalan palsu yang sudah
    menimpa saya sekali. Yang diuji harus kode, bukan catatan tentang kode.
    """
    for pola in _POLA_KOMENTAR:
        isi = pola.sub("", isi)
    return isi


def _token_tema() -> set[str]:
    """Ambil nama token warna dari globals.css: `--color-*` → `nama-token`."""
    isi = GLOBALS.read_text(encoding="utf-8")
    return set(re.findall(r"--color-([a-z0-9-]+)\s*:", isi))


def _kelas_warna(berkas: Path) -> set[str]:
    """Ambil kandidat kelas warna dari berkas, tanpa varian (`hover:` dsb.)."""
    isi = _tanpa_komentar(berkas.read_text(encoding="utf-8"))
    pola = re.compile(r"(?<![\w:-])(" + "|".join(_PREFIKS_WARNA) + r")-([a-z][a-z0-9-]*)")
    hasil: set[str] = set()
    for prefiks, sisa in pola.findall(isi):
        inti = sisa.split("/")[0]
        if inti in _BUKAN_WARNA:
            continue
        if inti.startswith("gradient"):
            continue
        if inti[0].isdigit():
            continue
        # `border-t-brand-ink`: sisi border lalu warna. Yang diuji warnanya.
        bagian = inti.split("-")
        if prefiks == "border" and bagian[0] in _SISI_BORDER and len(bagian) > 1:
            inti = "-".join(bagian[1:])
        hasil.add(f"{prefiks}-{inti}")
    return hasil


def _dikenal(kelas: str, token: set[str]) -> bool:
    """Apakah kelas warna ini punya padanan di tema?"""
    _, _, inti = kelas.partition("-")
    if inti in _WARNA_BAKU or inti in token:
        return True
    # Keluarga token: `brand-500` ada → `brand` sah sebagai keluarga, dan
    # `border-brand` (tanpa angka) memang bukan kesalahan.
    if inti in {t.rsplit("-", 1)[0] for t in token if "-" in t}:
        return True
    return False


def test_setiap_kelas_warna_punya_token_tema() -> None:
    """Kelas warna tanpa token berarti elemen tanpa warna sama sekali.

    Inilah bug nyata yang mendasari uji ini: `bg-accent` tidak ada di tema,
    sehingga tombol "Rute ke kantor" tampil tanpa latar dan tidak terbaca
    sebagai tombol.
    """
    token = _token_tema()
    assert token, "Tidak ada token --color-* terbaca dari globals.css"

    asing: dict[str, list[str]] = {}
    for berkas in sorted(KOMPONEN.glob("*.tsx")):
        for kelas in sorted(_kelas_warna(berkas)):
            if not _dikenal(kelas, token):
                asing.setdefault(berkas.name, []).append(kelas)

    assert not asing, (
        "Kelas warna tanpa token tema (Tailwind tidak menghasilkan aturan apa pun, "
        f"jadi tampilannya tidak seperti yang dimaksud): {asing}"
    )


def test_token_penting_yang_dipakai_tema_memang_ada() -> None:
    """Jaring pengaman bila globals.css berubah nama tokennya."""
    token = _token_tema()
    for wajib in (
        "brand-400", "brand-500", "brand-ink", "surface-2", "surface-3",
        "line-subtle", "text-primary", "text-secondary", "text-tertiary",
    ):
        assert wajib in token, f"Token '{wajib}' hilang dari globals.css"


def test_kartu_kantor_memakai_token_yang_ada() -> None:
    """Uji khusus berkas yang pernah salah — dijaga eksplisit.

    Daftar terlarang di bawah adalah token fiktif yang sempat saya tulis. Bila
    salah satunya muncul lagi, tombolnya akan kembali tanpa warna.
    """
    isi = (KOMPONEN / "office-card.tsx").read_text(encoding="utf-8")
    for terlarang in (
        "bg-accent", "text-accent", "surface-raised", "surface-sunken",
        "accent-foreground", "size-3.5",
    ):
        assert terlarang not in isi, f"'{terlarang}' bukan token proyek ini"
    # Tombol utama harus memakai warna brand yang nyata.
    assert "bg-brand-500" in isi
    assert "text-brand-ink" in isi
