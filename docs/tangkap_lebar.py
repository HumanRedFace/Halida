"""Tangkap layar desktop setelah kolom dilebarkan, untuk bukti visual.

Menyertakan satu pertanyaan dengan jawaban panjang — justru jawaban panjang yang
paling terlihat bedanya antara kolom sempit dan lebar.
"""

from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000/"
Q = "Bagaimana cara mengajukan pembebasan biaya perkara bagi masyarakat yang tidak mampu?"
KELUARAN = Path("/tmp/tangkapan_lebar")
UKURAN = [(1440, 900, "desk1440"), (1920, 1080, "desk1920")]


def main() -> int:
    KELUARAN.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch()
        for lebar, tinggi, nama in UKURAN:
            hal = b.new_page(viewport={"width": lebar, "height": tinggi}, device_scale_factor=2)
            hal.goto(URL, wait_until="networkidle")
            hal.wait_for_timeout(1500)
            k = hal.query_selector('textarea[aria-label="Pertanyaan untuk asisten pendampingan"]')
            if k:
                k.fill(Q)
                k.press("Enter")
                hal.wait_for_timeout(4500)
            berkas = KELUARAN / f"{nama}.png"
            hal.screenshot(path=str(berkas), full_page=False)
            u = hal.evaluate(
                """() => {
                  const kartu = document.querySelector('.surface-raised');
                  const kolom = document.querySelector('.chat-scroll > div');
                  const rk = kartu.getBoundingClientRect(), rl = kolom.getBoundingClientRect();
                  return {
                    kartu: Math.round(rk.width), kolom: Math.round(rl.width),
                    kiri: Math.round(rl.left - rk.left),
                    kanan: Math.round(rk.left + rk.width - rl.left - rl.width),
                    persen: Math.round((rl.width / rk.width) * 100),
                  };
                }"""
            )
            print(f"{nama}: kartu {u['kartu']} kolom {u['kolom']} "
                  f"({u['persen']}% lebar kartu), sisa kiri {u['kiri']} / kanan {u['kanan']}")
            print(f"   -> {berkas}")
            hal.close()
        b.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
