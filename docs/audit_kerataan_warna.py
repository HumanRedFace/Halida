"""Ukur dua hal TERPISAH pada latar kartu: RONA dan TERANG.

KENAPA DIPISAH
    Keluhan "warnanya tidak merata" dan "kok gradasinya hilang" terdengar
    bertentangan, padahal keduanya soal hal berbeda:

      RONA (R−B)   bergeser biru <-> krem. Inilah yang terbaca sebagai BELANG.
                   Tidak boleh ada, berapa pun besarnya.
      TERANG (L)   bergeser terang <-> gelap pada rona yang sama. Inilah yang
                   membuat gradasi terlihat halus dan disengaja. Harus ada, tapi
                   berbatas — terlalu besar terbaca sebagai kusam.

    Gradasi lama (150deg, biru di kiri-atas ke krem di kanan-bawah) menggeser
    keduanya, jadi rona ikut bergeser dan terbaca belang. Versi yang mematikannya
    membuang keduanya, jadi gradasi hilang. Yang benar: rona tetap, terang
    bergerak. Audit ini karena itu menuntut dua arah berlawanan.

METODE
    MEDIAN per baris, bukan piksel tunggal, dan hanya di pita bebas teks yang
    koordinatnya diambil dari DOM. Tiga jebakan yang sudah terbukti menyesatkan
    dan ditangani di sini:
      1. Garis yang menembus teks/tombol mengukur huruf, bukan latar.
      2. Garis pemisah header membentang selebar kartu, jadi median per baris
         pun tidak menyelamatkannya -> perlu tolak_pencilan().
      3. Sorotan tepi atas (radial 180 px, aktif di tema gelap) memang berwarna
         biru; ia disengaja, jadi pengukuran dimulai di bawah pitanya.
"""

from __future__ import annotations

import sys
from statistics import median

from PIL import Image
from playwright.sync_api import sync_playwright

AMBANG_RONA = 5       # rona praktis rata; di atas ini mulai terlihat belang
MIN_TERANG_V = 4      # bukti gradasi benar-benar ada (menurun)
MAKS_TERANG_V = 16    # lebih dari ini terbaca sebagai bayangan kotor, bukan gradasi
MAKS_TERANG_H = 3     # mendatar harus rata supaya tidak terlihat miring
URL = "http://localhost:3000/"
TANGKAP = "/tmp/ratakan-kartu.png"
SKALA = 2

SKRIP_AREA = """
() => {
  const kartu = document.querySelector('.surface-raised');
  const isi = document.querySelector('.chat-scroll');
  const form = document.querySelector('form');
  const k = kartu.getBoundingClientRect();
  const i = isi.getBoundingClientRect();
  const f = form.getBoundingClientRect();
  // Anak terakhir di dalam area percakapan = isi paling bawah yang ada.
  const anak = [...isi.querySelectorAll(':scope > div')];
  const dasarIsi = anak.length
    ? Math.max(...anak.map((el) => el.getBoundingClientRect().bottom))
    : i.top;
  return {
    // KIRI/KANAN diambil dari KOLOM PERCAKAPAN, bukan dari kartu.
    // Sejak daftar topik menempati sisi kiri kartu (>=1024 px), memakai tepi
    // kartu membuat garis ukur menyeberangi dua latar berbeda — latar daftar
    // di kiri dan latar percakapan di kanan — sehingga audit melaporkan
    // "terang bergeser mendatar" padahal gradasinya sendiri rata. Yang ingin
    // diukur adalah gradasi di dalam satu permukaan, jadi permukaannya yang
    // harus dipakai.
    kiri: i.left, kanan: i.right, atas: k.top, bawah: k.bottom,
    y0: Math.ceil(Math.max(dasarIsi, k.top) + 20),
    y1: Math.floor(f.top - 20),
    // Warna dasar kartu (tanpa gradasi) — pembanding mutlak.
    warnaDasar: getComputedStyle(kartu).backgroundColor,
  };
}
"""


