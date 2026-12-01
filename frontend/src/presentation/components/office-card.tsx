/**
 * Presentasi — kartu "datang langsung ke kantor".
 *
 * KENAPA KARTU INI ADA
 *   Sebelumnya, pertanyaan yang tidak terpetakan berakhir dengan "maaf, belum
 *   bisa" dan tiga saran topik. Sebagian warga berhenti di situ. Padahal ada
 *   kanal yang selalu tersedia: datang ke kantor. Kartu ini mengubah penolakan
 *   menjadi jalan keluar — alamat, foto gedung sebagai penanda visual, dan
 *   tombol rute yang langsung membuka navigasi.
 *
 * KENAPA FOTO BISA DIKLIK
 *   Warga sering tidak yakin gedung mana yang benar di sepanjang jalan. Foto
 *   berfungsi sebagai penanda ("yang ini"), dan ketukan di atasnya langsung
 *   membuka rute — satu gerakan, bukan dua menu. Seluruh area foto menjadi satu
 *   tautan, dengan cincin fokus agar tetap terjangkau keyboard.
 *
 * KENAPA JAM DAN TELEPON DISEMBUNYIKAN SAAT KOSONG
 *   Data yang belum terverifikasi tidak ditampilkan sama sekali. Menampilkan
 *   "Jam: -" membuat warga mengira kantornya tutup. Lebih baik tidak ada baris,
 *   daripada baris yang menyesatkan.
 *
 * KENAPA IKON DITULIS INLINE
 *   Proyek ini tidak memakai pustaka ikon; semua ikon adalah SVG inline di
 *   komponennya masing-masing (lihat chat-panel.tsx). Menambah dependensi
 *   `lucide-react` hanya untuk empat ikon akan menambah bundel dan menyimpang
 *   dari konvensi yang sudah berjalan.
 */

"use client";

import type { ArahanKantor } from "@/domain/models";
import { cn } from "@/lib/id";

interface OfficeCardProps {
  readonly arahan: ArahanKantor;
}

/** Judul kartu mengikuti sebab pengarahannya, bukan satu judul generik. */
const JUDUL: Record<ArahanKantor["alasan"], string> = {
  lokasi: "Lokasi kantor",
  jam: "Jam layanan kantor",
  "topik belum ada": "Tanyakan langsung di kantor",
  "di luar wilayah": "Butuh bantuan petugas?",
};

const IKON = "h-3.5 w-3.5 shrink-0 text-brand-400";

function IkonPeta({ className }: { readonly className: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d="M12 21s-7-5.6-7-11a7 7 0 1 1 14 0c0 5.4-7 11-7 11Z" />
      <circle cx="12" cy="10" r="2.5" />
    </svg>
  );
}

function IkonRute({ className }: { readonly className: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d="m3 11 19-8-8 19-2.5-8.5L3 11Z" />
    </svg>
  );
}

function IkonJam({ className }: { readonly className: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <circle cx="12" cy="12" r="9" />
      <path d="M12 7v5l3 2" />
    </svg>
  );
}

function IkonTelepon({ className }: { readonly className: string }) {
  return (
    <svg
      viewBox="0 0 24 24"
      className={className}
      fill="none"
      stroke="currentColor"
      strokeWidth="1.8"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden
    >
      <path d="M5 3h3l2 5-2.5 1.5a12 12 0 0 0 6 6L15 13l5 2v3a2 2 0 0 1-2.2 2A17 17 0 0 1 3 5.2 2 2 0 0 1 5 3Z" />
    </svg>
  );
}

