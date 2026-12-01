"""Siapkan aset gambar dari folder logo/ ke frontend/public/.

Dijalankan sekali, atau ulang bila logo diganti:
    /Users/mvmho11/miniconda3/bin/python3 docs/prepare_assets.py

Yang dihasilkan
---------------
logo-wordmark.png   wordmark apa adanya dari logo/logo.png (latar transparan)

Catatan penting: wordmark memakai huruf "SIPER" berwarna navy tua (#01183e).
Diukur terhadap latar aplikasi gelap #0b1024, kontrasnya hanya 1,3:1 — praktis
tak terlihat. Percobaan memetakan huruf navy menjadi putih DITOLAK karena ikut
memutihkan panel "FAQ Pendampingan Peradilan" dan lencana FAQ, sehingga teks
putih di dalamnya hilang. Karena itu logo dibiarkan utuh dan diletakkan di atas
pelat berlatar terang saat tema gelap (lihat brand-mark.tsx).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC_WORDMARK = ROOT / "logo" / "logo.png"
SRC_BADGE = ROOT / "logo" / "tab_logo.png"
PUBLIC = ROOT / "frontend" / "public"

ICON_SIZES = (32, 192, 512)
APPLE_SIZE = 180
NAVY = (11, 16, 36)

def rounded_mask(size: int, radius_ratio: float = 0.22) -> Image.Image:
    """Mask sudut membulat, digambar 4x lalu diperkecil agar tepinya halus."""
    scale = 4
    big = Image.new("L", (size * scale, size * scale), 0)
    from PIL import ImageDraw

    ImageDraw.Draw(big).rounded_rectangle(
        (0, 0, size * scale - 1, size * scale - 1),
        radius=int(size * scale * radius_ratio),
        fill=255,
    )
    return big.resize((size, size), Image.LANCZOS)


def build_icons(badge: Image.Image) -> list[str]:
    """Ikon aplikasi: sudut transparan supaya tampil bulat di semua peramban."""
    made = []
    for size in ICON_SIZES:
        icon = badge.copy()
        icon.thumbnail((size, size), Image.LANCZOS)
        square = Image.new("RGBA", (size, size), (0, 0, 0, 0))
        square.paste(icon, ((size - icon.width) // 2, (size - icon.height) // 2))
        square.putalpha(rounded_mask(size))
        target = PUBLIC / f"icon-{size}.png"
        square.save(target, optimize=True)
        made.append(str(target.relative_to(ROOT)))
    return made


def build_apple_icon(badge: Image.Image) -> str:
    """apple-touch-icon tidak boleh ber-alfa: iOS mengisi sudutnya hitam."""
    icon = badge.convert("RGB").copy()
    icon.thumbnail((APPLE_SIZE, APPLE_SIZE), Image.LANCZOS)
    canvas = Image.new("RGB", (APPLE_SIZE, APPLE_SIZE), NAVY)
    canvas.paste(icon, ((APPLE_SIZE - icon.width) // 2, (APPLE_SIZE - icon.height) // 2))
    target = PUBLIC / "apple-touch-icon.png"
    canvas.save(target, optimize=True)
    return str(target.relative_to(ROOT))


def main() -> None:
    PUBLIC.mkdir(parents=True, exist_ok=True)

    wordmark = Image.open(SRC_WORDMARK).convert("RGBA")
    badge = Image.open(SRC_BADGE).convert("RGBA")

    # Kanvas asli menyisakan margin kosong tidak merata (9px atas, 18px bawah,
    # 12px kanan). Pada tinggi render 44px, sisa itu tampak sebagai logo yang
    # tidak rata dengan tepi konten. Dipotong rapat ke isi yang terlihat.
    cropped = wordmark.crop(wordmark.getbbox())
    cropped.save(PUBLIC / "logo-wordmark.png", optimize=True)
    print("wordmark :", wordmark.size, "-> dipotong", cropped.size, "-> logo-wordmark.png")
    for path in build_icons(badge):
        print("ikon     :", path)
    print("apple    :", build_apple_icon(badge))


if __name__ == "__main__":
    main()
