/**
 * Presentasi — panel Dashboard, halaman awal aplikasi.
 *
 * KENAPA PANEL INI GULIR PANJANG SEDANGKAN PANEL LAIN TIDAK
 *   Panjang isi tidak dipaksakan seragam. Panel Dashboard adalah halaman profil:
 *   isinya dibaca berurutan (identitas → biodata → kewenangan → bukti), dan
 *   memaksanya muat satu layar akan memotong separuh cerita. Gulirnya sudah
 *   terjadi DI DALAM panel (`overflow-y-auto` milik `Panel` di page.tsx),
 *   sehingga navigasi atas tidak pernah ikut bergeser dan tinggi halaman tetap
 *   satu layar. Panel Konsultasi tetap dikunci penuh karena ia ruang kerja.
 *
 * KENAPA URUTANNYA BEGINI
 *   Sertifikasi diletakkan SETELAH biodata dan kewenangan, bukan sebelum. Piagam
 *   baru bermakna bagi pembaca yang sudah tahu instansi ini mengerjakan apa;
 *   menaruhnya paling atas membuat halaman terbaca sebagai pameran penghargaan.
 *
 * KENAPA TIDAK ADA KARTU ALAMAT KHUSUS DI SINI
 *   Alamat, telepon, dan jam layanan sudah dimuat footer global yang menutup
 *   panel ini. Menambah kartu kontak tepat di atasnya berarti dua blok berisi
 *   enam baris yang sama, bersebelahan, dan pembaca harus memeriksa keduanya
 *   untuk memastikan tidak ada yang berbeda.
 */

"use client";

import type { PanelNavigation } from "@/application/use-panel-navigation";
import { DashboardGedung } from "@/presentation/components/dashboard-gedung";
import { DashboardHero } from "@/presentation/components/dashboard-hero";
import { DashboardProfil } from "@/presentation/components/dashboard-profil";
import { DashboardSertifikasi } from "@/presentation/components/dashboard-sertifikasi";
import { SiteFooter } from "@/presentation/components/site-footer";

interface DashboardPanelProps {
  readonly navigation: PanelNavigation;
}

export function DashboardPanel({ navigation }: DashboardPanelProps) {
  return (
    <div className="w-full pb-1">
      <div className="mx-auto w-full max-w-6xl space-y-8 px-0 pb-2 pt-1 sm:space-y-10">
        <DashboardHero navigation={navigation} />
        <DashboardProfil />
        <DashboardGedung />
        <DashboardSertifikasi />
      </div>
      <SiteFooter navigation={navigation} />
    </div>
  );
}
