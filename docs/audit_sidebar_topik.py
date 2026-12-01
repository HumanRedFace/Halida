"""Ukur tata letak panel Konsultasi SETELAH panel topik sisi kiri dihapus.

Latar: `topic-rail.tsx` (daftar 86 topik di sisi kiri) dihapus total karena
mempersempit layar ponsel. Audit ini menjaga dua hal yang mudah rusak tanpa
ketahuan:

    1. Panel topik memang TIDAK ADA lagi di semua lebar.
       Ini penjaga regresi: kalau seseorang mengembalikannya — atau lupa
       menghapusnya dari salah satu breakpoint — audit gagal. Tanpa
       pemeriksaan ini, "sudah dihapus" hanya klaim.

    2. Ruang yang dibebaskan benar-benar netral.
       Kolom teks dibatasi `max-w-3xl` (768 px) dan dipusatkan dengan
       `mx-auto`, jadi pada layar lebar WAJAR ada ruang kosong di kiri dan
       kanan. Yang diperiksa bukan "tidak ada ruang kosong", melainkan
       ruang kosong itu SEIMBANG. Kalau panel kiri dihapus tetapi wadahnya
       masih menyisakan kolom kosong, teks akan terdorong ke kanan: sisa kiri
       jauh lebih besar dari sisa kanan. Itu tanda penghapusan belum tuntas,
       dan tata letak ponsel akan kembali sempit.

    3. Tidak ada luapan mendatar di ponsel — sebab itulah panelnya dihapus.

Dijalankan terhadap server dev :3000 yang hidup.
"""

from __future__ import annotations

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000/"
UKURAN = [
    (1512, 860, "1500an"),
    (1440, 900, "1440"),
    (1366, 768, "1366"),
    (1280, 800, "1280"),
    (1024, 768, "1024"),
    (768, 1024, "tablet"),
    (390, 844, "hp"),
    (360, 740, "hp-kecil"),
]

# Batas kolom teks. Dinaikkan dari 768 ke 1024 px setelah pengguna melaporkan
# ruang kosong ~23 % per sisi pada layar 1440 px. Angka ini WAJIB sama dengan
# `max-w-[64rem]` di chat-panel.tsx; kalau salah satu diubah sendirian, audit
# ini akan menangkap ketidakcocokannya. 3 px toleransi pembulatan.
BATAS_KOLOM = 1024
TOLERANSI = 3

SKRIP = """
() => {
  const b = (el) => (el ? Math.round(el.getBoundingClientRect().width) : 0);
  const rect = (el) => {
    if (!el) return null;
    const r = el.getBoundingClientRect();
    return { kiri: Math.round(r.left), lebar: Math.round(r.width) };
  };

  // Panel topik lama: <aside> dengan label tertentu.
  const railLama = document.querySelector('aside[aria-label="Daftar topik pendampingan"]');
  // Jaring pengaman kedua: elemen apa pun yang masih memuat "klik untuk bertanya".
  const teksRail = [...document.querySelectorAll('aside, nav')].some((el) =>
    /klik untuk bertanya/i.test(el.textContent || ''),
  );

  const kolom = document.querySelector('.chat-scroll > div');
  const kartu = document.querySelector('.surface-raised');
  const form = document.querySelector('form');
  const scroller = document.querySelector('.chat-scroll');

  const rKartu = rect(kartu);
  const rKolom = rect(kolom);

  return {
    railAda: Boolean(railLama),
    teksRailAda: teksRail,
    kartu: b(kartu),
    kolom: b(kolom),
    form: b(form),
    tinggiScroller: scroller ? Math.round(scroller.clientHeight) : 0,
    // Jarak tepi kartu ke kolom teks, KIRI dan KANAN. Yang penting bukan
    // besarnya, melainkan selisihnya: kolom dipusatkan, jadi keduanya harus
    // hampir sama. Selisih besar = masih ada kolom kosong sisa panel kiri.
    sisaKiri: rKartu && rKolom ? rKolom.kiri - rKartu.kiri : -1,
    sisaKanan:
      rKartu && rKolom ? rKartu.kiri + rKartu.lebar - (rKolom.kiri + rKolom.lebar) : -1,
    ofX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
  };
}
"""


def main() -> int:
    gagal: list[str] = []
    print(
        f"{'layar':<10} {'panel-topik':<12} {'kartu':<7} {'kolom':<7} "
        f"{'kiri':<6} {'kanan':<6} {'ofX':<4}"
    )
    print("-" * 62)

    with sync_playwright() as p:
        peramban = p.chromium.launch()
        for lebar, tinggi, nama in UKURAN:
            halaman = peramban.new_page(viewport={"width": lebar, "height": tinggi})
            halaman.goto(URL, wait_until="networkidle")
            halaman.wait_for_timeout(1600)
            h = halaman.evaluate(SKRIP)
            halaman.close()

            tanda = []
            # (1) Panel topik harus benar-benar hilang di SEMUA lebar.
            if h["railAda"] or h["teksRailAda"]:
                tanda.append("PANEL-TOPIK-MASIH-ADA")
            # (2) Tidak ada luapan mendatar.
            if h["ofX"] > 0:
                tanda.append(f"MELUAP-X-{h['ofX']}px")
            # (3) Kolom teks tidak boleh lebih lebar dari batas baca.
            if h["kolom"] > BATAS_KOLOM + TOLERANSI:
                tanda.append(f"KOLOM-TERLALU-LEBAR-{h['kolom']}px")
            # (4) Kolom teks harus tetap terpusat. Selisih kiri-kanan > 40 px
            # berarti masih ada kolom kosong di satu sisi — sisa panel kiri.
            selisih = abs(h["sisaKiri"] - h["sisaKanan"])
            if selisih > 40:
                tanda.append(f"TIDAK-TERPUSAT (kiri {h['sisaKiri']} / kanan {h['sisaKanan']})")

            if tanda:
                gagal.extend(f"{nama}: {t}" for t in tanda)

            print(
                f"{nama:<10} {('ADA' if h['railAda'] or h['teksRailAda'] else 'tidak'):<12} "
                f"{h['kartu']:<7} {h['kolom']:<7} {h['sisaKiri']:<6} "
                f"{h['sisaKanan']:<6} {h['ofX']:<4}"
                + ("  " + " ".join(tanda) if tanda else "")
            )
        peramban.close()

    print()
    if gagal:
        for g in gagal:
            print(f"GAGAL: {g}")
        return 1
    print(
        "HASIL: panel topik sisi kiri sudah tidak ada di semua lebar; "
        "tidak ada luapan mendatar; kolom baca sesuai batas yang disepakati (1024 px)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
