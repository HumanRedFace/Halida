/**
 * Presentasi — pemantik manual Swarm Rebuild.
 *
 * APA YANG DIPASANG DI SINI
 *   Bukan animasinya. Mesin animasinya adalah karya pihak ketiga yang disalin
 *   apa adanya ke `vendor/swarm-rebuild/swarm.js` dan disajikan lewat
 *   `/api/swarm` dengan pemeriksaan SHA-256. Berkas ini hanya menyediakan
 *   tombol untuk memutarnya lagi, karena di repo asal animasi itu dipicu oleh
 *   klik ikon ekstensi Chrome — tidak ada tombol di dalam halaman.
 *
 * KENAPA TOMBOL INI MASIH ADA
 *   Animasi sudah berjalan otomatis saat dashboard pertama dibuka. Tombol ini
 *   untuk memutarnya ULANG tanpa memuat ulang halaman — animasinya selesai
 *   dalam hitungan detik, dan pengunjung sering ingin melihatnya sekali lagi.
 *
 * KENAPA PEMUATAN SKRIP ADA DI `infrastructure`
 *   Dua pemantik (otomatis dan tombol ini) memakai satu promise bersama di
 *   sana. Bila masing-masing menyisipkan `<script>` sendiri, mesin berjalan
 *   dua kali dan snapshot saling menimpa.
 */

"use client";

import { useCallback, useRef, useState } from "react";

import { muatMesinSwarm, mesinSwarm } from "@/infrastructure/mesin-swarm";

type Keadaan = "diam" | "memuat" | "jalan" | "gagal";

export function SwarmRebuild() {
  const [keadaan, setKeadaan] = useState<Keadaan>("diam");
  const sedangBertindak = useRef(false);

  const jalankan = useCallback(async () => {
    // Cegah klik ganda saat skrip masih diunduh.
    if (sedangBertindak.current) return;
    sedangBertindak.current = true;
    setKeadaan("memuat");

    try {
      await muatMesinSwarm();
      // Skrip menjalankan dirinya sendiri saat termuat. Bila sudah pernah
      // termuat (animasi otomatis tadi), mesin masih terpasang dan
      // `swarm.js` melakukan toggle: klik kedua justru mematikannya. Untuk
      // memutar ulang dengan benar, hentikan dulu lalu jalankan bersih.
      const mesin = mesinSwarm();
      if (mesin && mesin.app) {
        mesin.stop(true);
        mesin.start();
      }
      setKeadaan(mesin ? "jalan" : "gagal");
    } catch {
      setKeadaan("gagal");
    } finally {
      sedangBertindak.current = false;
    }
  }, []);

  const label =
    keadaan === "memuat" ? "Memuat…" : keadaan === "gagal" ? "Coba lagi" : "Swarm Rebuild";

  return (
    <button
      type="button"
      onClick={() => void jalankan()}
      disabled={keadaan === "memuat"}
      className="group inline-flex items-center gap-1.5 rounded-full border border-line-subtle bg-surface-2/60 px-2.5 py-1.5 text-[10.5px] font-medium text-text-tertiary transition-colors hover:border-gold-400/40 hover:text-gold-300 disabled:opacity-60"
      title="Putar ulang animasi pembangunan ulang halaman oleh kawanan kursor"
    >
      <svg
        viewBox="0 0 16 16"
        className="h-3 w-3"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.6"
        strokeLinecap="round"
        strokeLinejoin="round"
        aria-hidden
      >
        <path d="M3 2.5l8.5 5.5L7 9.5 5.5 13 3 2.5z" />
      </svg>
      <span className="hidden sm:inline">{label}</span>
    </button>
  );
}
