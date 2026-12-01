"""Buktikan halaman tetap berisi saat JavaScript diblokir sepenuhnya.

MENGAPA PENGUJIAN INI ADA
    Keluhan aslinya: "kalau koneksi jelek, halamannya kosong". Dulu 36 elemen
    dikirim dengan opacity:0 sehingga tampilan awal hanya latar belakang kosong
    sampai React hidup. Skrip ini mematikan JavaScript — keadaan terburuk yang
    mungkin terjadi — lalu memeriksa apakah isi utama masih terbaca.

MENGAPA BERKAS INI DITULIS ULANG
    Versi sebelumnya mewajibkan teks dari tata letak LAMA: satu halaman gulir
    panjang dengan judul "Pendampingan awal, bukan pengganti pendamping hukum",
    tombol "Ajukan Pertanyaan", dan label "BASIS PENGETAHUAN". Antarmuka sudah
    berubah menjadi lima panel dengan navigasi hash, sehingga teks itu memang
    tidak ada lagi — dan audit melaporkan lima kegagalan palsu setiap kali
    dijalankan. Audit yang selalu merah akan diabaikan orang, dan itu lebih
    berbahaya daripada tidak punya audit.

YANG DIUKUR SEKARANG, DAN BATASNYA
    Tanpa JavaScript hanya panel pertama yang dapat dirender: panel lain
    memakai `hidden` karena perpindahan panel diatur JavaScript (hash route).
    Karena itu yang diuji adalah hal yang memang MASUK AKAL dituntut:

      1. isi panel pertama benar-benar terbaca (judul, penjelasan, contoh,
         disclaimer) — bukan halaman kosong;
      2. tidak ada elemen bertekst yang dibuat transparan;
      3. panel tersembunyi TIDAK diwajibkan, tetapi dicatat jumlahnya supaya
         keterbatasan ini jujur dan tidak menyamar sebagai kelulusan penuh.

    Kemampuan berpindah panel tanpa JavaScript memang tidak ada, dan skrip ini
    TIDAK mengklaim sebaliknya.

    /Users/mvmho11/miniconda3/bin/python3 docs/verify_no_js_render.py
"""

import sys

from playwright.sync_api import sync_playwright

URL = "http://localhost:3000"

# Teks yang wajib terbaca tanpa JavaScript sama sekali, seluruhnya berasal dari
# panel pertama ("Tanya") pada tata letak lima panel.
#
# "18 topik pendampingan aktif" sengaja TIDAK diwajibkan: jumlah topik berasal
# dari API, jadi tanpa JS badge menampilkan "Menyiapkan layanan...". Itu perilaku
# yang benar — lebih jujur daripada menanam angka yang bisa basi ke dalam HTML.
REQUIRED = [
    "Sofie",  # judul panel
    "Asisten pendamping SIPERDATA",  # penjelasan singkat
    "Tuliskan pertanyaan Anda",  # ajakan menulis
    "Apa syarat mengajukan gugatan perdata?",  # contoh pertanyaan
    "bukan nasihat hukum resmi",  # disclaimer yang wajib selalu tampil
]

# Navigasi utama harus tetap ada sebagai penanda halaman yang utuh.
NAV = ["Tanya", "Topik", "Cara", "Metrik", "Info"]


def main() -> int:
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        context = browser.new_context(
            viewport={"width": 390, "height": 844},
            java_script_enabled=False,  # inti pengujian
        )
        page = context.new_page()
        page.goto(URL, wait_until="load")

        body_text = page.inner_text("body")
        failures = 0

        print("— isi panel pertama —")
        for phrase in REQUIRED:
            found = phrase in body_text
            failures += 0 if found else 1
            print(f"{'OK   ' if found else 'GAGAL'} teks {phrase!r}")

        print("\n— navigasi —")
        for phrase in NAV:
            found = phrase in body_text
            failures += 0 if found else 1
            print(f"{'OK   ' if found else 'GAGAL'} menu {phrase!r}")

        # Teks yang ada di DOM tetapi transparan tetap tidak terlihat oleh
        # pengguna, jadi tidak dihitung sebagai berhasil dirender.
        transparent = page.evaluate(
            """() => {
                const bad = [];
                for (const el of document.querySelectorAll('h1,h2,h3,p,a,button')) {
                    if (!el.textContent.trim()) continue;
                    // display:none / visibility:hidden dipakai untuk menyembunyikan
                    // panel lain. Itu benar dan bukan cacat, jadi tidak dihitung.
                    let visibleBox = false;
                    let opacity = 1;
                    let node = el;
                    while (node && node !== document.documentElement) {
                        const cs = getComputedStyle(node);
                        if (cs.display === 'none' || cs.visibility === 'hidden') {
                            visibleBox = false;
                            break;
                        }
                        if (cs.display !== 'none') visibleBox = true;
                        // parseFloat('0') mengevaluasi ke 0, dan `0 || 1` menjadi 1.
                        // Bug itu membuat elemen beropasitas NOL dianggap sepenuhnya
                        // terlihat — tepat kasus terburuk yang hendak dicari.
                        const op = cs.opacity === '' ? 1 : Number(cs.opacity);
                        opacity *= Number.isFinite(op) ? op : 1;
                        node = node.parentElement;
                    }
                    if (visibleBox && opacity < 0.9) {
                        bad.push(el.textContent.trim().slice(0, 40) + ' [op=' + opacity.toFixed(2) + ']');
                    }
                }
                return bad;
            }"""
        )

        # Diukur pada t=0, sebelum animasi CSS sempat berjalan. Panel yang tampil
        # tidak boleh transparan pada keadaan awal: di perangkat lambat, itulah
        # yang dilihat pengguna sebagai "halaman kosong".
        op_awal = page.evaluate(
            """() => {
                const e = [...document.querySelectorAll('[class*=panel-masuk]')]
                    .find(x => getComputedStyle(x).display !== 'none');
                return e ? Number(getComputedStyle(e).opacity) : null;
            }"""
        )
        print("\n— keadaan awal (t=0, sebelum animasi) —")
        if op_awal is None:
            failures += 1
            print("GAGAL tidak ada panel yang tampil")
        elif op_awal < 0.99:
            failures += 1
            print(f"GAGAL panel tampil tetapi transparan saat awal (opacity={op_awal})")
        else:
            print(f"OK    panel tampil terbaca seketika (opacity={op_awal})")

        print("\n— keterbacaan —")
        if transparent:
            failures += len(transparent)
            print(f"GAGAL {len(transparent)} elemen bertekst tak terlihat:")
            for item in transparent[:12]:
                print(f"       {item}")
        else:
            print("OK    tidak ada elemen bertekst yang transparan atau tersembunyi")

        # Dicatat, bukan digagalkan: tanpa JS perpindahan panel memang mustahil.
        jumlah_panel = page.evaluate(
            "() => document.querySelectorAll('[class*=panel-masuk]').length"
        )
        panel_tampil = page.evaluate(
            """() => [...document.querySelectorAll('[class*=panel-masuk]')]
                    .filter(e => getComputedStyle(e).display !== 'none').length"""
        )
        print(
            f"\nCATATAN tanpa JavaScript: {panel_tampil} dari {jumlah_panel} panel "
            "terbaca; perpindahan panel memerlukan JavaScript (hash route)."
        )

        page.screenshot(path="docs/screenshots/30-tanpa-javascript.png", full_page=False)
        print("Bukti visual: docs/screenshots/30-tanpa-javascript.png")

        context.close()
        browser.close()

    print("\nSemua lolos." if failures == 0 else f"\n{failures} pemeriksaan gagal.")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
