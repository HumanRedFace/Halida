/**
 * Lapisan domain — profil institusi Pengadilan Negeri Balikpapan Kelas IA.
 *
 * Isinya data, bukan tampilan: teks profil, lingkup kewenangan, daftar
 * sertifikasi, dan kontak resmi. Dipisahkan dari komponen karena tiga alasan:
 *
 *   1. Teks institusi diubah oleh petugas, bukan oleh pengembang tata letak.
 *      Menaruhnya di dalam JSX membuat setiap penyuntingan kalimat berisiko
 *      merusak markup.
 *   2. Kontak (alamat, jam layanan) dipakai DUA tempat — panel Dashboard dan
 *      footer global. Bila ditulis dua kali, cepat atau lambat keduanya berbeda
 *      dan pengunjung menerima dua versi alamat dari satu situs.
 *   3. Berkas ini murni: tanpa React, tanpa DOM, sehingga bisa diuji dan dibaca
 *      ulang tanpa alat khusus.
 *
 * SUMBER TEKS DAN GAMBAR
 *   Teks profil, lingkup tugas, alamat, nomor telepon/faksimile, jam layanan,
 *   dan surel diambil dari `data/DATA.docx` yang diserahkan pengadilan. Berkas
 *   sertifikasi berasal dari folder gambar yang sama (word/media), lalu
 *   dikonversi ke WebP tanpa diubah isinya.
 *
 *   Angka tahun dan nomor sertifikat pada `SERTIFIKASI` dibaca dari dokumen
 *   aslinya (bukan ditebak dari nama berkas). Bila kelak ada sertifikat baru,
 *   tambahkan satu butir — komponen galeri menyesuaikan sendiri.
 */

/** Identitas singkat yang tampil di kepala panel Dashboard. */
export const PROFIL = {
  nama: "Pengadilan Negeri Balikpapan",
  jenis: "Pengadilan Negeri",
  kelas: "Kelas 1A",
  wilayah: "Kota Balikpapan",
  provinsi: "Kalimantan Timur",
  zona: "WITA",
  yurisdiksi: "Mahkamah Agung Republik Indonesia",
  ringkas:
    "Pengadilan Negeri (PN) adalah lembaga peradilan di lingkungan Peradilan Umum yang berkedudukan di ibu kota kabupaten atau kota, yang bertugas dan berwenang memeriksa, memutus, dan menyelesaikan perkara pidana dan perkara perdata pada tingkat pertama.",
  peran:
    "Sebagai ujung tombak kekuasaan kehakiman di bawah naungan Mahkamah Agung Republik Indonesia, Pengadilan Negeri menjadi tempat pertama bagi masyarakat pencari keadilan untuk menyelesaikan sengketa hukum umum.",
  kedudukan:
    "Pengadilan Negeri Balikpapan Kelas IA adalah lembaga peradilan umum tingkat pertama yang berkedudukan di Kota Balikpapan, Kalimantan Timur, dan berada di bawah yurisdiksi Mahkamah Agung Republik Indonesia.",
} as const;

/**
 * Satu kalimat identitas untuk hero.
 *
 * Disimpan utuh di sini, bukan dirakit dari potongan di dalam JSX. Versi rakitan
 * sebelumnya menempelkan variabel tepat setelah koma, sehingga JSX membuang spasi
 * dan kalimatnya tercetak "Balikpapan,Kalimantan" tanpa jeda.
 */
export const DESKRIPSI_SINGKAT =
  "Lembaga peradilan umum tingkat pertama untuk wilayah hukum Kota Balikpapan, Kalimantan Timur — di bawah yurisdiksi Mahkamah Agung Republik Indonesia.";

/** Satu butir lingkup tugas; `kode` dipakai sebagai kunci animasi dan ikon. */
export interface LingkupTugas {
  readonly kode: "perdata" | "pidana" | "layanan";
  readonly judul: string;
  readonly isi: string;
  readonly rincian: readonly string[];
}

export const LINGKUP_INTRO =
  "Sebagai pengadilan kelas IA, instansi ini menangani berbagai perkara di wilayah hukum Kota Balikpapan, meliputi:";

