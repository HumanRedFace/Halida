"""Ukur panel Konsultasi pada ukuran layar nyata pengguna.

Kenapa skrip terpisah, bukan menambah ke audit_responsive.py?
  Audit itu memeriksa luapan horizontal pada 14 lebar. Pertanyaan di sini berbeda:
  pada tinggi layar yang berbeda (577 vs 900 px), apakah kartu Konsultasi masih
  mengisi panel dan masih menyisakan ruang kosong di bawah?
"""

from __future__ import annotations

import json
from typing import Any

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000/"
UKURAN = [(1280, 577), (1440, 900), (1512, 982), (1920, 1080), (390, 844)]

SKRIP = """
() => {
  const kartu = document.querySelector('.surface-raised');
  if (!kartu) return null;
  const r = kartu.getBoundingClientRect();
  const panel = [...document.querySelectorAll('.panel-masuk')].find(p => !p.classList.contains('hidden'));
  const pr = panel.getBoundingClientRect();
  const pesan = document.querySelector('.chat-scroll');
  const form = document.querySelector('form');
  const fr = form.getBoundingClientRect();
  return {
    kartuLebar: Math.round(r.width),
    kartuTinggi: Math.round(r.height),
    pesanTinggi: Math.round(pesan.getBoundingClientRect().height),
    formLebar: Math.round(fr.width),
    panelTinggi: Math.round(pr.height),
    isiPanel: Math.round((r.height / pr.height) * 100),
    kiri: Math.round(r.left),
    kanan: Math.round(window.innerWidth - r.right),
    bawah: Math.round(window.innerHeight - r.bottom),
    overflowHalaman: document.documentElement.scrollHeight - window.innerHeight,
    overflowPanel: panel.scrollHeight - panel.clientHeight,
    // Kolom tulis harus berada DI DALAM kartu dan menempel di tepi bawahnya.
    // Sebelum ada pemeriksaan ini, form sempat berada di luar kartu sehingga
    // kartu berakhir dengan sudut membulat di atas kolom tulis — terlihat
    // seperti dua panel. Semua ukuran lain tetap "OK" saat itu terjadi.
    formDiDalamKartu: kartu.contains(form),
    formMentokBawah: Math.abs(fr.bottom - r.bottom) <= 2,
    // Form harus menutup penuh sel percakapan di kedua tepinya. Pada kondisi
    // normal form = induk selnya, karena keduanya sama-sama flex-1 di kolom yang
    // sama — membandingkan form dengan induknya tidak akan pernah gagal.
    // Uji balik membuktikan dua cacat nyata tertangkap:
    //   form selebar kartu (1472px) -> melewati tepi kanan sel 329 px
    //   form 600px                  -> tidak menutup tepi kanan sel 530 px
    // Keduanya lolos bila hanya `mentokBawah` yang diperiksa.
    formKiri: Math.round(fr.left),
    formKanan: Math.round(fr.right),
    selKiri: (() => {
      const el = document.querySelector('.chat-scroll');
      return el ? Math.round(el.getBoundingClientRect().left) : 0;
    })(),
    selKanan: (() => {
      const el = document.querySelector('.chat-scroll');
      return el ? Math.round(el.getBoundingClientRect().right) : 0;
    })(),
    formMenutupSel: (() => {
      const el = document.querySelector('.chat-scroll');
      if (!el) return false;
      const s = el.getBoundingClientRect();
      return Math.abs(fr.left - s.left) <= 2 && Math.abs(fr.right - s.right) <= 2;
    })(),
    formKeluarKartu: fr.right > r.right + 2 || fr.left < r.left - 2,
    // Pada layar < 1024 px daftar topik disembunyikan, jadi form harus selebar
    // kartu lagi. Dua kriteria ini bergantian menurut lebar layar.
    daftarTampil: (() => {
      const el = document.querySelector('aside[aria-label="Daftar topik pendampingan"]');
      return el ? getComputedStyle(el).display !== 'none' : false;
    })(),
  };
}
"""


def ukur(width: int, height: int) -> dict[str, Any]:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width": width, "height": height})
        page.goto(URL, wait_until="networkidle")
        page.wait_for_timeout(900)
        hasil = page.evaluate(SKRIP)
        browser.close()
    return hasil or {}


def main() -> int:
    print(f"{'layar':<12} {'kartu':<14} {'isi':<5} {'kiri':<5} {'kanan':<6} {'bawah':<6} "
          f"{'of-hal':<7} {'of-panel':<9} {'pesan':<6}")
    print("-" * 78)

    bermasalah = 0
    for w, h in UKURAN:
        d = ukur(w, h)
        if not d:
            print(f"{w}x{h}  GAGAL: kartu tidak ditemukan")
            bermasalah += 1
            continue

        # Kriteria yang benar-benar penting:
        #   - tidak ada luapan halaman (satu layar)
        #   - kartu mengisi > 96% tinggi panel
        #   - sisa ruang bawah < 32 px (bukan ruang kosong besar)
        #   - pada >= 1024px, ruang kiri/kanan tipis (< 40 px)
        gagal = []
        if d["overflowHalaman"] > 0:
            gagal.append("halaman meluap")
        if d["isiPanel"] < 96:
            gagal.append(f"kartu hanya {d['isiPanel']}% panel")
        if d["bawah"] >= 32:
            gagal.append(f"ruang bawah {d['bawah']}px")
        if w >= 1024 and max(d["kiri"], d["kanan"]) >= 40:
            gagal.append(f"samping {max(d['kiri'], d['kanan'])}px")
        # Kriteria struktur kartu: kolom tulis adalah bagian dari kartu, bukan
        # band terpisah di bawahnya. Tanpa dua pemeriksaan ini, form dapat
        # berdiri di luar kartu dan skrip tetap melaporkan OK.
        if not d["formDiDalamKartu"]:
            gagal.append("kolom tulis DI LUAR kartu")
        if not d["formMentokBawah"]:
            gagal.append("kolom tulis tidak menempel tepi bawah kartu")
        # Form harus menutup penuh sel percakapannya, apa pun lebar layarnya.
        # Ini berlaku seragam: pada < 1024 px sel itu selebar kartu, pada
        # >= 1024 px sel itu selebar kartu dikurangi daftar topik. Satu
        # kriteria, dua geometri — tidak ada cabang yang bisa saling menutupi.
        if not d["formMenutupSel"]:
            gagal.append(
                f"kolom tulis {d['formKiri']}..{d['formKanan']} tidak menutup sel "
                f"{d['selKiri']}..{d['selKanan']}"
            )
        if d["formKeluarKartu"]:
            gagal.append("kolom tulis keluar dari tepi kartu")

        tanda = "OK   " if not gagal else "MASALAH"
        if gagal:
            bermasalah += 1
        print(
            f"{w}x{h:<7} {d['kartuLebar']}x{d['kartuTinggi']:<8} {d['isiPanel']:>3}%  "
            f"{d['kiri']:<5} {d['kanan']:<6} {d['bawah']:<6} {d['overflowHalaman']:<7} "
            f"{d['overflowPanel']:<9} {d['pesanTinggi']:<6} {tanda} {'; '.join(gagal)}"
        )

    print()
    print(json.dumps({"bermasalah": bermasalah, "diuji": len(UKURAN)}, ensure_ascii=False))
    return 1 if bermasalah else 0


if __name__ == "__main__":
    raise SystemExit(main())
