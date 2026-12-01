/**
 * Presentasi — footer global, tampil seragam di semua panel.
 *
 * KENAPA FOOTER INI DI DALAM AREA GULIR, BUKAN BILAH TETAP
 *   Halaman ini berketinggian satu layar (`h-dvh`) dan setiap panel menggulir di
 *   dalam dirinya sendiri. Bilah footer tetap setinggi 260 px akan memakan seperempat
 *   layar ponsel dan mendesak ruang percakapan — panel yang justru paling sering
 *   dipakai. Karena itu footer diletakkan di UJUNG isi setiap panel: ia muncul
 *   saat pengunjung menggulir sampai bawah, sama seperti situs lain, dan tidak
 *   memakan ruang baca selama belum dibutuhkan.
 *
 * KENAPA SATU KOMPONEN UNTUK SEMUA PANEL
 *   Alamat dan jam layanan yang berbeda antara panel Dashboard dan panel Metrik
 *   akan membuat satu situs menampilkan dua versi data resmi. Semua nilai di
 *   sini dibaca dari `domain/profil-pengadilan.ts` — satu sumber, satu kebenaran.
 *
 * KENAPA TIDAK ADA JAM OPERASIONAL "BUKA/TUTUP" OTOMATIS
 *   Zona waktu peramban pengunjung belum tentu WITA. Menghitung "sedang buka"
 *   dari jam perangkat di Jakarta akan memberi jawaban salah satu jam lebih awal.
 *   Jadwal ditampilkan apa adanya; penilaian diserahkan ke pembaca.
 */

"use client";

import { PROFIL, JAM_LAYANAN, KONTAK, TAUTAN_RUTE, TAUTAN_PETA, TAUTAN_TELEPON } from "@/domain/profil-pengadilan";
import type { PanelId, PanelNavigation } from "@/application/use-panel-navigation";
import { SwarmRebuild } from "@/presentation/components/swarm-rebuild";
import { cn } from "@/lib/id";

const TAUTAN_PANEL: readonly { id: PanelId; label: string }[] = [
  { id: "dashboard", label: "Dashboard" },
  { id: "konsultasi", label: "Konsultasi" },
  { id: "topik", label: "Topik" },
  { id: "cara-kerja", label: "Cara Kerja" },
  { id: "metrik", label: "Metrik" },
  { id: "tentang", label: "Tentang" },
];

const IKON = "h-3.5 w-3.5 shrink-0 text-gold-400";

function IkonPin({ className }: { readonly className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className ?? IKON} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M12 21s-7-5.6-7-11a7 7 0 1 1 14 0c0 5.4-7 11-7 11Z" />
      <circle cx="12" cy="10" r="2.4" />
    </svg>
  );
}

function IkonTelepon({ className }: { readonly className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className ?? IKON} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M5 3h3l2 5-2.5 1.5a12 12 0 0 0 6 6L15 13l5 2v3a2 2 0 0 1-2.2 2A17 17 0 0 1 3 5.2 2 2 0 0 1 5 3Z" />
    </svg>
  );
}

function IkonFaks({ className }: { readonly className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className ?? IKON} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <path d="M7 8V4h10v4M7 16H5a1 1 0 0 1-1-1v-5a1 1 0 0 1 1-1h14a1 1 0 0 1 1 1v5a1 1 0 0 1-1 1h-2" />
      <path d="M7 13h10v7H7z" />
    </svg>
  );
}

function IkonSurat({ className }: { readonly className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className ?? IKON} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <rect x="3" y="5" width="18" height="14" rx="2" />
      <path d="m3.5 7 8.5 6 8.5-6" />
    </svg>
  );
}

function IkonJam({ className }: { readonly className?: string }) {
  return (
    <svg viewBox="0 0 24 24" className={className ?? IKON} fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
      <circle cx="12" cy="12" r="8.5" />
      <path d="M12 7.5V12l3 1.8" />
    </svg>
  );
}

/** Judul kolom: mono, huruf kecil, berjarak — penanda bagian ala panel instrumen. */
function LabelKolom({ children }: { readonly children: React.ReactNode }) {
  return (
    <p className="font-mono text-[10px] font-semibold uppercase tracking-[0.22em] text-gold-400/85">
      {children}
    </p>
  );
}

/** Baris kontak: ikon + teks, dengan tautan bila memang dapat ditekan. */
function BarisKontak({
  ikon,
  children,
  href,
  label,
}: {
  readonly ikon: React.ReactNode;
  readonly children: React.ReactNode;
  readonly href?: string;
  readonly label?: string;
}) {
  const isi = (
    <>
      {ikon}
      <span className="leading-relaxed">{children}</span>
    </>
  );

  if (!href) {
    return <span className="flex items-start gap-2 text-[12.5px] text-text-secondary">{isi}</span>;
  }

  return (
    <a
      href={href}
      aria-label={label}
      target={href.startsWith("http") ? "_blank" : undefined}
      rel={href.startsWith("http") ? "noopener noreferrer" : undefined}
      /* `min-h-11` menjaga target sentuh 44 px: nomor telepon dan surel dibuka
         dengan jempol dari ponsel, dan tautan setinggi 18 px sulit tepat sasaran. */
      className="flex min-h-11 items-start gap-2 py-1 text-[12.5px] text-text-secondary transition-colors hover:text-gold-300"
    >
      {isi}
    </a>
  );
}

interface SiteFooterProps {
  readonly navigation: PanelNavigation;
}

