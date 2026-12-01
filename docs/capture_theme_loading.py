"""Tangkap bukti visual tema pada berbagai ukuran perangkat.

Untuk layar tunggu, gunakan docs/verify_loading_states.py — skrip itu yang
menangani keadaan menghubungkan / lambat / gagal dengan benar. Percobaan
menangkap layar tunggu dari sini pernah gagal karena melambatkan jaringan
secara global sejak awal, sehingga bundel JavaScript ikut tertunda dan React
belum hidup saat pengukuran dilakukan.

    /Users/mvmho11/miniconda3/bin/python3 docs/capture_theme_loading.py
"""

import pathlib

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000"
OUT = pathlib.Path("docs/screenshots")
OUT.mkdir(parents=True, exist_ok=True)

# (nama berkas, lebar, tinggi, tema)
SHOTS = [
    ("20-mobile-terang-390", 390, 844, "light"),
    ("21-mobile-gelap-390", 390, 844, "dark"),
    ("22-mobile-kecil-320-terang", 320, 720, "light"),
    ("23-tablet-terang-768", 768, 900, "light"),
    ("28-desktop-gelap-1440", 1440, 900, "dark"),
    ("29-desktop-terang-1440", 1440, 900, "light"),
]


def main() -> None:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        for name, width, height, theme in SHOTS:
            page = browser.new_page(
                viewport={"width": width, "height": height}, device_scale_factor=2
            )
            # Tema disetel sebelum halaman dimuat agar tidak ada kedipan tema.
            page.add_init_script(f"localStorage.setItem('siperdata:theme', '{theme}')")
            page.goto(URL, wait_until="networkidle")
            page.wait_for_timeout(1400)  # beri waktu animasi masuk selesai

            path = OUT / f"{name}.png"
            # Sengaja BUKAN full_page: halaman ponsel setinggi ±17.000 px. Bila
            # dicetak pada lebar 7,2 cm di dokumen, seluruh teks menjadi tak
            # terbaca dan berkas membengkak. Yang ingin ditunjukkan adalah rupa
            # tema, dan itu tercakup oleh satu layar.
            page.screenshot(path=str(path), full_page=False)

            actual = page.evaluate("() => document.documentElement.dataset.theme")
            overflow = page.evaluate(
                "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"
            )
            print(f"{path.name:32s} tema={actual:5s} limpahan={overflow}px")
            page.close()
        browser.close()


if __name__ == "__main__":
    main()
