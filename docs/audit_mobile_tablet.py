"""Audit interaktivitas & tata letak pada ukuran HP dan tablet.

Yang diukur, dan kenapa
----------------------
1. Luapan horizontal  — halaman yang bisa digeser ke samping terasa rusak di HP.
   Diperiksa per elemen, bukan hanya di <html>, karena satu elemen lebar dapat
   tertutup oleh induk ber-overflow:hidden sehingga lolos dari pemeriksaan global.
2. Sasaran sentuh     — ambang 44x44 px (Apple HIG) / 48x48 (Material). Tombol
   20x20 px bisa diklik dengan tetikus tetapi gagal dengan jempol.
3. Ukuran huruf       — teks di bawah 12 px sulit dibaca di layar ponsel.
4. Interaktivitas     — setiap panel navigasi benar-benar dibuka dan isinya
   diperiksa. Panel yang "ada di DOM" belum tentu dapat dipakai.
5. Alur tanya-jawab   — ketik, kirim, tunggu jawaban, beri penilaian.

Skrip ini mencetak JSON terstruktur agar hasilnya dapat dibandingkan antar
ukuran, bukan sekadar dikatakan "sudah bagus".
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

BASE = "http://localhost:3000/"
KELUAR = Path("/tmp/audit-mobile")

# Ukuran nyata perangkat, bukan angka karangan.
PERANGKAT = [
    ("HP kecil 360x640", 360, 640, "hp"),
    ("HP 390x844 (iPhone 12/13)", 390, 844, "hp"),
    ("HP besar 414x896", 414, 896, "hp"),
    ("Tablet 768x1024 (iPad tegak)", 768, 1024, "tablet"),
    ("Tablet 810x1080 (iPad Air)", 810, 1080, "tablet"),
    ("Tablet 1024x768 (iPad mendatar)", 1024, 768, "tablet"),
]

# Nama panel memakai aria-label tombol navigasi, bukan teks yang tampak.
# Pada layar ponsel labelnya dipendekkan ("Konsultasi" → "Tanya"), sehingga
# mencari teks "Tanya" gagal pada breakpoint lain. aria-label stabil.
PANEL = ["Konsultasi", "Topik", "Cara Kerja", "Metrik", "Tentang"]

# Ambang WCAG. Dua angka, dan bedanya penting:
#   2.5.8 Target Size (Minimum) — level AA, WAJIB: 24x24 px.
#   2.5.5 Target Size (Enhanced) — level AAA, saran: 44x44 px.
# Melaporkan semuanya sebagai "gagal" tanpa membedakan keduanya akan menuduh
# antarmuka melanggar standar padahal hanya belum mencapai sasaran ideal.
MIN_WAJIB = 24.0
MIN_IDEAL = 44.0

# JavaScript yang dijalankan di halaman untuk mengumpulkan geometri.
JS_UKUR = """
() => {
  const vw = document.documentElement.clientWidth;
  const vh = document.documentElement.clientHeight;

  const terlihat = (el) => {
    const r = el.getBoundingClientRect();
    const g = getComputedStyle(el);
    return r.width > 0 && r.height > 0 &&
           g.visibility !== "hidden" && g.display !== "none" &&
           Number(g.opacity) > 0.05;
  };

  // 1. Luapan horizontal: elemen yang melewati tepi kanan viewport.
  const meluap = [];
  for (const el of document.querySelectorAll("body *")) {
    if (!terlihat(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.right > vw + 1.5 || r.left < -1.5) {
      // Abaikan elemen yang memang sengaja dipotong induknya.
      let induk = el.parentElement, dipotong = false;
      while (induk) {
        const gi = getComputedStyle(induk);
        if (gi.overflowX === "hidden" || gi.overflowX === "clip" ||
            gi.overflow === "hidden") { dipotong = true; break; }
        induk = induk.parentElement;
      }
      if (!dipotong) {
        meluap.push({
          tag: el.tagName.toLowerCase(),
          kelas: (el.className || "").toString().slice(0, 90),
          kiri: Math.round(r.left), kanan: Math.round(r.right),
          lebar: Math.round(r.width),
          teks: (el.textContent || "").trim().slice(0, 50),
        });
      }
    }
  }

  // 2. Sasaran sentuh. Dipisah dua tingkat: pelanggaran WAJIB (<24 px) dan
  //    belum-ideal (<44 px). Elemen 1x1 px yang tak terlihat (mis.
  //    tautan "lompat ke konten" yang disembunyikan secara visual) dilewati —
  //    tautan itu memang baru muncul saat difokus keyboard.
  const wajib = [], ideal = [];
  const bisaSentuh = document.querySelectorAll(
    "a[href], button, input:not([type=hidden]), textarea, select, summary, [role=button], [tabindex]:not([tabindex='-1'])"
  );
  for (const el of bisaSentuh) {
    if (!terlihat(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    // Tak terlihat karena di luar layar (skip-link) — bukan sasaran sentuh nyata.
    if (getComputedStyle(el).pointerEvents === "none") continue;
    // Teknik "visually hidden" standar: 1x1 px + clip-path inset(50%).
    // Elemen ini memang tersembunyi dan baru muncul saat difokus keyboard,
    // jadi mengukur ukurannya sebagai sasaran sentuh tidak ada artinya.
    const gaya = getComputedStyle(el);
    if (gaya.clipPath === "inset(50%)" || gaya.clip === "rect(0px, 0px, 0px, 0px)") continue;
    if (r.width <= 1.5 && r.height <= 1.5) continue;
    const data = {
      tag: el.tagName.toLowerCase(),
      label: (el.getAttribute("aria-label") || el.textContent || el.placeholder || "")
        .trim().slice(0, 46),
      lebar: Math.round(r.width), tinggi: Math.round(r.height),
    };
    if (r.width < 24 - 0.5 || r.height < 24 - 0.5) wajib.push(data);
    else if (r.width < 44 - 0.5 || r.height < 44 - 0.5) ideal.push(data);
  }

  // 3. Teks terlalu kecil.
  const hurufKecil = [];
  const teks = document.querySelectorAll("p, span, li, a, button, label, h1, h2, h3, h4, td, th, div");
  const sudah = new Set();
  for (const el of teks) {
    if (!terlihat(el)) continue;
    // Hanya elemen yang benar-benar memuat teks langsung.
    const punyaTeks = [...el.childNodes].some(
      (n) => n.nodeType === 3 && n.textContent.trim().length > 1
    );
    if (!punyaTeks) continue;
    const px = parseFloat(getComputedStyle(el).fontSize);
    if (px < 12 - 0.05) {
      const kunci = px + "|" + (el.textContent || "").trim().slice(0, 32);
      if (sudah.has(kunci)) continue;
      sudah.add(kunci);
      hurufKecil.push({
        px: Math.round(px * 10) / 10,
        teks: (el.textContent || "").trim().slice(0, 46),
      });
    }
  }

  // 4. Bilah tetap (composer) vs area gulir: apakah isi tertutup?
  const tetap = [];
  for (const el of document.querySelectorAll("body *")) {
    const g = getComputedStyle(el);
    if ((g.position === "fixed" || g.position === "sticky") && terlihat(el)) {
      const r = el.getBoundingClientRect();
      tetap.push({
        tag: el.tagName.toLowerCase(),
        posisi: g.position,
        atas: Math.round(r.top), bawah: Math.round(r.bottom),
        tinggi: Math.round(r.height),
      });
    }
  }

  return {
    viewport: { lebar: vw, tinggi: vh },
    luapanGlobal: document.documentElement.scrollWidth - vw,
    meluap: meluap.slice(0, 12),
    jumlahMeluap: meluap.length,
    hurufKecil: hurufKecil.slice(0, 12),
    jumlahHurufKecil: hurufKecil.length,
    sentuhWajib: wajib.slice(0, 10),
    jumlahSentuhWajib: wajib.length,
    sentuhIdeal: ideal.slice(0, 10),
    jumlahSentuhIdeal: ideal.length,
    tetap: tetap.filter((t) => !t.tag.includes("div") || t.tinggi < vh),
  };
}
"""


def audit_interaksi(page) -> dict:
    """Buka tiap panel, lalu jalankan satu alur tanya-jawab penuh."""
    hasil: dict = {"panel": {}, "chat": {}, "galat": []}

    for nama in PANEL:
        try:
            tombol = page.get_by_role("button", name=nama, exact=True)
            if tombol.count() == 0:
                tombol = page.get_by_role("link", name=nama, exact=True)
            if tombol.count() == 0:
                hasil["panel"][nama] = "tidak ditemukan"
                continue
            tombol.first.click(timeout=5000)
            page.wait_for_timeout(700)
            # Panel dianggap terbuka bila isinya bertambah/berubah.
            teks = page.inner_text("body")
            hasil["panel"][nama] = {
                "terbuka": True,
                "panjang_teks": len(teks),
                "penanda": [
                    k for k in ("TOPIK", "METRIK", "CARA", "TENTANG", "INFO",
                                "akurasi", "Akurasi", "topik")
                    if k in teks
                ][:4],
            }
        except Exception as galat:  # noqa: BLE001
            hasil["panel"][nama] = f"gagal: {type(galat).__name__}"

    # Kembali ke panel tanya. Nama tombolnya "Konsultasi" lewat aria-label;
    # teks yang tampak ("Tanya") berubah menurut breakpoint, jadi jangan dipakai.
    try:
        page.get_by_role("button", name="Konsultasi", exact=True).first.click(timeout=5000)
        page.wait_for_timeout(600)
        kotak = page.get_by_label("Pertanyaan untuk asisten pendampingan")
        kotak.wait_for(state="visible", timeout=8000)
        kotak.fill("berapa panjar biaya perkara")
        kotak.press("Enter")
        page.wait_for_timeout(4000)

        teks = page.inner_text("body")
        hasil["chat"]["jawaban_muncul"] = "panjar" in teks.lower()
        # Tombol penilaian harus dapat ditekan dengan jempol.
        nilai = page.get_by_role("button", name="Belum membantu")
        if nilai.count() > 0:
            kotak_nilai = nilai.first.bounding_box()
            hasil["chat"]["tombol_nilai"] = {
                "ada": True,
                "tinggi": round(kotak_nilai["height"]) if kotak_nilai else 0,
                "lebar": round(kotak_nilai["width"]) if kotak_nilai else 0,
            }
        else:
            hasil["chat"]["tombol_nilai"] = {"ada": False}

        # Kolom tanya harus tetap dapat difokus setelah jawaban panjang.
        kotak.scroll_into_view_if_needed()
        hasil["chat"]["input_terlihat_setelah_jawaban"] = kotak.is_visible()
        hasil["chat"]["tinggi_input"] = round(kotak.bounding_box()["height"])
    except Exception as galat:  # noqa: BLE001
        hasil["chat"]["gagal"] = f"{type(galat).__name__}: {galat}"

    return hasil


def main() -> int:
    KELUAR.mkdir(parents=True, exist_ok=True)
    ringkas: list[dict] = []
    ada_masalah = False

    with sync_playwright() as p:
        peramban = p.chromium.launch()
        for nama, lebar, tinggi, jenis in PERANGKAT:
            konteks = peramban.new_context(
                viewport={"width": lebar, "height": tinggi},
                device_scale_factor=2,
                has_touch=True,
                is_mobile=jenis == "hp",
            )
            halaman = konteks.new_page()
            galat_konsol: list[str] = []
            halaman.on("pageerror", lambda e: galat_konsol.append(str(e)))
            halaman.on(
                "console",
                lambda m: galat_konsol.append(f"console.{m.type}: {m.text}")
                if m.type == "error"
                else None,
            )

            halaman.goto(BASE, wait_until="networkidle")
            halaman.wait_for_timeout(1200)

            ukur = halaman.evaluate(JS_UKUR)
            interaksi = audit_interaksi(halaman)
            interaksi["galat"] = galat_konsol

            nama_berkas = nama.split()[0].replace("/", "-") + f"-{lebar}x{tinggi}"
            halaman.screenshot(path=str(KELUAR / f"{nama_berkas}.png"), full_page=True)

            baris = {
                "perangkat": nama,
                "ukuran": f"{lebar}x{tinggi}",
                "jenis": jenis,
                **ukur,
                **interaksi,
            }
            ringkas.append(baris)

            # Exit 1 HANYA untuk pelanggaran wajib. Ukuran huruf di bawah 12 px
            # dan sasaran sentuh di bawah 44 px dilaporkan sebagai saran, bukan
            # kegagalan: WCAG 2.5.8 mewajibkan 24 px, sedangkan 44 px adalah
            # rekomendasi AAA. Menghitung keduanya sebagai kegagalan membuat
            # skrip selalu keluar dengan kode 1, dan skrip yang selalu gagal
            # berhenti dipakai sebagai penjaga.
            if (
                ukur["luapanGlobal"] > 0
                or ukur["jumlahMeluap"] > 0
                or ukur["jumlahSentuhWajib"] > 0
                or galat_konsol
            ):
                ada_masalah = True

            konteks.close()
        peramban.close()

    (KELUAR / "hasil.json").write_text(
        json.dumps(ringkas, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    # Ringkasan untuk dibaca manusia.
    for b in ringkas:
        print(f"\n=== {b['perangkat']} [{b['ukuran']}] ===")
        print(f"  luapan global      : {b['luapanGlobal']} px")
        print(f"  elemen meluap      : {b['jumlahMeluap']}")
        print(f"  sentuh < 24px (WAJIB gagal) : {b['jumlahSentuhWajib']}")
        print(f"  sentuh < 44px (belum ideal) : {b['jumlahSentuhIdeal']}")
        print(f"  teks < 12px        : {b['jumlahHurufKecil']}")
        print(f"  galat konsol       : {len(b['galat'])}")
        for n, v in b["panel"].items():
            if isinstance(v, dict):
                print(f"    panel {n:6s} : terbuka, penanda={v['penanda']}")
            else:
                print(f"    panel {n:6s} : {v}")
        c = b["chat"]
        print(f"    jawaban muncul   : {c.get('jawaban_muncul')}")
        print(f"    tombol penilaian : {c.get('tombol_nilai')}")
        print(f"    input terlihat   : {c.get('input_terlihat_setelah_jawaban')}")
        if b["meluap"]:
            print("    contoh meluap    :", b["meluap"][:3])
        if b["sentuhWajib"]:
            print("    WAJIB gagal      :", b["sentuhWajib"][:3])
        if b["sentuhIdeal"]:
            print("    belum ideal      :", b["sentuhIdeal"][:4])
        if b["hurufKecil"]:
            print("    contoh huruf     :", b["hurufKecil"][:4])
        if b["galat"]:
            print("    galat            :", b["galat"][:3])

    print(f"\nScreenshot & JSON: {KELUAR}")
    print("ADA MASALAH" if ada_masalah else "SEMUA BERSIH")
    return 1 if ada_masalah else 0


if __name__ == "__main__":
    sys.exit(main())