def luminans(p: tuple[int, int, int]) -> float:
    return 0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2]


def rona(p: tuple[int, int, int]) -> int:
    """Selisih merah-biru: penanda kehangatan, penangkap pergeseran rona."""
    return p[0] - p[2]


def median_baris(g: Image.Image, y: int, x0: int, x1: int, langkah: int = 4):
    """Median RGB satu baris penuh — kebal terhadap teks dan garis tipis."""
    px = [g.getpixel((x, y)) for x in range(x0, x1, langkah)]
    return tuple(int(median([p[i] for p in px])) for i in range(3))


def median_lajur(g: Image.Image, x: int, y0: int, y1: int, langkah: int = 4):
    px = [g.getpixel((x, y)) for y in range(y0, y1, langkah)]
    return tuple(int(median([p[i] for p in px])) for i in range(3))


def tolak_pencilan(profil: list[tuple[int, int, int]], jendela: int = 5) -> list:
    """Buang baris yang menyimpang jauh dari tetangganya.

    Garis pemisah header/footer dan border membentang SELEBAR kartu, jadi
    median per baris TIDAK menyelamatkannya: pada percobaan sebelumnya satu
    baris garis (206,207,215) membuat audit melaporkan rona bergeser 24 dan
    gradasi 33 — padahal seluruh baris lain hanya bergerak 4 satuan. Baris
    seperti itu harus dibuang sebelum amplitudo dihitung.
    """
    if len(profil) < jendela * 2:
        return profil
    bersih = []
    for i, p in enumerate(profil):
        sekitar = profil[max(0, i - jendela): i + jendela + 1]
        acuan = median([luminans(q) for q in sekitar])
        if abs(luminans(p) - acuan) <= 8:
            bersih.append(p)
    return bersih or profil