export function OfficeCard({ arahan }: OfficeCardProps) {
  const { kantor } = arahan;
  const adaKontak = Boolean(kantor.jamLayanan || kantor.telepon);

  return (
    <section
      aria-label={`Informasi kantor ${kantor.nama}`}
      className="mt-4 overflow-hidden rounded-xl border border-line-subtle bg-surface-2/60"
    >
      {/* Foto sebagai penanda visual + pintu masuk ke rute. */}
      {kantor.foto ? (
        <a
          href={kantor.tautanRute}
          target="_blank"
          rel="noopener noreferrer"
          className="group relative block aspect-[16/7] w-full overflow-hidden bg-surface-3/70 focus-visible:outline-2 focus-visible:outline-offset-[-2px] focus-visible:outline-brand-400"
          aria-label={`Buka rute perjalanan ke ${kantor.nama} di Google Maps`}
        >
          {/* eslint-disable-next-line @next/next/no-img-element -- aset statis
              lokal; next/image menambah lapisan optimasi yang tidak diperlukan
              untuk satu berkas. */}
          <img
            src={kantor.foto}
            alt={kantor.fotoAlt ?? `Gedung ${kantor.nama}`}
            className="h-full w-full object-cover transition duration-300 group-hover:scale-[1.02]"
            loading="lazy"
          />
          <span className="absolute inset-x-0 bottom-0 flex items-center justify-end gap-1 bg-gradient-to-t from-black/70 to-transparent px-3 pb-2 pt-6 text-[11px] font-medium text-white">
            Buka rute
            <svg
              viewBox="0 0 24 24"
              className="h-3.5 w-3.5"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden
            >
              <path d="M7 17 17 7M9 7h8v8" />
            </svg>
          </span>
        </a>
      ) : null}

      <div className="space-y-3 p-4">
        <div>
          <h3 className="text-[13px] font-semibold tracking-tight text-text-primary">
            {JUDUL[arahan.alasan]}
          </h3>
          <p className="mt-0.5 text-[12px] font-medium text-text-secondary">{kantor.nama}</p>
        </div>

        <p className="text-[12.5px] leading-relaxed text-text-secondary">{arahan.pesan}</p>

        <div className="flex items-start gap-2 border-t border-line-subtle pt-3">
          <IkonPeta className={IKON} />
          <p className="text-[12px] leading-relaxed text-text-secondary">{kantor.alamat}</p>
        </div>

        {adaKontak ? (
          <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[12px] text-text-secondary">
            {kantor.jamLayanan ? (
              <span className="flex items-center gap-1.5">
                <IkonJam className={IKON} />
                {kantor.jamLayanan}
              </span>
            ) : null}
            {kantor.telepon ? (
              <a
                href={kantor.tautanTelepon ?? undefined}
                // `min-h-11` (44 px) bukan hiasan: nomor telepon adalah tautan
                // yang ditekan dengan jempol, dan tautan setinggi 18 px gagal
                // WCAG 2.5.8 (24 px) sekaligus sulit tepat sasaran di layar
                // 360 px. Padding vertikal memberi tinggi sentuh tanpa
                // mengubah ukuran huruf.
                className="inline-flex min-h-11 items-center gap-1.5 py-2 underline-offset-2 hover:underline"
              >
                <IkonTelepon className={IKON} />
                {kantor.telepon}
              </a>
            ) : null}
          </div>
        ) : null}

        {kantor.catatanKunjungan ? (
          <p className="text-[11.5px] leading-relaxed text-text-tertiary">
            {kantor.catatanKunjungan}
          </p>
        ) : null}

        <div className="flex flex-wrap gap-2 pt-0.5">
          <a
            href={kantor.tautanRute}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(
              "inline-flex min-h-11 items-center justify-center gap-1.5 rounded-lg bg-brand-500 px-3.5 py-2.5",
              "text-[12px] font-medium text-brand-ink",
              "transition hover:brightness-110 focus-visible:outline-2",
              "focus-visible:outline-offset-2 focus-visible:outline-brand-400",
            )}
          >
            <IkonRute className="h-3.5 w-3.5" />
            Rute ke kantor
          </a>
          <a
            href={kantor.tautanPeta}
            target="_blank"
            rel="noopener noreferrer"
            className={cn(
              "inline-flex min-h-11 items-center justify-center gap-1.5 rounded-lg border border-line-subtle px-3.5 py-2.5",
              "text-[12px] font-medium text-text-secondary",
              "transition hover:bg-surface-3/70 focus-visible:outline-2",
              "focus-visible:outline-offset-2 focus-visible:outline-brand-400",
            )}
          >
            <IkonPeta className="h-3.5 w-3.5" />
            Lihat peta
          </a>
        </div>
      </div>
    </section>
  );
}
