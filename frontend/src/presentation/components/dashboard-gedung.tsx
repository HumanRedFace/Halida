/**
 * Presentasi — foto gedung berjajar dengan keterangan singkat.
 *
 * KENAPA FOTO GEDUNG MUNCUL LAGI PADAHAL HERO SUDAH MEMAKAINYA
 *   Keduanya memang berkas berbeda dan berbeda tugas. Hero memakai potongan
 *   lebar 2,4:1 dengan scrim tebal — di sana foto adalah LATAR JUDUL, detailnya
 *   sengaja dikorbankan. Bagian ini menampilkan bangunan pada rasio aslinya
 *   tanpa penutup gelap: di sinilah pengunjung benar-benar dapat mengenali
 *   bangunan yang akan didatanginya. Karena berkasnya berbeda, peramban tidak
 *   mengunduh ulang berkas besar.
 *
 * KENAPA HANYA KETERANGAN, TANPA ALAMAT DAN JAM LAYANAN
 *   Semua itu sudah dimuat footer global beberapa layar di bawah. Mengulanginya
 *   di sini membuat dua blok berisi data yang sama bersebelahan — pembaca lalu
 *   harus memeriksa keduanya untuk memastikan tidak ada yang berbeda. Foto ini
 *   hanya menjawab satu hal: bangunan mana yang dimaksud.
 */

"use client";

import Image from "next/image";

import { PROFIL } from "@/domain/profil-pengadilan";
import { Reveal } from "@/presentation/components/reveal";

export function DashboardGedung() {
  return (
    <section aria-labelledby="judul-gedung" className="relative">
      <Reveal>
        <figure className="overflow-hidden rounded-[var(--radius-card)] border border-line-subtle bg-surface-2/50">
          <div className="relative aspect-[16/9] w-full sm:aspect-[2.4/1]">
            <Image
              src="/dashboard/gedung-foto.webp"
              alt="Gedung Pengadilan Negeri Balikpapan Kelas 1A tampak depan: deretan tiang, jendela lengkung, dan taman di halaman"
              fill
              sizes="(max-width: 1024px) 100vw, 1100px"
              className="object-cover object-[50%_45%]"
              loading="lazy"
            />
            {/* Hanya gradien tipis di bawah: cukup untuk menahan keterangan,
                tidak sampai menutupi fasad. */}
            <div className="absolute inset-x-0 bottom-0 h-2/5 bg-gradient-to-t from-surface-base/88 to-transparent" />
            <figcaption className="absolute inset-x-0 bottom-0 flex flex-wrap items-end justify-between gap-x-4 gap-y-1 p-4 sm:p-5">
              <div>
                <p className="font-mono text-[9.5px] font-semibold uppercase tracking-[0.2em] text-gold-300">
                  Kantor pusat
                </p>
                <p id="judul-gedung" className="mt-1 text-[13px] font-semibold text-text-primary sm:text-[14.5px]">
                  {PROFIL.nama}
                </p>
                <p className="mt-0.5 text-[11.5px] text-text-secondary">
                  {PROFIL.wilayah} · {PROFIL.provinsi}
                </p>
              </div>
              <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-text-tertiary">
                {PROFIL.zona}
              </p>
            </figcaption>
          </div>
        </figure>
      </Reveal>
    </section>
  );
}
