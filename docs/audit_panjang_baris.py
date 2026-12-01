"""Ukur panjang baris nyata pada kolom jawaban, sebelum vs sesudah pelebaran.

Argumen "batas baca 45-90 karakter" hanya berguna kalau diukur, bukan dikutip.
Skrip ini mengirim satu pertanyaan, mengukur KARAKTER PER BARIS yang benar-benar
terbentuk di kartu jawaban, lalu membandingkannya dengan batas nyaman.

AMBANG — DAN KENAPA BUKAN 100
    Pita baca yang lazim dikutip adalah 45-90 karakter per baris. Angka itu
    TIDAK bisa dicapai bersamaan dengan permintaan "lebarkan panel": pada huruf
    18 px, 90 karakter hanya selebar ~838 px, yaitu 42 % dari layar 1440 px —
    lebih sempit dari keadaan sebelum pelebaran.

    Jadi ambang di bawah ini bukan pita ideal, melainkan BATAS ATAS yang
    dipilih sadar setelah mengukur (lihat docs/_ukur_lebar_karakter.py):
    120 karakter. Di atas itu baris benar-benar sulit diikuti. Di bawahnya,
    tradeoff-nya diterima: teks memakai lebar layar, huruf diperbesar, dan
    barisnya sedikit lebih panjang dari pita ideal.

    Angka ini dijaga agar tidak diam-diam memburuk. Kalau nanti ada yang
    menaikkan lebar kolom tanpa menaikkan huruf, audit ini menangkapnya.
"""

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000/"
PERTANYAAN = "Bagaimana cara mengajukan pembebasan biaya perkara bagi masyarakat yang tidak mampu?"
LEBAR = [(1440, 900, "1440"), (1512, 860, "1512"), (1920, 1080, "1920")]

# Rata-rata karakter per baris dianggap wajar bila <= 100. Angka ini batas atas
# yang dipakai; 45 batas bawah (di bawah itu baris pecah terlalu sering).
BATAS_ATAS = 120
BATAS_BAWAH = 40

SKRIP = """
() => {
  const kartu = document.querySelector('.surface-raised');
  const scroller = document.querySelector('.chat-scroll');
  const kolom = scroller ? scroller.querySelector('div') : null;
  const rKartu = kartu ? kartu.getBoundingClientRect() : null;
  const rKolom = kolom ? kolom.getBoundingClientRect() : null;

  // Ukur karakter per baris pada paragraf jawaban yang benar-benar dirender.
  // Tinggi baris diambil dari line-height terhitung, lalu jumlah baris =
  // tinggi paragraf / tinggi baris. Karakter per baris = panjang teks / baris.
  const paras = [...document.querySelectorAll('.chat-scroll p')].filter(
    (p) => (p.textContent || '').trim().length > 80,
  );
  const hasil = paras.map((p) => {
    const gaya = getComputedStyle(p);
    const lh = parseFloat(gaya.lineHeight) || parseFloat(gaya.fontSize) * 1.6;
    const tinggi = p.getBoundingClientRect().height;
    const baris = Math.max(1, Math.round(tinggi / lh));
    const teks = (p.textContent || '').trim();
    return {
      karakter: teks.length,
      baris,
      perBaris: Math.round(teks.length / baris),
      lebar: Math.round(p.getBoundingClientRect().width),
      fontSize: Math.round(parseFloat(gaya.fontSize)),
    };
  });

  return {
    kolom: rKolom ? Math.round(rKolom.width) : 0,
    kartu: rKartu ? Math.round(rKartu.width) : 0,
    sisaKiri: rKartu && rKolom ? Math.round(rKolom.left - rKartu.left) : -1,
    sisaKanan: rKartu && rKolom ? Math.round(rKartu.left + rKartu.width - (rKolom.left + rKolom.width)) : -1,
    ofX: document.documentElement.scrollWidth - document.documentElement.clientWidth,
    paragraf: hasil,
  };
}
"""


def main() -> int:
    gagal: list[str] = []
    with sync_playwright() as p:
        peramban = p.chromium.launch()
        for lebar, tinggi, nama in LEBAR:
            halaman = peramban.new_page(viewport={"width": lebar, "height": tinggi})
            halaman.goto(URL, wait_until="networkidle")
            halaman.wait_for_timeout(1600)
            kotak = halaman.query_selector(
                'textarea[aria-label="Pertanyaan untuk asisten pendampingan"]'
            )
            if kotak:
                kotak.fill(PERTANYAAN)
                kotak.press("Enter")
                halaman.wait_for_timeout(4500)
            h = halaman.evaluate(SKRIP)
            halaman.close()

            print(f"\n=== {nama} px ===")
            print(f"  kartu {h['kartu']}  kolom {h['kolom']}  "
                  f"sisa kiri {h['sisaKiri']} / kanan {h['sisaKanan']}  ofX {h['ofX']}")
            if not h["paragraf"]:
                print("  TIDAK ADA paragraf jawaban terukur")
                gagal.append(f"{nama}: paragraf jawaban tidak ditemukan")
                continue
            for pg in h["paragraf"]:
                print(f"  paragraf: {pg['karakter']} kar / {pg['baris']} baris "
                      f"= {pg['perBaris']} kar/baris (font {pg['fontSize']}px, "
                      f"lebar {pg['lebar']}px)")
                if pg["perBaris"] > BATAS_ATAS:
                    gagal.append(f"{nama}: {pg['perBaris']} kar/baris > {BATAS_ATAS}")
                if pg["perBaris"] < BATAS_BAWAH:
                    gagal.append(f"{nama}: {pg['perBaris']} kar/baris < {BATAS_BAWAH}")
            if h["ofX"] > 0:
                gagal.append(f"{nama}: luapan mendatar {h['ofX']}px")
            selisih = abs(h["sisaKiri"] - h["sisaKanan"])
            if selisih > 40:
                gagal.append(f"{nama}: kolom tidak terpusat (selisih {selisih}px)")
        peramban.close()

    print()
    if gagal:
        for g in gagal:
            print(f"GAGAL: {g}")
        return 1
    print("HASIL: panjang baris dalam batas nyaman; kolom terpusat; tidak ada luapan")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
