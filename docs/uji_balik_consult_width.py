"""Uji balik audit_consult_width: suntikkan cacat, audit HARUS menolak.

Dijalankan manual saat audit diubah. Kalau audit tetap melaporkan OK ketika
cacat disuntikkan, kriteria barunya tidak mengukur apa pun.
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

SKRIP_AUDIT = Path("/Users/mvmho11/Documents/Halida/docs/audit_consult_width.py")

CACAT = {
    "form selebar kartu": "const f=document.querySelector('form');"
    "f.style.width=Math.round(document.querySelector('.surface-raised')"
    ".getBoundingClientRect().width)+'px';",
    "form menyempit 600px": "const f=document.querySelector('form');f.style.width='600px';",
    "form dikeluarkan dari kartu": "const f=document.querySelector('form');"
    "document.querySelector('.surface-raised').after(f);",
}

# Audit asli dijalankan dengan halaman yang sudah disuntik — bukan salinannya.
HARNESS = re.sub(
    r"with sync_playwright\(\) as p:[\s\S]*?return hasil or \{\}",
    '''with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(1200)
        page.evaluate("() => { " + SUNTIK + " }")
        page.wait_for_timeout(400)
        hasil = page.evaluate(SKRIP)
        browser.close()
    return hasil or {}''',
    SKRIP_AUDIT.read_text(),
    count=1,
)


def main() -> int:
    gagal = 0
    for nama, suntik in CACAT.items():
        ns: dict = {"__name__": "audit_uji", "SUNTIK": suntik}
        exec(compile(HARNESS, "audit_consult_width", "exec"), ns)
        d = ns["ukur"](1512, 982)

        pesan = []
        if not d["formDiDalamKartu"]:
            pesan.append("kolom tulis DI LUAR kartu")
        if not d["formMentokBawah"]:
            pesan.append("tidak menempel tepi bawah")
        if not d["formMenutupSel"]:
            pesan.append(
                f"form {d['formKiri']}..{d['formKanan']} tidak menutup sel "
                f"{d['selKiri']}..{d['selKanan']}"
            )
        if d["formKeluarKartu"]:
            pesan.append("form keluar tepi kartu")

        status = "TERTANGKAP" if pesan else "LOLOS (BURUK!)"
        if not pesan:
            gagal += 1
        print(f"{nama:<30} {status:<12} {'; '.join(pesan)}")

    print()
    print("SEMUA CACAT TERTANGKAP" if gagal == 0 else f"{gagal} cacat TIDAK tertangkap")
    return 1 if gagal else 0


if __name__ == "__main__":
    sys.exit(main())
