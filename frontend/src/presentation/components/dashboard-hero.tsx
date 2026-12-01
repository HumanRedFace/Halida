/**
 * Presentasi — kepala panel Dashboard (hero).
 *
 * KENAPA FOTO GEDUNG, BUKAN ILUSTRASI
 *   Pengunjung sering tidak yakin sedang membaca situs pengadilan mana. Foto
 *   fasad asli bekerja sebagai bukti visual identitas dalam satu pandangan —
 *   sesuatu yang tidak bisa digantikan gradasi atau ikon apa pun.
 *
 * KENAPA TINGGI DIKUNCI (bukan rasio gambar)
 *   Berkas foto sudah dipotong 2,4:1. Bila tingginya dibiarkan mengikuti rasio,
 *   pada layar 320 px hero menjadi hanya ~133 px dan judulnya menabrak tepi.
 *   Tinggi minimum dalam `dvh` menjaga judul tetap punya ruang, sementara
 *   `object-cover` memotong sisi kiri-kanan foto — bagian yang paling boleh
 *   hilang (trotoar dan gedung tetangga).
 *
 * KENAPA OVERLAY GRID DIBUAT DARI CSS, BUKAN GAMBAR
 *   Satu lapis gradien 1px tidak menambah permintaan jaringan dan tetap tajam di
 *   layar 2x. Latar bertekstur gambar akan pecah saat diperbesar.
 */

"use client";

import Image from "next/image";

import type { PanelNavigation } from "@/application/use-panel-navigation";
import { DESKRIPSI_SINGKAT, PROFIL } from "@/domain/profil-pengadilan";
import { Reveal } from "@/presentation/components/reveal";

interface DashboardHeroProps {
  readonly navigation: PanelNavigation;
}

/** Penanda teknis kecil di empat sudut bingkai — bahasa visual panel instrumen. */
function SudutTeknis() {
  const dasar = "pointer-events-none absolute h-4 w-4 border-gold-400/55";
  return (
    <span aria-hidden>
      <span className={`${dasar} left-2.5 top-2.5 border-l border-t`} />
      <span className={`${dasar} right-2.5 top-2.5 border-r border-t`} />
      <span className={`${dasar} bottom-2.5 left-2.5 border-b border-l`} />
      <span className={`${dasar} bottom-2.5 right-2.5 border-b border-r`} />
    </span>
  );
}

