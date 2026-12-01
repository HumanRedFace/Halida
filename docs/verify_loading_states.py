"""Uji deterministik layar tunggu pada koneksi lambat.

Halaman dimuat normal lebih dulu, BARU jaringan dilambatkan. Urutan ini penting:
menunda jaringan sejak awal ikut menahan bundel JavaScript sehingga React belum
hidup dan tidak ada yang bisa bereaksi — itu menguji hal yang salah.

    /Users/mvmho11/miniconda3/bin/python3 docs/verify_loading_states.py
"""

import pathlib
import time

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000"
OUT = pathlib.Path("docs/screenshots")
OUT.mkdir(parents=True, exist_ok=True)

# Latensi 11 detik: cukup lama untuk melewati ambang "lambat" (6 detik) namun
# masih berakhir, sehingga pemulihan setelah jawaban tiba dapat diuji.
LATENCY_MS = 11000

# (waktu sejak kirim, teks yang harus terlihat, nama berkas)
EXPECTED = [
    (900, "Menghubungkan ke layanan", "25-loading-menghubungkan.png"),
    (6600, "Koneksi sedang lambat", "26-loading-koneksi-lambat.png"),
]


def overlay_text(page) -> str:
    return page.evaluate(
        """() => {
          const el = document.querySelector('[role="status"][aria-live]');
          return el ? el.innerText.replace(/\\s+/g, ' ').trim() : '';
        }"""
    )


def throttle(cdp, latency: int) -> None:
    cdp.send(
        "Network.emulateNetworkConditions",
        {
            "offline": False,
            "latency": latency,
            "downloadThroughput": 30 * 1024 // 8,
            "uploadThroughput": 30 * 1024 // 8,
        },
    )


def main() -> None:
    failures = 0

    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        page = browser.new_page(viewport={"width": 390, "height": 780}, device_scale_factor=2)

        # 1. Muat halaman pada kecepatan normal.
        page.goto(URL, wait_until="networkidle")
        page.wait_for_selector("textarea")
        page.wait_for_timeout(600)

        # 2. Baru lambatkan jaringan.
        cdp = page.context.new_cdp_session(page)
        cdp.send("Network.enable")
        throttle(cdp, LATENCY_MS)

        page.fill("textarea", "apakah saya bisa berperkara gratis?")
        started = time.monotonic()
        page.click('button[type="submit"]')

        # Polling, bukan jeda tetap. Pada latensi 11 detik, waktu tiba respons
        # bergeser beberapa ratus milidetik; jeda tetap membuat uji ini gagal
        # secara acak. Polling menunggu keadaan yang diharapkan tercapai.
        for at_ms, expected, filename in EXPECTED:
            deadline = at_ms / 1000 + 4.0  # toleransi longgar, tetap terbatas
            waited = 0.0
            text = ""
            while waited < deadline:
                text = overlay_text(page)
                if expected in text:
                    break
                page.wait_for_timeout(200)
                waited += 0.2
            elapsed = time.monotonic() - started
            ok = expected in text
            failures += 0 if ok else 1
            print(f"{'OK   ' if ok else 'GAGAL'} +{elapsed:>5.1f}s  mengharapkan {expected!r}")
            print(f"           terlihat: {text[:105]!r}")
            page.screenshot(path=str(OUT / filename))

        # 3. Pulihkan jaringan; overlay harus hilang dan jawaban muncul.
        throttle(cdp, 0)
        page.wait_for_timeout(9000)
        still_there = overlay_text(page)
        answered = page.evaluate(
            "() => /Keyakinan/.test(document.body.innerText)"
        )
        print(f"\nsetelah jawaban tiba: overlay={'masih ada' if still_there else 'hilang'}, "
              f"jawaban={'tampil' if answered else 'TIDAK ADA'}")

        # 4. Uji fase gagal: matikan backend sama sekali.
        cdp.send("Network.emulateNetworkConditions", {
            "offline": True, "latency": 0,
            "downloadThroughput": -1, "uploadThroughput": -1,
        })
        page.fill("textarea", "berapa biaya perkara?")
        page.click('button[type="submit"]')
        page.wait_for_timeout(2500)
        failed_text = overlay_text(page)
        ok = "Koneksi gagal" in failed_text
        failures += 0 if ok else 1
        print(f"{'OK   ' if ok else 'GAGAL'} mode luring     mengharapkan 'Koneksi gagal'")
        print(f"           terlihat: {failed_text[:105]!r}")
        page.screenshot(path=str(OUT / "27-loading-koneksi-gagal.png"))

        has_retry = page.evaluate(
            "() => [...document.querySelectorAll('button')].some(b => b.textContent.trim() === 'Coba lagi')"
        )
        failures += 0 if has_retry else 1
        print(f"{'OK   ' if has_retry else 'GAGAL'} tombol 'Coba lagi' {'tersedia' if has_retry else 'TIDAK ADA'}")

        browser.close()

    print()
    print("Semua keadaan layar tunggu terbukti." if failures == 0 else f"{failures} pemeriksaan gagal.")


if __name__ == "__main__":
    main()
