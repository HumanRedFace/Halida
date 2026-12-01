/**
 * Presentasi — galeri sertifikasi & piagam pengadilan.
 *
 * KENAPA GAMBAR DAPAT DIBESARKAN
 *   Piagam ini berisi teks resmi (nomor sertifikat, nama pejabat, predikat).
 *   Pada kartu 300 px teks itu tidak terbaca, sehingga piagam hanya berfungsi
 *   sebagai hiasan. Klik membuka tampilan penuh: barulah dokumennya benar-benar
 *   dapat diperiksa pengunjung.
 *
 * KENAPA TINGGI KARTU SERAGAM
 *   Sembilan berkas ini berbeda rasio (dari 760×514 sampai 674×1022). Bila
 *   tingginya mengikuti gambar, galeri menjadi bergerigi dan baris sulit
 *   dipindai. Bingkai `aspect-[4/3]` + `object-contain` menyeragamkan kartu
 *   tanpa memotong satu piksel pun dari piagamnya — latar gelap mengisi sisi
 *   kosong, dan itu justru membuat kertas putihnya menonjol.
 *
 * KENAPA DIALOG DIPINDAH KE KOMPONEN SENDIRI
 *   Versi sebelumnya menaruh dialog di dalam <section> ini dan hasilnya bug:
 *   `position: fixed` terkurung oleh `transform` milik pembungkus animasi kartu,
 *   sehingga dialog ikut tergulir bersama halaman dan menabrak header. Dialog
 *   sekarang punya berkas sendiri, dirender lewat portal ke <body>. Berkas ini
 *   kembali hanya mengurus satu hal: galeri dan state dokumen yang terbuka.
 */

"use client";

import Image from "next/image";
import { useCallback, useRef, useState } from "react";

import { SERTIFIKASI, type Sertifikat } from "@/domain/profil-pengadilan";
import { DialogSertifikat } from "@/presentation/components/dialog-sertifikat";
import { Reveal } from "@/presentation/components/reveal";

interface DashboardSertifikasiProps {
  readonly items?: readonly Sertifikat[];
}

export function DashboardSertifikasi({ items = SERTIFIKASI }: DashboardSertifikasiProps) {
  const [terbuka, setTerbuka] = useState<number | null>(null);
  const pemicuRef = useRef<HTMLButtonElement | null>(null);

  const tutup = useCallback(() => {
    setTerbuka(null);
    // Fokus dikembalikan ke kartu yang membuka dialog. Tanpa ini, pengguna
    // keyboard kembali ke awal halaman dan kehilangan posisinya.
    pemicuRef.current?.focus();
  }, []);

  const geser = useCallback(
    (arah: 1 | -1) => {
      setTerbuka((kini) => (kini === null ? kini : (kini + arah + items.length) % items.length));
    },
    [items.length],
  );

  const aktif = terbuka === null ? null : items[terbuka];

  return (
    <section aria-labelledby="judul-sertifikasi" className="relative">
      <Reveal>
        <div className="flex flex-wrap items-end justify-between gap-x-5 gap-y-2">
          <div>
            <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.22em] text-gold-400/85">
              Sertifikasi &amp; penghargaan
            </p>
            <h2
              id="judul-sertifikasi"
              className="judul-patah mt-2.5 text-[1.25rem] font-semibold leading-tight tracking-tight text-text-primary sm:text-[1.45rem]"
            >
              Pengakuan atas kinerja dan keterbukaan layanan
            </h2>
            <p className="mt-2 max-w-2xl text-[12.5px] leading-relaxed text-text-secondary">
              {items.length} piagam dari Mahkamah Agung, kementerian, pemerintah daerah, dan
              lembaga independen. Klik untuk membaca dokumen ukuran penuh.
            </p>
          </div>
          <span className="hairline hidden w-32 lg:block" />
        </div>
      </Reveal>

      <div className="mt-5 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {items.map((butir, index) => (
          <Reveal key={butir.id} delay={0.03 * (index % 3)}>
            <button
              type="button"
              onClick={(event) => {
                pemicuRef.current = event.currentTarget;
                setTerbuka(index);
              }}
              className="card-hover group relative block h-full w-full overflow-hidden rounded-[var(--radius-card)] border border-line-subtle bg-surface-2/50 text-left"
              aria-label={`Buka ${butir.judul} dari ${butir.penerbit}, ${butir.tahun}`}
            >
              <div className="relative aspect-[4/3] w-full overflow-hidden bg-surface-base/80">
                <Image
                  src={`/sertifikasi/${butir.berkas}.webp`}
                  alt={`${butir.judul} — ${butir.penerbit} (${butir.tahun})`}
                  width={butir.lebar}
                  height={butir.tinggi}
                  sizes="(max-width: 640px) 92vw, (max-width: 1024px) 46vw, 300px"
                  className="h-full w-full object-contain p-2.5 transition-transform duration-500 group-hover:scale-[1.035]"
                  loading="lazy"
                />
                {/* Garis pindai emas: isyarat halus bahwa kartu ini dapat diperiksa. */}
                <span
                  aria-hidden
                  className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-gold-400/0 to-transparent transition-colors duration-300 group-hover:via-gold-400/80"
                />
                <span className="absolute right-2 top-2 rounded-md border border-gold-400/35 bg-surface-base/80 px-1.5 py-0.5 font-mono text-[9.5px] font-semibold tracking-wider text-gold-300 backdrop-blur-sm">
                  {butir.tahun}
                </span>
              </div>

              <div className="border-t border-line-subtle p-4">
                <h3 className="line-clamp-2 text-[12.5px] font-semibold leading-snug text-text-primary">
                  {butir.judul}
                </h3>
                <p className="mt-1 line-clamp-1 text-[11px] text-text-tertiary">{butir.penerbit}</p>
                <p className="mt-2 line-clamp-2 text-[11.5px] leading-relaxed text-text-secondary">
                  {butir.ringkas}
                </p>
                <span className="mt-2.5 inline-flex items-center gap-1.5 text-[10.5px] font-medium text-gold-400/0 transition-colors duration-300 group-hover:text-gold-400">
                  Perbesar dokumen
                  <svg viewBox="0 0 16 16" className="h-3 w-3" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                    <path d="M3 8h10M9 4l4 4-4 4" />
                  </svg>
                </span>
              </div>
            </button>
          </Reveal>
        ))}
      </div>

      {aktif ? (
        <DialogSertifikat
          dokumen={aktif}
          indeks={terbuka ?? 0}
          total={items.length}
          onTutup={tutup}
          onGeser={geser}
        />
      ) : null}
    </section>
  );
}