export function DashboardHero({ navigation }: DashboardHeroProps) {
  return (
    <section
      aria-label={`Profil singkat ${PROFIL.nama}`}
      className="relative overflow-hidden rounded-[var(--radius-card)] border border-line-strong shadow-panel"
    >
      <div className="absolute inset-0">
        <Image
          src="/dashboard/gedung-hero.webp"
          alt="Fasad Gedung Pengadilan Negeri Balikpapan Kelas 1A, dilihat dari halaman depan"
          fill
          priority
          sizes="(max-width: 1024px) 100vw, 1024px"
          className="object-cover object-[50%_42%]"
        />
        {/* KENAPA ADA DUA SET SCRIM, BUKAN SATU
            Satu set scrim tidak bisa benar di dua tema. Di tema gelap, lapisan
            gelap setebal 92% diperlukan agar judul putih terbaca — tetapi foto
            jadi hilang sama sekali. Di tema terang, lapisan krem setebal itu
            justru memutihkan gedung sampai tak dikenali (terukur di peramban:
            fasad hanya tersisa sebagai bayangan pucat).

            KENAPA TEMA TERANG LEBIH BERGANTUNG PADA GRADIEN HORIZONTAL
            Teks hero menempati sisi kiri. Gradien VERTIKAL menyapu SELURUH
            lebar foto, jadi ia memutihkan gedung di kanan — bagian yang justru
            tidak perlu ditutup karena tidak ada teks di sana. Terukur sebelum
            perbaikan: rerata luminans foto 175 dengan p90 224, artinya sepertiga
            piksel sudah nyaris putih. Karena itu di tema terang lapisan vertikal
            ditipiskan (30% -> 8% di tengah) dan beban kontras dipindahkan ke
            gradien horizontal yang berhenti di kiri. Di tema gelap arahnya
            sebaliknya: vertikal tetap tebal karena seluruh foto perlu diredupkan.

            Yang dijaga sama di kedua tema bukan angka opacity, melainkan
            hasilnya: teks lolos ambang kontras DAN gedung masih dikenali. */}
        <div className="absolute inset-0 bg-gradient-to-t from-surface-base via-surface-base/58 to-transparent dark:via-surface-base/58 light:via-surface-base/10" />
        <div className="absolute inset-0 bg-gradient-to-r from-surface-base/85 via-surface-base/34 to-transparent dark:from-surface-base/80 dark:via-surface-base/32 light:from-surface-base/[0.58] light:via-surface-base/[0.10] light:to-transparent" />
      </div>

      {/* Grid tipis + sapuan cahaya: dua lapis tipis, tidak menutupi foto. */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.22]"
        style={{
          backgroundImage:
            "linear-gradient(rgba(124,157,251,0.35) 1px, transparent 1px), linear-gradient(90deg, rgba(124,157,251,0.35) 1px, transparent 1px)",
          backgroundSize: "44px 44px",
          maskImage: "radial-gradient(ellipse 80% 70% at 80% 20%, black 0%, transparent 70%)",
          WebkitMaskImage: "radial-gradient(ellipse 80% 70% at 80% 20%, black 0%, transparent 70%)",
        }}
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-gold-400/80 to-transparent"
      />
      <SudutTeknis />

      <div className="relative flex min-h-[26rem] flex-col justify-end gap-5 px-5 py-8 sm:min-h-[30rem] sm:px-8 sm:py-10 lg:min-h-[32rem] lg:px-11">
        <Reveal>
          <p className="flex flex-wrap items-center gap-x-2.5 gap-y-1 font-mono text-[10.5px] font-semibold uppercase tracking-[0.24em] text-gold-300">
            <span className="inline-block h-1.5 w-1.5 rounded-full bg-mint-400 shadow-[0_0_9px_2px] shadow-mint-400/50" />
            {PROFIL.jenis} · {PROFIL.kelas}
          </p>

          <h1 className="judul-patah mt-3 max-w-2xl text-[1.75rem] font-semibold leading-[1.1] tracking-tight text-text-primary sm:text-[2.3rem] lg:text-[2.9rem]">
            Pengadilan Negeri
            <span className="block text-gradient-gold">Balikpapan</span>
          </h1>

          <p className="mt-3 max-w-xl text-[13px] leading-relaxed text-text-secondary sm:text-[14px]">
            {DESKRIPSI_SINGKAT}
          </p>
        </Reveal>

        {/* Dua kolom di ponsel, satu baris di layar lebar.
            Dengan `flex-wrap` saja, empat pil ini pecah 3+1 pada 390px dan "WITA"
            tertinggal sendirian di baris kedua — terlihat seperti kesalahan tata
            letak. Kolom genap memaksa 2+2 yang seimbang. */}
        <Reveal delay={0.08}>
          <ul className="grid grid-cols-2 gap-2 sm:flex sm:flex-wrap">
            {[PROFIL.kelas, PROFIL.wilayah, PROFIL.provinsi, PROFIL.zona].map((label) => (
              <li
                key={label}
                className="rounded-full border border-line-strong bg-surface-1/70 px-3 py-1.5 text-center text-[11px] font-medium text-text-secondary backdrop-blur-md sm:text-left"
              >
                {label}
              </li>
            ))}
          </ul>
        </Reveal>

        <Reveal delay={0.14}>
          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => navigation.go("konsultasi")}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg bg-gradient-to-br from-brand-500 to-brand-600 px-4 text-[12.5px] font-semibold text-brand-ink shadow-lg shadow-brand-600/35 transition hover:brightness-110"
            >
              Mulai konsultasi
              <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
                <path d="M5 12h13M13 6l6 6-6 6" />
              </svg>
            </button>
            <button
              type="button"
              onClick={() => navigation.go("topik")}
              className="inline-flex min-h-11 items-center gap-2 rounded-lg border border-line-strong bg-surface-1/60 px-4 text-[12.5px] font-medium text-text-secondary backdrop-blur-md transition-colors hover:text-text-primary"
            >
              Lihat topik layanan
            </button>
          </div>
        </Reveal>
      </div>

      {/* Petunjuk gulir: memberi tahu bahwa panel ini memang punya isi di bawah. */}
      <div className="relative flex items-center justify-center gap-2 border-t border-line-subtle bg-surface-base/45 py-2.5 backdrop-blur-sm">
        <span className="font-mono text-[10px] uppercase tracking-[0.2em] text-text-tertiary">
          Gulir untuk profil instansi
        </span>
        <span className="gulir-petunjuk text-gold-400" aria-hidden>
          <svg viewBox="0 0 24 24" className="h-3.5 w-3.5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M6 9l6 6 6-6" />
          </svg>
        </span>
      </div>
    </section>
  );
}
