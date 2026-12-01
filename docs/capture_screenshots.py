"""Ambil screenshot dokumentasi dari aplikasi yang benar-benar berjalan.

Antarmuka kini BUKAN halaman gulir, melainkan satu layar dengan lima panel yang
ditukar lewat hash URL (#konsultasi, #topik, #cara-kerja, #metrik, #tentang).
Skrip ini dulu memakai scroll_into_view pada id seksi lama (#tanya, #topik, ...)
dan gagal total setelah panel diperlebar. Sekarang panel dipilih lewat hash,
persis seperti yang dilakukan pengguna saat mengeklik menu.

Prasyarat (dua proses harus hidup):
    backend : cd backend && ../.venv/bin/python -m uvicorn app.main:app --port 8010
    frontend: cd frontend && npm run dev     (port 3000)

Jalankan:
    /Users/mvmho11/miniconda3/bin/python3 docs/capture_screenshots.py
"""

from __future__ import annotations

import sys
from pathlib import Path

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

OUTPUT_DIR = Path(__file__).resolve().parent / "screenshots"
BASE_URL = "http://localhost:3000"

DESKTOP = {"width": 1440, "height": 900}
MOBILE = {"width": 390, "height": 844}

DEMO_QUESTION = "saya tidak mampu bayar biaya sidang, apakah bisa gratis?"
SAPAAN = "halo"
WAIT_AFTER_ASK_MS = 2600
SETTLE_MS = 1100

# Panel ditukar lewat hash. Nilainya sama dengan PANEL_IDS di
# frontend/src/application/use-panel-navigation.ts.
PANELS = (
    ("01-hero", "konsultasi"),
    ("05-katalog-topik", "topik"),
    ("06-cara-kerja", "cara-kerja"),
    ("07-metrik-model", "metrik"),
)


def buka_panel(page, panel: str) -> None:
    """Pindah panel lewat hash, lalu tunggu animasinya selesai."""
    page.evaluate(
        "panel => { window.location.hash = panel;"
        " window.dispatchEvent(new HashChangeEvent('hashchange')); }",
        panel,
    )
    page.wait_for_timeout(SETTLE_MS)


def capture(page, device_config: dict, prefix: str, mobile: bool) -> list[Path]:
    """Ambil seluruh tangkapan layar untuk satu ukuran viewport."""
    saved: list[Path] = []

    def shot(name: str, *, full_page: bool = False) -> Path:
        path = OUTPUT_DIR / f"{prefix}-{name}.png"
        page.screenshot(path=str(path), full_page=full_page)
        saved.append(path)
        print(f"  ✓ {path.name}")
        return path

    page.set_viewport_size(device_config)
    page.goto(f"{BASE_URL}/#konsultasi", wait_until="load")
    page.wait_for_timeout(SETTLE_MS + 600)

    # Sapaan dua tahap: bukti bahwa persona memperkenalkan diri sekali saja.
    kotak = page.locator("textarea").first
    kotak.fill(SAPAAN)
    page.keyboard.press("Enter")
    page.wait_for_timeout(WAIT_AFTER_ASK_MS)
    shot("01-hero")

    # Pertanyaan sungguhan, lalu jawaban lengkap dengan meter keyakinan.
    kotak.fill(DEMO_QUESTION)
    page.wait_for_timeout(400)
    shot("02-input-terisi")

    page.keyboard.press("Enter")
    page.wait_for_timeout(WAIT_AFTER_ASK_MS + 600)
    shot("03-jawaban-asisten")
    shot("04-panel-percakapan")

    for name, panel in PANELS[1:]:
        buka_panel(page, panel)
        shot(name)

    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(400)
    shot("08-halaman-penuh", full_page=True)

    return saved


def main() -> int:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()

        for label, viewport, prefix, mobile in (
            ("Desktop 1440px", DESKTOP, "desktop", False),
            ("Mobile 390px", MOBILE, "mobile", True),
        ):
            print(f"\n[{label}]")
            context = browser.new_context(
                viewport=viewport,
                device_scale_factor=2 if mobile else 1,
                is_mobile=mobile,
                has_touch=mobile,
            )
            page = context.new_page()
            try:
                capture(page, viewport, prefix, mobile)
            except PlaywrightTimeout as exc:
                print(f"  ! timeout: {exc}", file=sys.stderr)
                return 1
            finally:
                context.close()

        browser.close()

    print(f"\nSelesai. Screenshot tersimpan di {OUTPUT_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
