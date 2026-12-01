"""Audit responsivitas menyeluruh pada 14 lebar perangkat.

Fokus: apakah ada limpahan horizontal pada dokumen, target sentuh di bawah
40 px, dan teks di bawah 10 px. Limpahan horizontal inilah yang paling sering
luput: halaman tetap "terlihat baik" pada tangkapan layar, padahal dapat digeser
menyamping. Riwayat nyata: navigasi kehilangan label "Tentang" menjadi "Te"
pada 320-414 px karena strip menu memakai overflow-x-auto tanpa lebar yang
cukup — dokumen tidak melimpah, tetapi isi strip terpotong.

    /Users/mvmho11/miniconda3/bin/python3 docs/audit_responsive.py
"""

from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

LEBAR = (320, 360, 375, 390, 412, 414, 430, 540, 640, 768, 834, 1024, 1280, 1440)
PANEL = ("konsultasi", "topik", "cara-kerja", "metrik", "tentang")

TARGET_SENTUH_MIN = 40  # px
TEKS_MIN = 10  # px


def periksa(page) -> dict:
    return page.evaluate(
        """([batasSentuh, batasTeks, panel]) => {
            const hasil = {melimpah: 0, sentuhKecil: [], teksKecil: [], panelTerlihat: []};
            hasil.melimpah = document.documentElement.scrollWidth
                              - document.documentElement.clientWidth;

            // Skip-link aksesibilitas sengaja berukuran 1x1 px sampai ia menerima
            // fokus papan ketik; ia bukan target sentuh, jadi dikecualikan.
            const tautanLompat = new Set(document.querySelectorAll('.sr-only'));

            for (const el of document.querySelectorAll('button, a, [role="button"]')) {
                const r = el.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) continue;
                if (tautanLompat.has(el) || el.closest('.sr-only')) continue;
                if (r.height < batasSentuh || r.width < 24) {
                    const t = (el.innerText || el.getAttribute('aria-label') || '').trim().slice(0, 22);
                    if (t) hasil.sentuhKecil.push(`${t} ${Math.round(r.width)}x${Math.round(r.height)}`);
                }
            }

            for (const el of document.querySelectorAll('p, span, li, button, a, h1, h2, h3')) {
                if (!el.innerText || !el.innerText.trim()) continue;
                const r = el.getBoundingClientRect();
                if (r.width === 0 || r.height === 0) continue;
                const px = parseFloat(getComputedStyle(el).fontSize);
                if (px > 0 && px < batasTeks) {
                    hasil.teksKecil.push(`${el.innerText.trim().slice(0, 20)} ${px}px`);
                }
            }

            // Panel non-aktif disembunyikan lewat class Tailwind "hidden"
            // (display:none), bukan atribut `hidden`. Yang menentukan adalah
            // apakah ia benar-benar dirender.
            hasil.panelTerlihat = [...document.querySelectorAll('.panel-masuk')]
                .filter(p => p.offsetParent !== null || getComputedStyle(p).display !== 'none').length;
            hasil.panel = panel;
            return hasil;
        }""",
        [TARGET_SENTUH_MIN, TEKS_MIN, PANEL],
    )


def main() -> int:
    gagal = 0
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for lebar in LEBAR:
            ctx = browser.new_context(
                viewport={"width": lebar, "height": 900},
                is_mobile=lebar < 768,
                has_touch=lebar < 768,
            )
            page = ctx.new_page()
            page.goto("http://localhost:3000/#konsultasi", wait_until="load")
            page.wait_for_timeout(900)

            masalah = []
            for panel in PANEL:
                page.evaluate(
                    "p => { window.location.hash = p;"
                    " window.dispatchEvent(new HashChangeEvent('hashchange')); }",
                    panel,
                )
                page.wait_for_timeout(450)
                d = periksa(page)
                if d["melimpah"] > 1:
                    masalah.append(f"{panel}: limpahan {d['melimpah']}px")
                if d["panelTerlihat"] != 1:
                    masalah.append(f"{panel}: {d['panelTerlihat']} panel tampil")
                if d["sentuhKecil"]:
                    masalah.append(f"{panel}: sentuh {d['sentuhKecil'][:2]}")
                if d["teksKecil"]:
                    masalah.append(f"{panel}: teks {d['teksKecil'][:2]}")

            status = "OK   " if not masalah else "GAGAL"
            if masalah:
                gagal += 1
            print(f"{status} {lebar:>4}px" + (" | " + "; ".join(masalah[:3]) if masalah else ""))
            ctx.close()
        browser.close()

    print(f"\n{len(LEBAR) - gagal}/{len(LEBAR)} lebar bersih")
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
