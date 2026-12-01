"""Optimalkan tangkapan layar agar dokumen tidak membengkak.

Screenshot diambil pada device_scale_factor=2, dan PNG menyimpan setiap piksel
tanpa kompresi lossy. Hasilnya 17 MB untuk 26 berkas — dokumen .docx ikut
membengkak dan lambat dibuka. Percobaan menyimpan ulang sebagai PNG
(`optimize=True`) justru MEMBESARKAN berkas, karena PNG yang sudah dioptimasi
peramban tidak dapat dipadatkan lagi; itu sebabnya skrip ini tidak lagi memakai
PNG.

Yang dipakai sekarang: JPEG kualitas 88 pada lebar cetak yang benar-benar
dibutuhkan. Diukur pada desktop-01-hero.png: PNG 551 KB -> JPEG 64 KB, sekitar
sembilan kali lebih kecil, pada ukuran yang tetap 1240 px sehingga tidak ada
piksel yang hilang di halaman.

KENAPA JPEG AMAN DI SINI
    Tangkapan layar antarmuka tidak memakai transparansi; latarnya selalu
    solid. Yang dikorbankan JPEG hanyalah ketajaman tepi pada teks kecil, dan
    pada kualitas 88 itu tidak terlihat pada 200 dpi di kertas. Diagram dan
    grafik HASIL build_figures.py sengaja TIDAK ikut diubah: garis tipis dan
    label sumbu butuh PNG tanpa kompresi lossy.

    /Users/mvmho11/miniconda3/bin/python3 docs/optimize_screenshots.py
"""

from __future__ import annotations

import pathlib

from PIL import Image

SHOTS = pathlib.Path(__file__).resolve().parent / "screenshots"

# Lebar maksimum per kelompok, dihitung dari kebutuhan cetak dokumen:
# gambar selebar 15,5 cm pada 200 dpi hanya butuh 1220 px, dan gambar ponsel
# selebar 7,2 cm hanya butuh 570 px. Menyimpan lebih lebar dari itu menambah
# ukuran berkas tanpa satu pun piksel yang terlihat di halaman.
MAX_WIDTH = {
    "desktop": 1240,
    "tablet": 900,
    "mobile": 700,
}
DEFAULT_MAX_WIDTH = 900

# Kualitas JPEG. 88 dipilih dari perbandingan langsung: 82 mulai memperlihatkan
# cincin samar di sekitar teks putih di atas latar gelap, 92 menambah 20% ukuran
# tanpa perbedaan yang terlihat.
KUALITAS_JPEG = 88


def max_width_for(name: str) -> int:
    """Lebar maksimum ditentukan dari kata kunci di nama berkas.

    Prefiks bernomor ("28-desktop-...") dan tanpa nomor ("desktop-...") harus
    sama-sama dikenali; pencocokan hanya pada awal nama akan melewatkan yang
    bernomor.
    """
    lowered = name.lower()
    for keyword, width in MAX_WIDTH.items():
        if keyword in lowered:
            return width
    return DEFAULT_MAX_WIDTH


def main() -> None:
    berkas = sorted(SHOTS.glob("*.png"))
    before = sum(p.stat().st_size for p in berkas)
    hasil: list[pathlib.Path] = []

    for path in berkas:
        image = Image.open(path)
        limit = max_width_for(path.name)

        if image.width > limit:
            tinggi = round(image.height * limit / image.width)
            image = image.resize((limit, tinggi), Image.LANCZOS)

        if image.mode != "RGB":
            # Latar putih: tangkapan layar tidak butuh alfa, dan kanal alfa
            # inilah penyumbang ukuran terbesar pada PNG.
            latar = Image.new("RGB", image.size, (255, 255, 255))
            latar.paste(image, mask=image.split()[-1] if image.mode in ("RGBA", "LA") else None)
            image = latar

        target = path.with_suffix(".jpg")
        image.save(target, "JPEG", quality=KUALITAS_JPEG, optimize=True, progressive=True)
        path.unlink()  # PNG asli tidak disimpan: dua berkas kembar membingungkan
        hasil.append(target)
        print(f"  ✓ {target.name}")

    after = sum(p.stat().st_size for p in hasil)
    print(f"\n{len(hasil)} berkas diubah ke JPEG")
    print(f"sebelum: {before / 1024 / 1024:.1f} MB")
    print(f"sesudah: {after / 1024 / 1024:.1f} MB")
    print(f"hemat:   {(1 - after / before) * 100:.0f}%")


if __name__ == "__main__":
    main()
