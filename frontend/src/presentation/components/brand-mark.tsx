/**
 * Presentasi — merek SIPERDATA di navigasi.
 *
 * Memakai wordmark asli dari logo/ tanpa diubah warna dan tanpa pelat latar.
 *
 * Latar belakang keputusan ini bukan selera: wordmark sudah membawa bevel dan
 * bayangan terang pada huruf navy-nya, sehingga pada latar gelap #0b1024 logo
 * tetap terbaca tanpa bantuan apa pun. Percobaan menambahkan pelat putih justru
 * membuat kotaknya lebih dulu tertangkap mata daripada mereknya — terlihat
 * seperti tempelan. Percobaan lain, memetakan huruf navy menjadi putih, ikut
 * memutihkan panel "FAQ Pendampingan Peradilan" sehingga teks putih di dalamnya
 * hilang. Jadi logo dibiarkan utuh; yang diperbaiki adalah ukuran dan
 * pemotongan kanvasnya.
 *
 * Tinggi 52px dipilih dari perbandingan langsung pada navigasi 80px: di bawah
 * 40px keterangan kecil di dalam logo tidak terbaca, dan di atas 60px logo
 * mulai mendominasi bilah. Tinggi ini menyisakan 14px atas-bawah sehingga
 * logo sejajar optis dengan tombol dan tautan di sebelahnya.
 *
 * KENAPA DUA BENTUK?
 *   Wordmark berasio 3,1:1. Pada 390px ia memakan 130px dari 358px yang
 *   tersedia, sementara lima menu dan tombol tema butuh sisanya — hasil
 *   pengukuran (docs/audit_nav_width.py) menunjukkan menu terakhir terpotong.
 *   Karena menu tidak boleh dikorbankan (itu jalan utama pengguna), di layar
 *   sempit merek ditampilkan sebagai LAMBANG persegi 32px yang tetap dikenali
 *   sebagai ikon SIPERDATA, dan wordmark penuh muncul mulai 640px. Lambang itu
 *   diambil dari ikon aplikasi yang sudah ada, bukan digambar ulang, agar
 *   tidak ada dua versi merek yang berbeda di satu produk.
 */

"use client";

import Image from "next/image";

export function BrandMark() {
  return (
    <>
      {/* Ponsel: lambang persegi. Teks di dalam lambang tidak terbaca pada
          32px, tetapi bentuk dan warnanya masih menandai merek — sama seperti
          favicon. `sizes` dinyatakan agar peramban tidak mengunduh berkas
          besar untuk kotak sekecil ini. */}
      <Image
        src="/logo-mark.png"
        alt="SIPERDATA — FAQ Pendampingan Peradilan"
        width={160}
        height={160}
        priority
        sizes="32px"
        className="h-8 w-8 rounded-lg sm:hidden"
      />

      {/* Layar lebar: wordmark penuh. Lebar render 52 × 2160/697 ≈ 161px. */}
      <Image
        src="/logo-wordmark.png"
        alt="SIPERDATA — FAQ Pendampingan Peradilan"
        width={2160}
        height={697}
        priority
        sizes="161px"
        className="hidden h-[52px] sm:block"
        style={{ width: "auto" }}
      />
    </>
  );
}
