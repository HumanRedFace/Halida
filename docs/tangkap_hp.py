"""Tangkap layar panel Konsultasi pada ukuran ponsel, untuk bukti visual.

Dipakai setelah panel topik sisi kiri dihapus. Yang dibuktikan: pada 390x844
(iPhone 14) dan 360x740 (ponsel kecil), percakapan memakai lebar yang tersedia
tanpa panel kiri dan tanpa gulir mendatar.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000/"
KELUARAN = Path("/tmp/tangkapan_hp")
UKURAN = [(390, 844, "hp390"), (360, 740, "hp360")]


def main() -> int:
    KELUARAN.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        peramban = p.chromium.launch()
        for lebar, tinggi, nama in UKURAN:
            halaman = peramban.new_page(
                viewport={"width": lebar, "height": tinggi},
                device_scale_factor=2,
                is_mobile=True,
                has_touch=True,
            )
            halaman.goto(URL, wait_until="networkidle")
            halaman.wait_for_timeout(1800)

            # Tanya satu pertanyaan agar jawaban panjang ikut terlihat —
            # justru jawaban panjang yang paling terdampak tata letak sempit.
            kotak = halaman.query_selector('textarea[aria-label="Pertanyaan untuk asisten pendampingan"]')
            if kotak:
                kotak.fill("Bagaimana cara mengajukan pembebasan biaya perkara bagi masyarakat yang tidak mampu?")
                kotak.press("Enter")
                halaman.wait_for_timeout(4000)

            ukur = halaman.evaluate(
                """() => ({
                  ofX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
                  rail: Boolean(document.querySelector('aside[aria-label="Daftar topik pendampingan"]')),
                  kolom: Math.round((document.querySelector('.chat-scroll > div')||{getBoundingClientRect:()=>({width:0})}).getBoundingClientRect().width),
                })"""
            )
            berkas = KELUARAN / f"{nama}.png"
            halaman.screenshot(path=str(berkas), full_page=False)
            print(f"{nama}: ofX={ukur['ofX']} rail={ukur['rail']} kolom={ukur['kolom']} -> {berkas}")
            halaman.close()
        peramban.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
