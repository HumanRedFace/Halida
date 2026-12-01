"""Ukur apakah navigasi muat dan tidak meluber pada lima lebar ponsel.

Desain navigasi berubah: di bawah 768 px strip menu teks diganti satu tombol
garis-tiga di samping toggle tema. Skrip ini mengukur desain YANG BERLAKU
SEKARANG, bukan yang lama:

  < 768 px  tombol garis-tiga harus ada, strip menu teks harus TERSEMBUNYI,
            dan tombolnya harus berada di kiri toggle tema.
  >= 768 px strip menu penuh harus terlihat, muat tanpa geseran, dan menu
            terakhir tidak terpotong.

Yang diukur diambil dari peramban, bukan dugaan.
"""

from __future__ import annotations

from playwright.sync_api import sync_playwright

LEBAR = (320, 360, 390, 414, 768, 1024)

# Batas Tailwind `md`, tempat strip menu penuh mulai ditampilkan.
AMBANG_MD = 768


def ukur(page) -> dict:
    return page.evaluate(
        """() => {
            const header = document.querySelector('header');
            const strip = header ? header.querySelector('ul') : null;
            const tombolMenu = header ? header.querySelector('button[aria-controls="menu-sempit"]') : null;
            // Label toggle berbahasa Indonesia ("Ubah ke tampilan gelap/terang").
            const toggle = header
                ? [...header.querySelectorAll('button')].find(b =>
                      /tampilan (gelap|terang)/i.test(b.getAttribute('aria-label') || ''))
                : null;

            const tampak = (el) => {
                if (!el) return false;
                const r = el.getBoundingClientRect();
                const g = getComputedStyle(el);
                return r.width > 0 && r.height > 0 && g.display !== 'none' && g.visibility !== 'hidden';
            };

            const rMenu = tombolMenu ? tombolMenu.getBoundingClientRect() : null;
            const rToggle = toggle ? toggle.getBoundingClientRect() : null;

            return {
                stripTampak: tampak(strip),
                menuTampak: tampak(tombolMenu),
                toggleTampak: tampak(toggle),
                // Tombol menu harus DI KIRI toggle: right-nya tidak melewati left toggle.
                menuDiKiriToggle: rMenu && rToggle ? rMenu.right <= rToggle.left + 1 : null,
                jarakMenuToggle: rMenu && rToggle ? +(rToggle.left - rMenu.right).toFixed(1) : null,
                stripMeluber: strip ? strip.scrollWidth - strip.clientWidth : 0,
                overflowDokumen:
                    document.documentElement.scrollWidth - document.documentElement.clientWidth,
            };
        }"""
    )


def nilai(gagal: int, lebar: int, d: dict) -> tuple[int, str]:
    if lebar < AMBANG_MD:
        # Ponsel: hamburger wajib ada, strip teks wajib tersembunyi.
        benar = (
            d["menuTampak"]
            and not d["stripTampak"]
            and d["toggleTampak"]
            and d["menuDiKiriToggle"] is True
            and d["overflowDokumen"] <= 1
        )
        ket = (
            f"menu={d['menuTampak']} strip_teks={d['stripTampak']} toggle={d['toggleTampak']} "
            f"menu_di_kiri_toggle={d['menuDiKiriToggle']} jarak={d['jarakMenuToggle']}px "
            f"overflow={d['overflowDokumen']}px"
        )
    else:
        # Desktop: strip penuh wajib tampil, muat, tidak terpotong.
        benar = (
            d["stripTampak"]
            and not d["menuTampak"]
            and d["stripMeluber"] <= 1
            and d["overflowDokumen"] <= 1
        )
        ket = (
            f"strip_teks={d['stripTampak']} hamburger={d['menuTampak']} "
            f"meluber={d['stripMeluber']}px overflow={d['overflowDokumen']}px"
        )

    status = "OK   " if benar else "GAGAL"
    print(f"{status} {lebar:>4}px | {ket}")
    return (0 if benar else 1), status


def main() -> int:
    gagal = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for lebar in LEBAR:
            ctx = browser.new_context(
                viewport={"width": lebar, "height": 844},
                device_scale_factor=2,
                is_mobile=lebar < AMBANG_MD,
                has_touch=lebar < AMBANG_MD,
            )
            page = ctx.new_page()
            page.goto("http://localhost:3000/", wait_until="load")
            page.wait_for_timeout(1400)
            gagal += nilai(gagal, lebar, ukur(page))[0]
            ctx.close()
        browser.close()

    print(f"\n{len(LEBAR) - gagal}/{len(LEBAR)} lebar bersih")
    return 1 if gagal else 0


if __name__ == "__main__":
    raise SystemExit(main())
