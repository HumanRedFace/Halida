import { PHASE_PRODUCTION_BUILD } from "next/constants";
import type { NextConfig } from "next";

/**
 * Konfigurasi Next.js SIPERDATA.
 *
 * KENAPA BERBENTUK FUNGSI, BUKAN OBJEK
 *   Satu-satunya alasan ada di sini adalah `outputFileTracingIncludes`, dan
 *   opsi itu hanya berguna saat build produksi. Fase build dipakai sebagai
 *   syarat supaya peringatan yang tidak relevan tidak muncul saat `next dev`.
 */
export default function konfigurasi(fase: string): NextConfig {
  const konfigurasiDasar: NextConfig = {
    reactStrictMode: true,
    // Devtools overlay Next.js 16 dapat memicu error segment-explorer pada
    // halaman dengan komponen klien berat. Dimatikan agar dev stabil.
    devIndicators: false,
    env: {
      NEXT_PUBLIC_API_BASE_URL: process.env.NEXT_PUBLIC_API_BASE_URL ?? "http://127.0.0.1:8010",
    },

    /**
     * Berkas pihak ketiga untuk animasi Swarm Rebuild.
     *
     * KENAPA DI `vendor/`, BUKAN `public/`
     *   Berkas di `public/` disajikan apa adanya tanpa pemeriksaan. Skrip ini
     *   adalah karya pihak ketiga tanpa lisensi, jadi ia TIDAK boleh bisa
     *   dimuat sembarangan dari URL tetap. Rutenya (`src/app/api/swarm`)
     *   memeriksa SHA-256 isi berkas setiap kali menyajikannya, dan hanya
     *   meloloskan isi yang persis sama dengan yang ditinjau.
     *
     * KENAPA `outputFileTracingIncludes` PERLU
     *   Berkas ini dibaca lewat `fs` saat runtime, bukan diimpor, sehingga
     *   Next tidak tahu ia dibutuhkan. Pada build `standalone`, folder
     *   `vendor/` akan tertinggal dan rute mengembalikan 404. Baris di bawah
     *   memaksa berkas itu ikut ke dalam keluaran build.
     */
    outputFileTracingIncludes: {
      "/api/swarm": ["./vendor/swarm-rebuild/swarm.js"],
    },
  };

  if (fase === PHASE_PRODUCTION_BUILD) {
    // Tempat penanda build khusus produksi bila nanti diperlukan.
  }

  return konfigurasiDasar;
}