def main() -> int:
    tema = sys.argv[1] if len(sys.argv) > 1 else "light"
    with sync_playwright() as p:
        peramban = p.chromium.launch()
        halaman = peramban.new_page(
            viewport={"width": 1512, "height": 860}, device_scale_factor=SKALA
        )
        halaman.goto(URL, wait_until="networkidle")
        halaman.wait_for_timeout(1500)
        halaman.evaluate(f"document.documentElement.setAttribute('data-theme','{tema}')")
        halaman.wait_for_timeout(1200)
        area = halaman.evaluate(SKRIP_AREA)
        halaman.screenshot(path=TANGKAP)
        peramban.close()

    if area["y1"] - area["y0"] < 60:
        print("Area kosong terlalu sempit untuk diukur.")
        return 2

    g = Image.open(TANGKAP).convert("RGB")
    x0, x1 = int((area["kiri"] + 120) * SKALA), int((area["kanan"] - 120) * SKALA)
    y0, y1 = int(area["y0"] * SKALA), int(area["y1"] * SKALA)

    # Profil MENURUN diukur pada pita sisi kiri di dalam kartu, bukan hanya di
    # area kosong: area kosong terletak di bagian bawah kartu (40–81% tinggi),
    # jadi gradasi yang membentang penuh kartu hanya berubah sedikit di sana.
    # Pita x = kiri+40..kiri+140 bebas dari teks pada semua tinggi kartu.
    xp0, xp1 = int((area["kiri"] + 40) * SKALA), int((area["kiri"] + 140) * SKALA)
    # Mulai 200 px di bawah tepi atas: di situlah pita "sorotan" (radial 180px,
    # aktif pada tema gelap) berakhir. Sorotan itu DISENGAJA dan berwarna biru,
    # jadi kalau ikut diukur ia akan selalu melaporkan "rona bergeser" padahal
    # yang diukur bukan gradasi kartu melainkan efek cahaya yang diinginkan.
    # Yang diperiksa di sini adalah gradasi terang-gelap di bawah pita itu.
    yp0 = int((area["atas"] + 200) * SKALA)
    yp1 = int((area["bawah"] - 6) * SKALA)
    menurun = tolak_pencilan(
        [
            median_baris(g, y, xp0, xp1, langkah=2)
            for y in range(yp0, yp1, int(8 * SKALA))
        ]
    )
    # Profil mendatar: median tiap lajur di area kosong yang sama.
    mendatar = tolak_pencilan(
        [
            median_lajur(g, x, y0, y1)
            for x in range(x0, x1, int(40 * SKALA))
        ]
    )

    hasil = {
        "rona_v": max(map(rona, menurun)) - min(map(rona, menurun)),
        "rona_h": max(map(rona, mendatar)) - min(map(rona, mendatar)),
        "terang_v": round(
            max(map(luminans, menurun)) - min(map(luminans, menurun)), 1
        ),
        "terang_min": round(min(map(luminans, menurun)), 1),
        "terang_max": round(max(map(luminans, menurun)), 1),
        "terang_h": round(
            max(map(luminans, mendatar)) - min(map(luminans, mendatar)), 1
        ),
    }

    # Warna dasar kartu sebagai pembanding mutlak: kartu tidak boleh lebih gelap
    # daripada dirinya sendiri. Menghitung sendiri dari string rgb() membuat
    # skrip tidak bergantung pada token CSS.
    dasar = [int(v) for v in area["warnaDasar"].strip("rgb() ").split(",")[:3]]
    lum_dasar = round(luminans(tuple(dasar)), 1)

    print(f"tema      : {tema}")
    print(f"tangkapan : {TANGKAP}")
    print(
        f"area ukur : x {area['kiri'] + 120:.0f}..{area['kanan'] - 120:.0f}"
        f"  y {area['y0']}..{area['y1']}  (area kosong, dari DOM)"
    )
    print(f"cuplikan  : {len(menurun)} baris, {len(mendatar)} lajur\n")

    print(f"  rona   menurun  {hasil['rona_v']:>5}   harus <= {AMBANG_RONA}")
    print(f"  rona   mendatar {hasil['rona_h']:>5}   harus <= {AMBANG_RONA}")
    print(
        f"  terang menurun  {hasil['terang_v']:>5}   harus {MIN_TERANG_V}..{MAKS_TERANG_V}"
        f"  <- ada gradasi, tapi tidak kotor"
    )
    print(f"  terang mendatar {hasil['terang_h']:>5}   harus <= {MAKS_TERANG_H}\n")

    print(f"  luminans dasar kartu : {lum_dasar}   (warna dasar, tanpa gradasi)")
    print(
        f"  luminans terukur     : {hasil['terang_min']} .. {hasil['terang_max']}"
        f"   (gradasi tidak boleh turun di bawah dasar)"
    )
    print(f"  contoh menurun: atas {menurun[0]} ... bawah {menurun[-1]}")

    gagal = []
    if hasil["rona_v"] > AMBANG_RONA:
        gagal.append("rona bergeser menurun -> terbaca belang")
    if hasil["rona_h"] > AMBANG_RONA:
        gagal.append("rona bergeser mendatar -> terbaca belang")
    if hasil["terang_v"] < MIN_TERANG_V:
        gagal.append("tidak ada gradasi terang menurun -> terlihat datar")
    if hasil["terang_v"] > MAKS_TERANG_V:
        gagal.append(
            f"gradasi terlalu berat ({hasil['terang_v']} > {MAKS_TERANG_V})"
            " -> terbaca kusam/kotor"
        )
    if hasil["terang_min"] < lum_dasar - 1:
        gagal.append(
            f"kartu lebih gelap dari warna dasarnya ({hasil['terang_min']}"
            f" < {lum_dasar}) -> bagian bawah terlihat kotor"
        )
    if hasil["terang_h"] > MAKS_TERANG_H:
        gagal.append("terang bergeser mendatar -> terlihat miring")

    print()
    if gagal:
        for g_ in gagal:
            print(f"GAGAL: {g_}")
        return 1
    print("HASIL: rona rata (tidak belang) DAN gradasi terang menurun ada")
    return 0


if __name__ == "__main__":
    sys.exit(main())