export function SiteFooter({ navigation }: SiteFooterProps) {
  const tahun = new Date().getFullYear();

  return (
    <footer className="relative mt-10 border-t border-line-subtle bg-surface-1/60">
      {/* Garis emas berpendar di tepi atas — satu-satunya aksen terang di sini,
          supaya batas antara isi dan footer terbaca sebagai sambungan, bukan potongan. */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-gold-400/60 to-transparent"
      />
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.16]"
        style={{
          backgroundImage:
            "linear-gradient(var(--color-line-subtle) 1px, transparent 1px), linear-gradient(90deg, var(--color-line-subtle) 1px, transparent 1px)",
          backgroundSize: "56px 56px",
          maskImage: "radial-gradient(ellipse 70% 80% at 50% 0%, black 10%, transparent 72%)",
          WebkitMaskImage: "radial-gradient(ellipse 70% 80% at 50% 0%, black 10%, transparent 72%)",
        }}
      />

      <div className="relative mx-auto w-full max-w-6xl px-5 py-9 sm:px-8 sm:py-11">
        <div className="grid gap-8 md:grid-cols-[1.15fr_1.25fr_1fr] lg:gap-10">
          {/* ---------- Identitas ---------- */}
          <div>
            <div className="flex items-center gap-2.5">
              <span className="grid h-7 w-7 place-items-center rounded-md border border-gold-400/35 bg-gold-400/10">
                <span className="block h-1.5 w-1.5 rounded-full bg-gold-400 shadow-[0_0_10px_2px] shadow-gold-400/60" />
              </span>
              <p className="text-[13px] font-semibold tracking-tight text-text-primary">
                {PROFIL.nama}
              </p>
            </div>
            <p className="mt-2 text-[11px] font-medium uppercase tracking-[0.18em] text-text-tertiary">
              {PROFIL.kelas} · {PROFIL.wilayah}
            </p>
            <p className="mt-3 max-w-xs text-[12px] leading-relaxed text-text-secondary">
              Lembaga peradilan umum tingkat pertama di bawah {PROFIL.yurisdiksi}.
            </p>

            <ul className="mt-4 flex flex-wrap gap-x-4 gap-y-1">
              {TAUTAN_PANEL.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => navigation.go(item.id)}
                    className={cn(
                      "text-[11.5px] text-text-tertiary transition-colors hover:text-gold-300",
                      navigation.active === item.id && "text-gold-400",
                    )}
                  >
                    {item.label}
                  </button>
                </li>
              ))}
            </ul>
          </div>

          {/* ---------- Alamat ---------- */}
          <div>
            <LabelKolom>Alamat</LabelKolom>
            <address className="mt-3 not-italic">
              <BarisKontak ikon={<IkonPin />}>
                <span className="block font-medium text-text-primary">{KONTAK.alamat}</span>
                <span className="block">{KONTAK.kelurahan}</span>
                <span className="block">{KONTAK.kota}</span>
              </BarisKontak>
            </address>

            <div className="mt-2 flex flex-wrap gap-2">
              <a
                href={TAUTAN_RUTE}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-11 items-center rounded-lg border border-gold-400/35 bg-gold-400/10 px-3 text-[11.5px] font-medium text-gold-300 transition-colors hover:bg-gold-400/20"
              >
                Rute perjalanan
              </a>
              <a
                href={TAUTAN_PETA}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex min-h-11 items-center rounded-lg border border-line-subtle px-3 text-[11.5px] font-medium text-text-secondary transition-colors hover:text-text-primary"
              >
                Lihat peta
              </a>
            </div>
          </div>

          {/* ---------- Jam + kontak ---------- */}
          <div>
            <LabelKolom>Jam Pelayanan</LabelKolom>
            <ul className="mt-3 space-y-2">
              {JAM_LAYANAN.map((baris) => (
                <li key={baris.hari} className="flex items-start gap-2">
                  <IkonJam className="mt-0.5 h-3.5 w-3.5 shrink-0 text-gold-400" />
                  <span className="text-[12.5px] leading-relaxed text-text-secondary">
                    <span className="block font-medium text-text-primary">{baris.hari}</span>
                    <span className="block tabular-nums">{baris.buka}</span>
                    <span className="block text-[11.5px] text-text-tertiary">
                      Istirahat {baris.istirahat}
                    </span>
                  </span>
                </li>
              ))}
            </ul>

            <div className="mt-4 space-y-0.5 border-t border-line-subtle pt-3">
              <BarisKontak ikon={<IkonTelepon />} href={TAUTAN_TELEPON} label={`Telepon ${KONTAK.telepon}`}>
                {KONTAK.telepon}
              </BarisKontak>
              <BarisKontak ikon={<IkonFaks />}>Faks. {KONTAK.faksimile}</BarisKontak>
              <BarisKontak ikon={<IkonSurat />} href={`mailto:${KONTAK.email}`} label={`Kirim surel ke ${KONTAK.email}`}>
                {KONTAK.email}
              </BarisKontak>
            </div>
          </div>
        </div>

        {/* ---------- Bilah bawah ---------- */}
        <div className="mt-8 flex flex-col gap-3 border-t border-line-subtle pt-4 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-text-tertiary">
            © {tahun} {PROFIL.nama} {PROFIL.kelas}. Seluruh hak dilindungi.
          </p>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
            <p className="font-mono text-[10.5px] uppercase tracking-[0.16em] text-text-tertiary">
              SIPERDATA · FAQ Pendampingan Peradilan
            </p>
            {/* Pemantik animasi. Ditaruh di footer, bukan di header: ini efek
                yang diminta sebagian pengunjung, bukan fungsi utama layanan. */}
            <SwarmRebuild />
          </div>
        </div>
      </div>
    </footer>
  );
}