export const LINGKUP_TUGAS: readonly LingkupTugas[] = [
  {
    kode: "perdata",
    judul: "Perkara Perdata",
    isi: "Gugatan perdata umum, permohonan perdata, serta perkara yang terintegrasi dengan sistem e-Court.",
    rincian: [
      "Wanprestasi dan perbuatan melawan hukum",
      "Sengketa pertanahan dan sanksi perdata",
      "Permohonan perdata (voluntair) melalui PTSP",
    ],
  },
  {
    kode: "pidana",
    judul: "Perkara Pidana",
    isi: "Pemeriksaan dan persidangan perkara pidana yang dilimpahkan oleh kejaksaan.",
    rincian: [
      "Pidana biasa dan pidana cepat",
      "Perkara pidana anak",
      "Tindak pidana tertentu sesuai kewenangan",
    ],
  },
  {
    kode: "layanan",
    judul: "Pelayanan Hukum Lainnya",
    isi: "Layanan administrasi mandiri dan fasilitas berperkara bagi masyarakat.",
    rincian: [
      "Surat keterangan elektronik (e-Raterang)",
      "Pos Bantuan Hukum (Posbakum)",
      "Berperkara cuma-cuma (Prodeo)",
    ],
  },
];

/** Satu piagam/sertifikat yang dipajang di panel Dashboard. */
export interface Sertifikat {
  readonly id: string;
  readonly judul: string;
  readonly penerbit: string;
  readonly tahun: string;
  readonly ringkas: string;
  /** Nama berkas tanpa ekstensi, di dalam `public/sertifikasi/`. */
  readonly berkas: string;
  readonly lebar: number;
  readonly tinggi: number;
}

/**
 * Urutan daftar: dari yang paling baru ke yang paling lama.
 *
 * `lebar`/`tinggi` ditulis eksplisit karena dipakai `next/image` untuk
 * menyiapkan ruang sebelum gambar terunduh — tanpa angka ini tata letak galeri
 * melompat saat gambar selesai dimuat.
 */
export const SERTIFIKASI: readonly Sertifikat[] = [
  {
    id: "maklumat-pelayanan",
    judul: "Maklumat Pelayanan",
    penerbit: "Pengadilan Negeri Balikpapan",
    tahun: "2026",
    ringkas:
      "Pernyataan sanggup menyelenggarakan pelayanan sesuai standar dan siap menerima sanksi bila tidak menepati janji.",
    berkas: "maklumat-pelayanan",
    lebar: 746,
    tinggi: 548,
  },
  {
    id: "maklumat-ppid",
    judul: "Maklumat Layanan Informasi Publik",
    penerbit: "PPID Pengadilan Negeri Balikpapan",
    tahun: "2026",
    ringkas:
      "Komitmen pelayanan informasi publik yang cepat, tepat waktu, sederhana, dan sesuai ketentuan.",
    berkas: "maklumat-ppid",
    lebar: 750,
    tinggi: 554,
  },
  {
    id: "anugerah-mahkamah-agung-2024",
    judul: "Anugerah Mahkamah Agung RI 2024",
    penerbit: "Mahkamah Agung Republik Indonesia",
    tahun: "2024",
    ringkas:
      "Peringkat III pengadilan terbaik dalam pelaksanaan peradilan elektronik, kategori beban perkara 1.001–2.000.",
    berkas: "anugerah-mahkamah-agung-2024",
    lebar: 668,
    tinggi: 960,
  },
  {
    id: "keterbukaan-informasi-2023",
    judul: "Anugerah Keterbukaan Informasi Publik",
    penerbit: "Komisi Informasi Provinsi Kalimantan Timur",
    tahun: "2023",
    ringkas:
      "Klasifikasi “Menuju Informatif” untuk keterbukaan informasi publik tingkat kabupaten dan kota se-Kalimantan Timur.",
    berkas: "keterbukaan-informasi-kaltim-2023",
    lebar: 724,
    tinggi: 536,
  },
  {
    id: "ikpa-kppn-2023",
    judul: "Piagam Penghargaan IKPA",
    penerbit: "KPPN Balikpapan — Kementerian Keuangan RI",
    tahun: "2023",
    ringkas:
      "Indikator Kinerja Pelaksanaan Anggaran Semester I 2023 dengan predikat Sangat Baik (skor ≥ 95).",
    berkas: "ikpa-kppn-2023",
    lebar: 760,
    tinggi: 514,
  },
  {
    id: "akreditasi-mutu-a",
    judul: "Akreditasi Penjaminan Mutu Badan Peradilan Umum",
    penerbit: "Direktorat Jenderal Badan Peradilan Umum",
    tahun: "2021",
    ringkas:
      "Kualifikasi A (excellent) atas penilaian akreditasi penjaminan mutu, dengan peninjauan setiap tahun.",
    berkas: "akreditasi-mutu-a",
    lebar: 628,
    tinggi: 874,
  },
  {
    id: "ptsp-2021",
    judul: "Lomba Pelayanan Terpadu Satu Pintu 2021",
    penerbit: "Direktorat Jenderal Badan Peradilan Umum",
    tahun: "2021",
    ringkas:
      "Finalis kategori terbaik Pengadilan Negeri Kelas I A pada lomba layanan terpadu satu pintu.",
    berkas: "ptsp-2021-finalis",
    lebar: 674,
    tinggi: 1022,
  },
  {
    id: "disabilitas-dinsos-2021",
    judul: "Instansi Ramah Penyandang Disabilitas",
    penerbit: "Dinas Sosial Kota Balikpapan",
    tahun: "2021",
    ringkas:
      "Pengakuan sebagai instansi pelayanan publik ramah penyandang disabilitas di Kota Balikpapan.",
    berkas: "disabilitas-dinsos-2021",
    lebar: 754,
    tinggi: 534,
  },
  {
    id: "disabilitas-slb-2021",
    judul: "Instansi Ramah Penyandang Disabilitas",
    penerbit: "SLB Negeri Balikpapan",
    tahun: "2021",
    ringkas:
      "Piagam dari sekolah luar biasa negeri atas layanan publik yang ramah penyandang disabilitas.",
    berkas: "disabilitas-slb-2021",
    lebar: 742,
    tinggi: 516,
  },
];

/** Hari layanan; `istirahat` null berarti tanpa jeda siang. */
export interface JamLayanan {
  readonly hari: string;
  readonly buka: string;
  readonly istirahat: string;
}

export const JAM_LAYANAN: readonly JamLayanan[] = [
  { hari: "Senin – Kamis", buka: "08.30 – 16.00 WITA", istirahat: "12.00 – 13.00 WITA" },
  { hari: "Jumat", buka: "08.00 – 16.00 WITA", istirahat: "11.30 – 13.00 WITA" },
];

/**
 * Kontak resmi.
 *
 * `koordinat` adalah titik tengah bangunan menurut OpenStreetMap, bukan titik
 * kamera pada EXIF foto. Untuk navigasi, titik bangunan lebih tepat: pengemudi
 * diarahkan ke pintu, bukan ke tempat pemotret berdiri.
 */
export const KONTAK = {
  alamat: "Jl. Jenderal Sudirman No. 788",
  kelurahan: "Gn. Bahagia, Kecamatan Balikpapan Selatan",
  kota: "Kota Balikpapan, Kalimantan Timur 76114",
  telepon: "(0542) 762767",
  faksimile: "(0542) 761661",
  email: "pn.balikpapan@yahoo.co.id",
  koordinat: "-1.2757793,116.8653521",
} as const;

/** Tautan telepon dalam bentuk yang dapat ditekan dari ponsel. */
export const TAUTAN_TELEPON = `tel:+62542762767`;

/**
 * Tautan rute Google Maps.
 *
 * Dibangun di sini, bukan di komponen, supaya footer dan panel Dashboard tidak
 * pernah mengarahkan pengunjung ke dua titik berbeda.
 */
export const TAUTAN_RUTE =
  `https://www.google.com/maps/dir/?api=1&destination=${KONTAK.koordinat}`;

export const TAUTAN_PETA =
  `https://www.google.com/maps/search/?api=1&query=${KONTAK.koordinat}`;
